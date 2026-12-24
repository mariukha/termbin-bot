import asyncio
import logging
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from telegram import Update
from telegram.constants import ParseMode
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from . import ocr, speech, termbin
from .chat import Chat, ChatError
from .config import Config
from .text import MESSAGE_LIMIT, split_message

log = logging.getLogger(__name__)

HELP = """\
Send me text and I will put it on termbin.com and give you a link.
Send a photo and I will read the text on it.
Send a voice message and I will write it down.

/ai - chat with a language model
/quit - go back to termbin
/tts <text> - read the text aloud

Anything on termbin.com is public to whoever has the link, so don't send passwords."""


@contextmanager
def temp_path(suffix: str):
    """A temporary file name that is always cleaned up."""
    handle, path = tempfile.mkstemp(suffix=suffix)
    os.close(handle)
    try:
        yield path
    finally:
        os.unlink(path)


class Handlers:
    def __init__(self, config: Config, chat: Chat | None):
        self.config = config
        self.chat = chat
        self.ai_users: set[int] = set()

    # Commands

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        self._leave_ai(update.effective_user.id)
        await update.message.reply_text(HELP)

    async def ai(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if self.chat is None:
            await update.message.reply_text("AI is off: the bot has no OPENROUTER_API_KEY.")
            return
        user_id = update.effective_user.id
        self.chat.reset(user_id)
        self.ai_users.add(user_id)
        await update.message.reply_text(
            f"You are talking to {self.config.ai_model}. Send /quit to stop."
        )

    async def quit(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        self._leave_ai(update.effective_user.id)
        await update.message.reply_text("Back to termbin. Send text to get a link.")

    async def tts(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        text = " ".join(context.args or [])
        if not text:
            await update.message.reply_text("Usage: /tts <text>")
            return
        status = await update.message.reply_text("Recording...")
        with temp_path(".mp3") as path:
            await asyncio.to_thread(speech.synthesize, text, path)
            await update.message.reply_voice(Path(path))
        await status.delete()

    # Messages

    async def text(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        text = update.message.text
        if update.effective_user.id in self.ai_users:
            status = await update.message.reply_text("Thinking...")
            await self._answer(update, status, text)
        else:
            status = await update.message.reply_text("Uploading...")
            await self._upload(status, text)

    async def photo(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        status = await update.message.reply_text("Reading the picture...")
        with temp_path(".jpg") as path:
            file = await update.message.photo[-1].get_file()
            await file.download_to_drive(path)
            text = await asyncio.to_thread(ocr.extract_text, path, self.config.ocr_languages)

        if not text:
            await status.edit_text("I could not find any text in this picture.")
        elif update.effective_user.id in self.ai_users:
            request = update.message.caption or "Explain this text."
            await self._answer(update, status, f"{request}\n\nText read from a picture:\n{text}")
        else:
            await self._show(status, text)

    async def voice(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        status = await update.message.reply_text("Listening...")
        with temp_path(".ogg") as path:
            file = await update.message.voice.get_file()
            await file.download_to_drive(path)
            text = await asyncio.to_thread(speech.transcribe, path, self.config.whisper_model)

        if not text:
            await status.edit_text("I could not make out any words.")
        elif update.effective_user.id in self.ai_users:
            await self._answer(update, status, text)
        else:
            await self._show(status, text)

    async def error(self, update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        log.error("Update failed", exc_info=context.error)
        if isinstance(update, Update) and update.effective_message:
            await update.effective_message.reply_text("Something went wrong. Please try again.")

    # Helpers

    def _leave_ai(self, user_id: int) -> None:
        self.ai_users.discard(user_id)
        if self.chat:
            self.chat.reset(user_id)

    async def _upload(self, status, text: str) -> None:
        try:
            link = await asyncio.to_thread(termbin.upload, text)
        except termbin.TermbinError as error:
            await status.edit_text(f"Upload failed: {error}")
        else:
            await status.edit_text(link)

    async def _show(self, status, text: str) -> None:
        """Show the text itself, or a link when it is too long for one message."""
        if len(text) <= MESSAGE_LIMIT:
            await status.edit_text(text)
        else:
            await self._upload(status, text)

    async def _answer(self, update: Update, status, question: str) -> None:
        try:
            answer = await self.chat.ask(update.effective_user.id, question)
        except ChatError as error:
            log.warning("AI request failed: %s", error.__cause__ or error)
            await status.edit_text(f"{error}. Please try again.")
            return

        first, *rest = split_message(answer)
        await _with_markdown(status.edit_text, first)
        for part in rest:
            await _with_markdown(update.message.reply_text, part)


async def _with_markdown(send, text: str) -> None:
    """Models often write Markdown that Telegram rejects; then send it as plain text."""
    try:
        await send(text, parse_mode=ParseMode.MARKDOWN)
    except BadRequest:
        await send(text)
