import logging
import sys

from openai import AsyncOpenAI
from telegram.ext import Application, CommandHandler, MessageHandler, filters

from .chat import Chat
from .config import Config, ConfigError
from .handlers import Handlers

OPENROUTER_URL = "https://openrouter.ai/api/v1"


def build_application(config: Config) -> Application:
    chat = None
    if config.openrouter_key:
        client = AsyncOpenAI(base_url=OPENROUTER_URL, api_key=config.openrouter_key, timeout=60)
        chat = Chat(client, config.ai_model)

    handlers = Handlers(config, chat)
    allowed = filters.User(user_id=config.allowed_users) if config.allowed_users else filters.ALL
    fresh = allowed & filters.UpdateType.MESSAGE

    app = Application.builder().token(config.bot_token).concurrent_updates(True).build()
    app.add_handler(CommandHandler(["start", "help"], handlers.start, fresh))
    app.add_handler(CommandHandler("ai", handlers.ai, fresh))
    app.add_handler(CommandHandler("quit", handlers.quit, fresh))
    app.add_handler(CommandHandler("tts", handlers.tts, fresh))
    app.add_handler(MessageHandler(fresh & filters.PHOTO, handlers.photo))
    app.add_handler(MessageHandler(fresh & filters.VOICE, handlers.voice))
    app.add_handler(MessageHandler(fresh & filters.TEXT & ~filters.COMMAND, handlers.text))
    app.add_error_handler(handlers.error)
    return app


def main() -> None:
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
    )
    # httpx logs every request URL, and those contain the bot token
    logging.getLogger("httpx").setLevel(logging.WARNING)

    try:
        config = Config.from_env()
    except ConfigError as error:
        sys.exit(f"Error: {error}")

    log = logging.getLogger(__name__)
    log.info("AI: %s", config.ai_model if config.openrouter_key else "off, no OPENROUTER_API_KEY")
    if not config.allowed_users:
        log.warning("ALLOWED_USERS is empty, anyone can use this bot")
    build_application(config).run_polling()
