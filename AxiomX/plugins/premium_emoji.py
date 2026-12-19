from AxiomX import pbot as app
from AxiomX.helpers import rich_layer
from pyrogram import filters, enums
import html
import config

__module__ = "𝐄ᴍᴏᴊɪ 𝐏ᴀᴄᴋꜱ✨"

__help__ = """
*Emoji Packs ✨*

*Description:*
Owner tool. Add premium emoji packs so every message uses premium emoji. A normal emoji is replaced by the SAME emoji from your packs (fire stays fire). Emoji without a premium version are not shown.

*Commands (owner only):*
❂ `/addpack <link>` – Add one or more premium emoji packs
❂ `/setemoji <emoji>` – Send with one premium emoji to set it by hand
❂ `/packs` – Show saved packs
❂ `/rmpack <name>` – Remove a pack
❂ `/clearpacks` – Remove all packs and hand-set emoji
❂ `/emojis` – How many emoji are mapped

*Example:*
`/addpack https://t.me/addemoji/YourPack`
`/setemoji 🔥` with a premium 🔥 in the same message
"""


def _owner(m):
    u = m.from_user
    return bool(u) and u.id in {config.OWNER_ID, config.AXIOM_OWNER_ID, *config.DEV_LIST}


@app.on_message(filters.command(["addpack", "emojipack"]), group=-900)
async def addpack(_, m):
    if not _owner(m):
        return
    links = m.command[1:]
    if not links:
        return await m.reply_text("<b>Add emoji packs</b>\nSend: <code>/addpack https://t.me/addemoji/PackName</code>\nSeveral links are fine.", parse_mode=enums.ParseMode.HTML)
    lines = []
    for ref in links:
        try:
            name, title, items = await rich_layer.fetch_pack(ref)
            rich_layer.PACKS[name] = items
            lines.append(f"✅ <b>{html.escape(title)}</b>: {len(items)} emoji")
        except Exception as e:
            lines.append(f"❌ <code>{html.escape(ref[-30:])}</code>: {html.escape(str(e)[:80])}")
    rich_layer.rebuild()
    await rich_layer.save_db()
    await m.reply_text("\n".join(lines) + f"\n\n<b>{len(rich_layer.PREMIUM)}</b> emoji are mapped now.", parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command("setemoji"), group=-900)
async def setemoji(_, m):
    if not _owner(m):
        return
    custom = [e for e in (m.entities or []) if e.type == enums.MessageEntityType.CUSTOM_EMOJI]
    if len(m.command) < 2 or not custom:
        return await m.reply_text("Send: <code>/setemoji 🔥</code> followed by one premium emoji, in the same message.", parse_mode=enums.ParseMode.HTML)
    char = rich_layer.norm(m.command[1])
    rich_layer.OVERRIDES[char] = str(custom[0].custom_emoji_id)
    rich_layer.rebuild()
    await rich_layer.save_db()
    await m.reply_text(f"✅ {html.escape(m.command[1])} will now use that premium emoji.", parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command("packs"), group=-900)
async def packs(_, m):
    if not _owner(m):
        return
    if not rich_layer.PACKS:
        return await m.reply_text("No packs yet. Use <code>/addpack link</code>.", parse_mode=enums.ParseMode.HTML)
    text = "\n".join(f"• <code>{html.escape(n)}</code>: {len(i)} emoji" for n, i in rich_layer.PACKS.items())
    await m.reply_text("<b>Saved packs</b>\n" + text + "\n\nRemove one with /rmpack name.", parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command("rmpack"), group=-900)
async def rmpack(_, m):
    if not _owner(m) or len(m.command) < 2:
        return
    name = m.command[1].rstrip("/").split("/")[-1]
    if rich_layer.PACKS.pop(name, None) is None:
        return await m.reply_text("Pack not found. See /packs.")
    rich_layer.rebuild()
    await rich_layer.save_db()
    await m.reply_text("✅ Pack removed.")


@app.on_message(filters.command("clearpacks"), group=-900)
async def clearpacks(_, m):
    if not _owner(m):
        return
    rich_layer.PACKS.clear()
    rich_layer.OVERRIDES.clear()
    rich_layer.rebuild()
    await rich_layer.save_db()
    await m.reply_text("✅ All packs and hand-set emoji were cleared.")


@app.on_message(filters.command("emojis"), group=-900)
async def emojis(_, m):
    if not _owner(m):
        return
    await m.reply_text(f"✨ <b>{len(rich_layer.PREMIUM)}</b> emoji are mapped.\nPacks: {len(rich_layer.PACKS)}. Hand-set: {len(rich_layer.OVERRIDES)}.", parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.user(config.OWNER_ID) & filters.incoming, group=-1000)
async def _owner_message_premium(_, m):
    """Any message from the owner tells the bot whether the owner has Premium. The update is not stopped."""
    if m.from_user is not None:
        rich_layer.set_premium(bool(getattr(m.from_user, "is_premium", False)))


@app.on_callback_query(filters.user(config.OWNER_ID), group=-1000)
async def _owner_button_premium(_, q):
    rich_layer.set_premium(bool(getattr(q.from_user, "is_premium", False)))
