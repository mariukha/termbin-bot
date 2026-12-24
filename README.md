# termbin-bot

A Telegram bot that turns messages into [termbin.com](https://termbin.com) links. It also reads text from photos, writes down voice messages, reads text aloud and can pass your questions to a language model.

| You send | You get |
|---|---|
| text | a termbin.com link |
| a photo | the text on it |
| a voice message | a transcript |
| `/tts <text>` | an audio file |
| `/ai` | a chat with a language model, until `/quit` |

In a `/ai` chat, photos and voice messages go to the model as well. A photo's caption is used as the question.

Everything on termbin.com can be opened by anyone with the link, so don't send it anything secret.

## Run it

You need Python 3.10+, Tesseract, ffmpeg and a bot token from [@BotFather](https://t.me/BotFather).

```bash
# macOS
brew install tesseract tesseract-lang ffmpeg
# Debian, Ubuntu
sudo apt install tesseract-ocr tesseract-ocr-{eng,ukr,pol,rus,deu} ffmpeg

git clone https://github.com/mariukha/termbin-bot.git
cd termbin-bot
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env      # put your token there
set -a; source .env; set +a
python bot.py
```

The first voice message takes a while because Whisper downloads its model.

## Settings

| Variable | Meaning |
|---|---|
| `TERMBIN_BOT_TOKEN` | token from BotFather, required |
| `OPENROUTER_API_KEY` | key from [OpenRouter](https://openrouter.ai/keys), turns on `/ai` |
| `ALLOWED_USERS` | Telegram ids that may use the bot, separated by commas |
| `AI_MODEL` | any OpenRouter model, `meta-llama/llama-3.1-8b-instruct` by default |
| `WHISPER_MODEL` | `tiny`, `base`, `small`, `medium` or `large` |
| `OCR_LANGUAGES` | Tesseract languages, `eng+ukr+pol+rus+deu` by default |

Without `ALLOWED_USERS` anyone who finds the bot can use it and spend your OpenRouter credit.

## Run it on a server

On Debian or Ubuntu:

```bash
sudo git clone https://github.com/mariukha/termbin-bot.git /opt/termbin-bot
sudo chown -R "$USER" /opt/termbin-bot
/opt/termbin-bot/deploy/setup.sh
sudo nano /opt/termbin-bot/.env
sudo systemctl enable --now termbin-bot
```

Logs: `journalctl -u termbin-bot -f`.

## Tests

```bash
pip install pytest ruff
ruff check . && pytest
```

## How it is built

`termbin_bot/app.py` connects the Telegram handlers in `handlers.py`. Each job has its own module that knows nothing about Telegram: `termbin.py`, `ocr.py`, `speech.py` and `chat.py`. Conversations are kept in memory, so they are gone after a restart.

MIT licence.
