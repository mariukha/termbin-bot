import os
from dataclasses import dataclass, field

DEFAULT_MODEL = "meta-llama/llama-3.1-8b-instruct"
DEFAULT_LANGUAGES = "eng+ukr+pol+rus+deu"


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    bot_token: str
    openrouter_key: str | None = None
    ai_model: str = DEFAULT_MODEL
    whisper_model: str = "base"
    ocr_languages: str = DEFAULT_LANGUAGES
    allowed_users: frozenset[int] = field(default_factory=frozenset)

    @classmethod
    def from_env(cls, env=os.environ) -> "Config":
        token = env.get("TERMBIN_BOT_TOKEN", "").strip()
        if not token:
            raise ConfigError("TERMBIN_BOT_TOKEN is not set")

        try:
            allowed = frozenset(
                int(part) for part in env.get("ALLOWED_USERS", "").replace(",", " ").split()
            )
        except ValueError:
            raise ConfigError("ALLOWED_USERS must be a list of numeric Telegram ids") from None

        return cls(
            bot_token=token,
            openrouter_key=env.get("OPENROUTER_API_KEY", "").strip() or None,
            ai_model=env.get("AI_MODEL") or DEFAULT_MODEL,
            whisper_model=env.get("WHISPER_MODEL") or "base",
            ocr_languages=env.get("OCR_LANGUAGES") or DEFAULT_LANGUAGES,
            allowed_users=allowed,
        )
