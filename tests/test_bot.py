import asyncio
import socket
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from telegram.error import BadRequest

from termbin_bot import handlers as handlers_module
from termbin_bot import termbin
from termbin_bot.app import build_application
from termbin_bot.chat import HISTORY_LIMIT, Chat, ChatError
from termbin_bot.config import Config, ConfigError
from termbin_bot.handlers import Handlers
from termbin_bot.text import split_message


@pytest.fixture
def paste_server():
    """A tiny stand-in for termbin.com."""
    server = socket.create_server(("127.0.0.1", 0))
    received = {"answer": b"https://termbin.com/abcd\n\x00"}

    def serve():
        connection, _ = server.accept()
        with connection:
            data = b""
            while chunk := connection.recv(1024):
                data += chunk
            received["text"] = data.decode()
            connection.sendall(received["answer"])

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    yield server.getsockname()[1], received
    server.close()


class FakeClient:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.requests = []
        self.chat = SimpleNamespace(completions=self)

    async def create(self, **request):
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=answer))])


def make_update(text="hello", user_id=1):
    status = SimpleNamespace(edit_text=AsyncMock(), delete=AsyncMock())
    message = SimpleNamespace(text=text, caption=None, reply_text=AsyncMock(return_value=status))
    return SimpleNamespace(effective_user=SimpleNamespace(id=user_id), message=message), status


def test_config_needs_a_token():
    with pytest.raises(ConfigError):
        Config.from_env({})


def test_config_reads_allowed_users():
    config = Config.from_env({"TERMBIN_BOT_TOKEN": "t", "ALLOWED_USERS": "1, 2 3"})
    assert config.allowed_users == {1, 2, 3}
    with pytest.raises(ConfigError):
        Config.from_env({"TERMBIN_BOT_TOKEN": "t", "ALLOWED_USERS": "@me"})


def test_upload_sends_text_and_returns_link(paste_server):
    port, received = paste_server
    assert termbin.upload("привіт", "127.0.0.1", port) == "https://termbin.com/abcd"
    assert received["text"] == "привіт"


def test_upload_reports_a_refusal(paste_server):
    port, received = paste_server
    received["answer"] = b"Use netcat.\n"
    with pytest.raises(termbin.TermbinError, match="Use netcat"):
        termbin.upload("x", "127.0.0.1", port)


def test_upload_reports_a_dead_server():
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
    with pytest.raises(termbin.TermbinError):
        termbin.upload("x", "127.0.0.1", port, timeout=1)


@pytest.mark.parametrize("text", ["short", "word " * 3000, "x" * 9000, "line\n" * 2000])
def test_split_message_keeps_the_content(text):
    parts = split_message(text)
    assert all(0 < len(part) <= 4096 for part in parts)
    assert "".join("".join(parts).split()) == "".join(text.split())


def test_failed_question_is_not_remembered():
    chat = Chat(FakeClient(RuntimeError("503"), "fine"), "model")
    with pytest.raises(ChatError):
        asyncio.run(chat.ask(1, "first"))
    assert chat.history(1) == []
    assert asyncio.run(chat.ask(1, "second")) == "fine"
    assert [m["content"] for m in chat.history(1)] == ["second", "fine"]


def test_history_is_limited_and_separate_per_user():
    async def talk(chat):
        for number in range(HISTORY_LIMIT):
            await chat.ask(1, str(number))
        await chat.ask(2, "other")

    client = FakeClient(*["ok"] * (HISTORY_LIMIT + 1))
    chat = Chat(client, "model")
    asyncio.run(talk(chat))
    assert len(chat.history(1)) == HISTORY_LIMIT
    assert len(chat.history(2)) == 2
    assert client.requests[-1]["messages"][0]["role"] == "system"


def test_text_goes_to_termbin_by_default(monkeypatch):
    monkeypatch.setattr(handlers_module.termbin, "upload", lambda text: f"https://x/{text}")
    update, status = make_update("abc")
    asyncio.run(Handlers(Config("t"), None).text(update, None))
    status.edit_text.assert_awaited_once_with("https://x/abc")


def test_ai_mode_needs_a_key():
    handlers = Handlers(Config("t"), None)
    update, _ = make_update()
    asyncio.run(handlers.ai(update, None))
    assert handlers.ai_users == set()


def test_broken_markdown_falls_back_to_plain_text():
    handlers = Handlers(Config("t"), Chat(FakeClient("a_b"), "model"))
    handlers.ai_users.add(1)
    update, status = make_update()
    status.edit_text.side_effect = [BadRequest("can't parse entities"), None]
    asyncio.run(handlers.text(update, None))
    assert status.edit_text.await_args.args == ("a_b",)
    assert status.edit_text.await_args.kwargs == {}


def test_long_answer_is_sent_in_parts():
    handlers = Handlers(Config("t"), Chat(FakeClient("word " * 2000), "model"))
    handlers.ai_users.add(1)
    update, status = make_update()
    asyncio.run(handlers.text(update, None))
    status.edit_text.assert_awaited_once()
    assert update.message.reply_text.await_count == 1 + 2  # "Thinking..." and two more parts


def test_application_is_built():
    app = build_application(Config("1:t", openrouter_key="k", allowed_users=frozenset({7})))
    assert len(app.handlers[0]) == 7
