import asyncio
import time
import html
import re
from functools import lru_cache
from AxiomX import SUPPORT_CHAT, UPDATE_CHANNEL, BOT_NAME
from AxiomX.helpers.pyro_utils import gen_link
from AxiomX import font, MODULE, HELP_CMD_IMG, HELP_MODULE_IMG, pbot
from AxiomX.plugins.base import SE
from AxiomX.helpers.misc import help_button, help_keyboard_data, get_help_button
from pyrogram.enums import ButtonStyle
from pyrogram import filters as pfilters, types as ptypes
import config

_ESCAPE_PATTERN = re.compile(r'([_*\[\]()~`>#+=|{}.!-])')
_ASTERISK_PATTERN = re.compile(r'(?<!\*)\*(?!\*)')
_NEWLINE_PATTERN = re.compile(r'\n{3,}')
_CODE_BLOCK_PATTERN = re.compile(r'```\s*\n?([^`]+?)```')
_INLINE_CODE_PATTERN = re.compile(r'`([^`\n]+)`')
_BOLD_PATTERN = re.compile(r'\*\*([^*\n]+?)\*\*')
_ITALIC_PATTERN = re.compile(r'(?<!\*)\*(?!\*)([^*\n]+?)(?<!\*)\*(?!\*)')
_SPECIAL_CHARS_PATTERN = re.compile(r'[^\w\s\-_!@#$%^&*()+={}[\]|\\:";\'<>,.?/~`]')
_ZERO_WIDTH_PATTERN = re.compile(r'[\u2060\u200b\ufeff]')

help_pagination_sessions = {}
_cleanup_task = None
_bot_info_cache = None

async def get_cached_bot_info(client):
    global _bot_info_cache
    if _bot_info_cache is None:
        _bot_info_cache = await client.get_me()
    return _bot_info_cache

@lru_cache(maxsize=256)
def escape_markdown_v2(text: str) -> str:
    return _ESCAPE_PATTERN.sub(r'\\\1', text)


def convert_markdown_for_pyrogram(text: str) -> str:
    if not text:
        return text
    return _NEWLINE_PATTERN.sub('\n\n', text)

def safe_markdown_text(text) -> str:
    if not text:
        return "No help available for this module."
    text = str(text).strip()
    if not text:
        return "No help available for this module."
    text = html.unescape(text)
    text = _ZERO_WIDTH_PATTERN.sub('', text)
    text = _CODE_BLOCK_PATTERN.sub(r'```\n\1\n```', text)
    text = _INLINE_CODE_PATTERN.sub(r'`\1`', text)
    text = _BOLD_PATTERN.sub(r'**\1**', text)
    text = _ITALIC_PATTERN.sub(r'__\1__', text)
    return convert_markdown_for_pyrogram(text)

@lru_cache(maxsize=128)
def clean_module_name(name: str) -> str:
    if not name:
        return "Unknown Module"
    cleaned = str(name).strip()
    return _SPECIAL_CHARS_PATTERN.sub('', cleaned)

def convert_to_pyrogram_buttons(telegram_pages) -> list:
    pyrogram_pages = []
    for page in telegram_pages:
        pyrogram_page = []
        for row in page:
            pyrogram_row = []
            for button in row:
                try:
                    if button.callback_data:
                        pyrogram_row.append(ptypes.InlineKeyboardButton(text=font(button.text), callback_data=button.callback_data, style=ButtonStyle.SUCCESS))
                except AttributeError:
                    try:
                        if button.url:
                            pyrogram_row.append(ptypes.InlineKeyboardButton(text=font(button.text), url=button.url, style=ButtonStyle.SUCCESS))
                    except AttributeError:
                        continue
            if pyrogram_row:
                pyrogram_page.append(pyrogram_row)
        if pyrogram_page:
            pyrogram_pages.append(pyrogram_page)
    return pyrogram_pages

async def cleanup_old_sessions():
    while True:
        await asyncio.sleep(3600)
        cutoff = time.time() - 3600
        global help_pagination_sessions
        help_pagination_sessions = {k: v for k, v in help_pagination_sessions.items() if v.get("timestamp", 0) > cutoff}

def get_or_create_session(session_id: str, user_id: int, page_num: int = 0) -> dict:
    if session_id not in help_pagination_sessions:
        telegram_pages = help_keyboard_data(user_id=user_id, columns=config.BTN_COLUMNS, rows=config.BTN_ROWS)
        pages = convert_to_pyrogram_buttons(telegram_pages)
        help_pagination_sessions[session_id] = {"pages": pages, "current_page": page_num, "timestamp": time.time(), "user_id": user_id}
    else:
        help_pagination_sessions[session_id]["timestamp"] = time.time()
    return help_pagination_sessions[session_id]

def build_pagination_buttons(page_num: int, total_pages: int, user_id: int) -> list:
    if total_pages <= 1:
        return [ptypes.InlineKeyboardButton(font('❌Close'), callback_data=f"delete#{user_id}", style=ButtonStyle.DANGER)]
    if page_num == 0:
        return [ptypes.InlineKeyboardButton(font('❌Close'), callback_data=f"delete#{user_id}", style=ButtonStyle.DANGER), ptypes.InlineKeyboardButton(font('➡️Next'), callback_data=f"helpcq_next#{user_id}#{page_num}", style=ButtonStyle.PRIMARY)]
    elif page_num == total_pages - 1:
        return [ptypes.InlineKeyboardButton(font('⬅️Back'), callback_data=f"helpcq_back#{user_id}#{page_num}", style=ButtonStyle.PRIMARY), ptypes.InlineKeyboardButton(font('❌Close'), callback_data=f"delete#{user_id}", style=ButtonStyle.DANGER)]
    else:
        return [ptypes.InlineKeyboardButton(font('⬅️Back'), callback_data=f"helpcq_back#{user_id}#{page_num}", style=ButtonStyle.PRIMARY), ptypes.InlineKeyboardButton(font('➡️Next'), callback_data=f"helpcq_next#{user_id}#{page_num}", style=ButtonStyle.PRIMARY)]

@pbot.on_callback_query(pfilters.regex('^stream'))
async def stream_callback(client, query):
    await query.answer(font("⏳ Generating stream link..."))
    data = query.data
    user = query.from_user
    user_id = int(data.split('#')[1])
    if user.id != user_id:
        return await query.answer(font('💀 This is not yours!'), show_alert=True)
    msg = query.message
    log_msg = await msg.forward(config.FILE_DB_CHANNEL)
    watch, download = gen_link(log_msg)
    caption = f"```\n{msg.caption}```"
    caption += ('\n\n✨ **Your stream link has been generated**:\n\n' f'📺 **Watch link**: {watch}\n' f'📩 **Download link**: {download}\n\n' f'❤️ **By {client.me.username}**')
    buttons = [[ptypes.InlineKeyboardButton(font('Watch 📺'), url=watch, style=ButtonStyle.PRIMARY), ptypes.InlineKeyboardButton(font('Download 📩'), url=download, style=ButtonStyle.SUCCESS)]]
    await query.edit_message_caption(caption=caption, reply_markup=ptypes.InlineKeyboardMarkup(buttons))

@pbot.on_callback_query(pfilters.regex('^helpcq'))
async def help_pagination_callback(client, query):
    user = query.from_user
    data = query.data.split('#')
    cmd = data[0]
    user_id = int(data[1])
    page_num = int(data[2])
    
    if user.id != user_id:
        return await query.answer("⚠️ Don't trigger others commands!", show_alert=True)
    
    if cmd == "helpcq_next":
        page_num += 1
        await query.answer()
    elif cmd == "helpcq_back":
        page_num -= 1
        await query.answer()
    
    session_id = f"{query.message.chat.id}_{query.message.id}"
    session = get_or_create_session(session_id, user_id, page_num)
    pages = session["pages"]
    total_pages = len(pages)
    page_num = max(0, min(page_num, total_pages - 1))
    session["current_page"] = page_num
    
    pagination_buttons = build_pagination_buttons(page_num, total_pages, user_id)
    current_page_buttons = [list(row) for row in pages[page_num]]
    current_page_buttons.append(pagination_buttons)
    current_page_buttons.append([ptypes.InlineKeyboardButton(font("🔄 Back"), callback_data=f"back_{user.id}", style=ButtonStyle.PRIMARY)])
    
    try:
        await query.edit_message_reply_markup(reply_markup=ptypes.InlineKeyboardMarkup(current_page_buttons))
    except Exception as e:
        print(f"Error updating markup: {e}")

@pbot.on_callback_query(pfilters.regex('^delete'))
async def delete_message_callback(client, query):
    message = query.message
    data = query.data
    user_id = int(data.split("#")[1]) if "#" in data else int(data.replace("delete", ""))
    
    if query.from_user.id == user_id:
        await query.answer(font("⛔ Deleting..."), show_alert=False)
        await message.delete()
        return
    
    try:
        member = await message.chat.get_member(query.from_user.id)
        if member.status in [ptypes.ChatMemberStatus.ADMINISTRATOR, ptypes.ChatMemberStatus.OWNER]:
            await query.answer(font("⛔ Deleting..."), show_alert=False)
            await message.delete()
            return
    except:
        pass
    
    await query.answer("❌ You can't delete this message!", show_alert=True)

@pbot.on_callback_query(pfilters.regex('^help_callback'))
async def music_help_callback(client, query):
    user = query.from_user
    data = query.data.split()
    
    if len(data) < 2:
        return await query.answer(font("❌ Invalid callback data!"), show_alert=True)
    
    callback_type = data[1]
    if len(data) >= 3 and data[2].isdigit():
        user_id = int(data[2])
        if user.id != user_id:
            return await query.answer("⚠️ Don't trigger others commands!", show_alert=True)
    
    await query.answer(f"Music help for {callback_type}")

@pbot.on_callback_query(pfilters.regex('^help_'))
async def module_help_callback(client, query):
    user = query.from_user
    data = query.data.split("_")
    
    if len(data) < 2:
        return await query.answer(font("❌ Invalid callback data!"), show_alert=True)
    if not data[-1].isdigit():
        return await query.answer(font("❌ Invalid callback data!"), show_alert=True)
    
    user_id = int(data[-1])
    if user.id != user_id:
        return await query.answer("⚠️ Don't trigger others commands!", show_alert=True)
    
    if len(data) == 2:
        await query.answer(font("Here is the help menu..."))
        await asyncio.sleep(0.1)
        
        page_num = 0
        session_id = f"{query.message.chat.id}_{query.message.id}"
        session = get_or_create_session(session_id, user_id, page_num)
        pages = session["pages"]
        total_pages = len(pages)
        
        pagination_buttons = build_pagination_buttons(page_num, total_pages, user.id)
        current_page_buttons = [list(row) for row in pages[page_num]]
        current_page_buttons.append(pagination_buttons)
        current_page_buttons.append([ptypes.InlineKeyboardButton(font("🔄 Back"), callback_data=f"back_{user.id}", style=ButtonStyle.PRIMARY)])
        
        mention = f'<a href="tg://user?id={user.id}">{html.escape(user.first_name)}</a>'
        caption = (
            f"•─ ⋅ ⋅ ⋅ ─────── ⋅ • ⋅ ─────── ⋅ ⋅ ⋅ ─•\n"
            f"<blockquote><b>Hii  {mention}!\n\n"
            f"Need help or want to support us?\n\n"
            f"- /support : connect with our support.\n"
            f"- /donate : for information about donations!\n"
            f"- /privacy : know how we protect your privacy.\n"
            f"- ɪη ᴧ ɢꝛσυᴘ: ɢєᴛ ʏσυꝛ ɢꝛσυᴘ sєᴛᴛɪηɢs.</b></blockquote>\n"
            f"•─ ⋅ ⋅ ⋅ ─────── ⋅ • ⋅ ─────── ⋅ ⋅ ⋅ ─•"
        )
        
        try:
            await query.message.delete()
        except:
            pass

        import random
        from AxiomX.plugins.base import _sp
        await _sp(cid=query.message.chat.id, p=config.HELP_CMD_IMG, c=caption, rm=ptypes.InlineKeyboardMarkup(current_page_buttons), eid=random.choice(SE))
        
    elif len(data) == 3:
        module_key = data[1]
        await query.answer(f"Here is the help for {module_key}")
        await asyncio.sleep(0.1)
        
        help_text = MODULE.get(module_key, "No help found for this module.")
        try:
            clean_help_text = safe_markdown_text(help_text)
            clean_module_name_display = clean_module_name(module_key)
            text = (
                f"**⚡ Help for the module**: **{clean_module_name_display.upper()}**\n\n"
                f"{clean_help_text}"
            )
            buttons = [[ptypes.InlineKeyboardButton(font("🔄 Back"), callback_data=f"help_{user.id}", style=ButtonStyle.PRIMARY)]]

            if len(text) > 1024:
                try:
                    await query.message.delete()
                except:
                    pass
                await client.send_message(
                    chat_id=query.message.chat.id,
                    text=text,
                    reply_markup=ptypes.InlineKeyboardMarkup(buttons),
                    disable_web_page_preview=True
                )
            else:
                await query.edit_message_caption(caption=text, reply_markup=ptypes.InlineKeyboardMarkup(buttons))
        except Exception as e:
            print(f"Error in module help for {module_key}: {e}")
            try:
                fallback_text = f"**Help for module: {module_key.upper()}**\n\n{str(help_text)}"
                fallback_text = html.escape(fallback_text)
                buttons = [[ptypes.InlineKeyboardButton(font("🔄 Back"), callback_data=f"help_{user.id}", style=ButtonStyle.PRIMARY)]]
                await query.edit_message_caption(caption=fallback_text, reply_markup=ptypes.InlineKeyboardMarkup(buttons))
            except Exception as fallback_error:
                print(f"Fallback error for {module_key}: {fallback_error}")
                plain_text = f"Help for module: {module_key}\n\n{str(help_text)[:500]}"
                if len(str(help_text)) > 500:
                    plain_text += "..."
                buttons = [[ptypes.InlineKeyboardButton(font("Back"), callback_data=f"help_{user.id}", style=ButtonStyle.PRIMARY)]]
                await query.edit_message_caption(caption=plain_text, reply_markup=ptypes.InlineKeyboardMarkup(buttons))

@pbot.on_callback_query(pfilters.regex(r"^back_[0-9]+$"))
async def back_to_start_callback(client, query):
    data = query.data.split("_")
    
    if len(data) < 2 or not data[1].isdigit():
        return await query.answer(font("❌ Invalid callback data!"), show_alert=True)
    
    user_id = int(data[1])
    if query.from_user.id != user_id:
        return await query.answer("⚠️ You can't trigger others commands!", show_alert=True)
    
    await query.answer(font("Here is the start menu..."))

    user = query.from_user
    mention = f'<a href="tg://user?id={user.id}">{html.escape(user.first_name)}</a>'
    bot_info = await get_cached_bot_info(client)
    bot_mention = f'<a href="tg://user?id={bot_info.id}">{html.escape(bot_info.first_name)}</a>'
    bot_username = bot_info.username
    
    support_url = SUPPORT_CHAT if SUPPORT_CHAT.startswith("http") else f'https://t.me/{SUPPORT_CHAT.lstrip("@")}'
    update_url = UPDATE_CHANNEL if UPDATE_CHANNEL.startswith("http") else f'https://t.me/{UPDATE_CHANNEL.lstrip("@")}'
    
    buttons = [
        [ptypes.InlineKeyboardButton(font('＋ Integrate In Your Chat  ＋'), url=f'https://t.me/{bot_username}?startgroup=true', style=ButtonStyle.DANGER)],
        [ptypes.InlineKeyboardButton(font('Help And Commands 🛠️'), callback_data=f'help_{user_id}', style=ButtonStyle.DANGER)],
        [ptypes.InlineKeyboardButton(font('OwnerAxiom'), user_id=config.AXIOM_UID, style=ButtonStyle.PRIMARY),
         ptypes.InlineKeyboardButton(font('Axiom Music ♫︎'), url=__import__('config').MUSIC_BOT_URL, style=ButtonStyle.SUCCESS)],
         [ptypes.InlineKeyboardButton(font('Axiom Updates ⎘'), url=update_url, style=ButtonStyle.SUCCESS),
         ptypes.InlineKeyboardButton(font('Axiom Support ☏'), url=support_url, style=ButtonStyle.SUCCESS)]
    ]
    caption = (
        f"👋 Hey {mention}!\n\n"
        f"I am <b>{bot_mention}</b>, your AI-powered group guardian designed to manage and protect your chats effortlessly.\n\n"
        f"✨ <b>Core Features:</b>\n"
        f"• 70+ Advanced AI Modules\n"
        f"• Smart NSFW & Abuse Detection\n"
        f"• Intelligent ChatBot & Moderation\n"
        f"• Complete Group Security Suite\n\n"
        f"•─ ⋅ ⋅ ⋅ ─────── ⋅ • ⋅ ─────── ⋅ ⋅ ⋅ ─•\n\n"
        f"💡 Tap the <b>/help</b> button below to explore my commands!"
    )
    
    try:
        await query.message.delete()
    except:
        pass

    import random
    from AxiomX.plugins.base import _sp
    await _sp(cid=query.message.chat.id, p=config.PM_START_IMG, c=caption, rm=ptypes.InlineKeyboardMarkup(buttons), eid=random.choice(SE))
