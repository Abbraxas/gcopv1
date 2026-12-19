"""Chat completions with automatic fallback. The bot owner needs only ONE of these keys:
Cloudflare (CF_ACCOUNT_ID + CF_API_TOKEN), Groq (GROQ_API_KEY) or Gemini (GEMINI_API_KEY).
Without any key, a free keyless provider is tried last. Model names can be changed with environment variables."""
import logging
import os

log = logging.getLogger("ai_chat")

CF_MODELS = ["@cf/google/gemma-4-26b-a4b-it", "@cf/zai-org/glm-4.7-flash", "@cf/moonshotai/kimi-k2.6"]
GROQ_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
GEMINI_MODELS = ["gemini-3.8-flash", "gemini-3.7-flash"]


def _models(env_name, defaults):
    first = os.getenv(env_name)
    return list(dict.fromkeys(([first] if first else []) + defaults))


def configured() -> list:
    """Names of the providers that have keys."""
    out = []
    if os.getenv("CF_ACCOUNT_ID") and os.getenv("CF_API_TOKEN"):
        out.append("Cloudflare")
    if os.getenv("GROQ_API_KEY") and os.getenv("GROQ_API_KEY") != "0":
        out.append("Groq")
    if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GEMINI_API_KEY"):
        out.append("Gemini")
    return out


def _openai_text(data):
    """Reads the answer from the two reply shapes: {response: ...} and {choices: [{message: {content}}]}."""
    result = data.get("result") if isinstance(data.get("result"), dict) else data
    reply = result.get("response")
    if not reply:
        msg = ((result.get("choices") or [{}])[0].get("message") or {})
        reply = msg.get("content")
    return str(reply).strip() if reply else ""


async def _post(session, url, headers, payload, retry_without=()):
    """POST JSON. If the server answers 400 the optional extras are removed once and it tries again."""
    for attempt in range(2):
        async with session.post(url, headers=headers, json=payload) as r:
            if r.status == 200:
                return await r.json(content_type=None)
            body = (await r.text())[:200]
            if r.status == 400 and attempt == 0 and any(k in payload for k in retry_without):
                payload = {k: v for k, v in payload.items() if k not in retry_without}
                continue
            log.info("AI request failed %s: %s", r.status, body)
            return None
    return None


async def _cloudflare(session, messages):
    acc, tok = os.getenv("CF_ACCOUNT_ID"), os.getenv("CF_API_TOKEN")
    for model in _models("CF_CHAT_MODEL", CF_MODELS):
        data = await _post(session, f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model}",
                           {"Authorization": f"Bearer {tok}"}, {"messages": messages, "max_tokens": 300, "temperature": 0.9})
        text = _openai_text(data) if data else ""
        if text:
            return text
    return ""


async def _groq(session, messages):
    key = os.getenv("GROQ_API_KEY")
    for model in _models("GROQ_MODEL", GROQ_MODELS):
        data = await _post(session, "https://api.groq.com/openai/v1/chat/completions", {"Authorization": f"Bearer {key}"},
                           {"model": model, "messages": messages, "max_tokens": 300, "temperature": 0.9, "reasoning_effort": "low"},
                           retry_without=("reasoning_effort",))
        text = _openai_text(data) if data else ""
        if text:
            return text
    return ""


async def _gemini(session, messages):
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GEMINI_API_KEY")
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in messages if m["role"] != "system"]
    for model in _models("GEMINI_MODEL", GEMINI_MODELS):
        data = await _post(session, f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                           {"x-goog-api-key": key}, {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                                                    "generationConfig": {"temperature": 0.9, "maxOutputTokens": 300}})
        try:
            parts = data["candidates"][0]["content"]["parts"] if data else []
            text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        except (KeyError, IndexError, TypeError):
            text = ""
        if text:
            return text
    return ""


async def _keyless(session, messages):
    """Last resort, no key. May stop working at any time."""
    data = await _post(session, "https://text.pollinations.ai/openai", {}, {"model": "openai", "messages": messages})
    return _openai_text(data) if data else ""


async def complete(session, messages) -> str:
    """Tries every configured provider in turn and returns the first answer, or '' when all failed."""
    order = []
    if "Cloudflare" in configured():
        order.append(_cloudflare)
    if "Groq" in configured():
        order.append(_groq)
    if "Gemini" in configured():
        order.append(_gemini)
    order.append(_keyless)
    for provider in order:
        try:
            text = await provider(session, messages)
            if text:
                return text
        except Exception as e:
            log.info("%s failed: %s: %s", provider.__name__, type(e).__name__, e)
    return ""
