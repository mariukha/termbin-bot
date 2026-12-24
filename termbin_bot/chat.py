import asyncio
from collections import defaultdict

SYSTEM_PROMPT = (
    "You are a helpful assistant in a Telegram chat. Keep answers short. "
    "When you write code, explain briefly what it does."
)
HISTORY_LIMIT = 20


class ChatError(Exception):
    pass


class Chat:
    """Conversations with a model on OpenRouter, one history per user."""

    def __init__(self, client, model: str):
        self._client = client
        self._model = model
        self._histories: dict[int, list[dict]] = {}
        self._locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)

    def reset(self, user_id: int) -> None:
        self._histories.pop(user_id, None)

    def history(self, user_id: int) -> list[dict]:
        return list(self._histories.get(user_id, []))

    async def ask(self, user_id: int, text: str) -> str:
        # One question at a time, or two quick messages would overwrite each other's history.
        async with self._locks[user_id]:
            return await self._ask(user_id, text)

    async def _ask(self, user_id: int, text: str) -> str:
        question = {"role": "user", "content": text}
        messages = [*self._histories.get(user_id, []), question]
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": "system", "content": SYSTEM_PROMPT}, *messages],
                max_tokens=4096,
            )
            answer = response.choices[0].message.content
        except Exception as error:
            raise ChatError("The model did not answer") from error
        if not answer:
            raise ChatError("The model returned an empty answer")

        # Saved only now, so a failed request leaves no unanswered question behind.
        messages.append({"role": "assistant", "content": answer})
        self._histories[user_id] = messages[-HISTORY_LIMIT:]
        return answer
