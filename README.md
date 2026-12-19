# AxiomX

AxiomX is a Python Telegram assistant bot with an optional `aiohttp` web server for uptime checks and media streaming.

## Deployment support

This repository is prepared for:

- VPS/manual Python hosting
- Railway deployment
- Heroku deployment

The same start command is used everywhere:

```bash
python -m AxiomX
```

`Procfile` exposes that command for Heroku-compatible platforms, while Railway can detect the Python app and can also use `railway.json`.

## Required environment variables

Copy `sample.env` to `.env` for local/VPS development, or add the same keys in your Railway/Heroku dashboard.

Minimum required values:

| Variable | Required | Notes |
| --- | --- | --- |
| `TOKEN` | Yes | Telegram bot token from BotFather. |
| `API_ID` | Yes | Telegram API ID from my.telegram.org. |
| `API_HASH` | Yes | Telegram API hash from my.telegram.org. |
| `DB_URL` | Yes | MongoDB connection string. |
| `DB_URL2` | No | Defaults to `DB_URL` if omitted. |
| `USER_STRING` | Optional | Required only for userbot/voice features. |
| `LOGS_CHANNEL` / `LOG_GROUP_ID` | Optional | Chat/channel for logs. |
| `IS_WEB_SUP` | Optional | Keep `True` for web server support on Railway/Heroku. |
| `WEB_URL` | Optional | Set to your deployed app URL only if you want self-ping keep-alive. |

> Never commit real tokens, MongoDB passwords, user sessions, or API keys. `sample.env` contains placeholders only.

## Railway deployment

1. Push this repository to GitHub.
2. Open Railway and create **New Project → Deploy from GitHub repo**.
3. Select this repository.
4. Add all required variables from `sample.env` in **Variables**.
5. Railway should build it as a Python/Nixpacks app. `railway.json` sets the start command to `python -m AxiomX`.
6. After deploy, open the generated domain. The `/` route should show the AxiomX landing page.
7. If you want keep-alive pings, set `WEB_URL` to the Railway public URL.

## Heroku deployment

1. Create a Heroku app.
2. Add buildpacks:
   - `heroku/python`
   - `heroku-community/apt` for native packages from `Aptfile` (`ffmpeg`, OpenCV runtime libs, etc.).
   - `heroku-community/apt` if native packages such as `ffmpeg` are needed.
3. Set config vars from `sample.env` in **Settings → Config Vars**.
4. Deploy from GitHub or with the Heroku CLI:

```bash
heroku git:remote -a your-heroku-app-name
git push heroku main
```

5. Scale the web dyno:

```bash
heroku ps:scale web=1
```

Heroku reads `Procfile` and starts `python -m AxiomX`.

## OpenCV / cv2 deploy note

This app uses `cv2` in some plugins. On server platforms, use `opencv-python-headless` instead of desktop `opencv-python`; this avoids GUI/X11 runtime crashes like `ImportError: libxcb.so.1`. Railway and Heroku native package files also include `libxcb1` as an extra compatibility package.

## VPS deployment

```bash
git clone https://github.com/maanavbaby/AxiomX.git
cd AxiomX
python3 -m venv venv
. venv/bin/activate
pip install -U pip
pip install -r requirements.txt
cp sample.env .env
# edit .env with real values
python -m AxiomX
```

For long-running VPS hosting, use `systemd`, `tmux`, or `pm2` to keep the process alive.

</p>

---

## Rich messages and premium emoji (new)
Every text message and every edit the bot sends goes out as a Bot API **rich message**: rich text, in-message **coloured buttons**, quotes and tables, with **premium emoji** only.
This works for python-telegram-bot and for the Pyrogram/Kurigram bot client, through `AxiomX/helpers/rich_layer.py`. If a message cannot be sent as rich (for example photo captions, `MarkdownV2`, web-app buttons), the original sending code runs, so no feature is lost.
Set `RICH_MESSAGES=0` to switch the layer off.

**Premium emoji:** as the owner send `/addpack https://t.me/addemoji/YourPack` (several links work). A normal emoji is replaced by the same emoji from your packs. Use `/setemoji 🔥` with one premium emoji to set a single one by hand. `/packs`, `/rmpack`, `/clearpacks` and `/emojis` manage them. Emoji without a premium version are not shown. The account that owns the bot in @BotFather needs Telegram Premium.

**Heroku:** use the `worker` process (`Procfile`: `worker: python -m AxiomX`). `runtime.txt` was renamed to `runtime.txt.old` because Heroku reads `.python-version` now.

## AI keys and models (updated)
Three AI providers shut down models this bot used, so they were replaced. All model names can be changed with environment variables.
| Feature | Needs | Model (default) |
|---|---|---|
| Chatbot (`/chatbot`) | `CF_ACCOUNT_ID` and `CF_API_TOKEN` (Cloudflare Workers AI, token with Workers AI permission) | `@cf/google/gemma-4-26b-a4b-it`, then GLM 4.7 Flash and Kimi K2.6. Change with `CF_CHAT_MODEL` |
| Groq AI and voice bot | `GROQ_API_KEY` | `openai/gpt-oss-120b`. Change with `GROQ_MODEL` |
| `/gemini` | `GEMINI_API_KEY` | `gemini-3.8-flash`. Change with `GEMINI_MODEL` |
| Image and AI chat via Pollinations, g4f | no key | free |

**Music button:** set `MUSIC_BOT_USERNAME` (with or without @). The "Axiom Music" buttons in start and help open that bot.

## Environment variables (only these are needed)
| Variable | What to put |
|---|---|
| `TOKEN` | bot token from @BotFather |
| `API_ID`, `API_HASH` | from https://my.telegram.org |
| `DB_URL` | MongoDB URL |
| `OWNER_ID` | your numeric Telegram ID (developer and support rights follow it) |
| `SUDO_USERS` | sudo IDs, spaces or commas. Your own ID is added automatically |
| one of `GROQ_API_KEY` / `GEMINI_API_KEY` / `CF_ACCOUNT_ID` + `CF_API_TOKEN` | the chatbot and AI features. The bot tries every key you set, then a free keyless fallback |
| `MUSIC_BOT_USERNAME` | your music bot, used by the "Axiom Music" buttons |

Everything else has a built-in default (`MEDIA_SPOILER=1` puts a spoiler on every photo and video, `RICH_MESSAGES=1` turns the rich layer on).

**Premium emoji follow the owner.** The bot learns whether `OWNER_ID` has Telegram Premium. With Premium, normal emoji become premium emoji from your packs (`/addpack`). Without Premium, emoji are removed everywhere (text, buttons, captions) and the messages are tidied so they still look clean.
