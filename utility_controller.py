"""
utility_controller.py — Incoming Discord Command Dispatcher & AFK Auto-Responder
"""
import os
import random
import threading
import time

import commands
import logger
from utils import (
    OWO_BOT_ID,
    get_self_info,
    is_authorized,
    is_captcha_paused,
    read_config,
    write_config,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_AFK_REPLY_COOLDOWN = {}
_PHRASES_CACHE = {"mtime": 0.0, "lines": []}


def _load_phrases():
    p = os.path.join(BASE_DIR, "phrases.txt")
    if not os.path.exists(p):
        return []
    try:
        mt = os.path.getmtime(p)
        if _PHRASES_CACHE["mtime"] != mt:
            with open(p, "r", encoding="utf-8") as f:
                _PHRASES_CACHE["lines"] = [line.strip() for line in f if line.strip() and not line.strip().startswith("#")]
                _PHRASES_CACHE["mtime"] = mt
        return _PHRASES_CACHE["lines"]
    except Exception:
        return []


def _pick_afk_reply(cfg, slot_key="token"):
    suf = "" if slot_key == "token" else slot_key[len("token"):]
    idx = int(suf) if suf.isdigit() else 1
    custom_raw = (cfg.get(f"afk_msg{idx}") or cfg.get("afk_msg1") or "").strip()
    if custom_raw:
        choices = [x.strip() for x in custom_raw.split("|") if x.strip()]
        if choices:
            return random.choice(choices)
    phrases = _load_phrases()
    if phrases:
        return random.choice(phrases)
    return "Currently away — automated OwO session active."


def setup(bot, token, slot_key="token", stop_event=None):
    info = get_self_info(token)
    self_id = info.get("id", "")
    ev = stop_event or threading.Event()

    def _update_state(_tok, updates):
        write_config(updates, sync=True)

    @bot.gateway.command
    def _on_command_gateway(resp):
        if ev.is_set() or not resp.event.message:
            return
        m = resp.parsed.auto()
        channel_id = str(m.get("channel_id", "") or "")
        message_id = str(m.get("id", "") or "")
        content = str(m.get("content", "") or "")
        author = m.get("author") or {}
        author_id = str(author.get("id", "") or "")
        author_name = str(author.get("username", "") or "User")
        guild_id = str(m.get("guild_id", "") or "")

        if author.get("bot") or author_id == OWO_BOT_ID:
            return

        cfg = read_config()
        prefix = (cfg.get("prefix", ".") or ".").strip() or "."

        # 1. Authorized Discord Text Command
        if content.startswith(prefix) and len(content) > len(prefix):
            if not is_authorized(author_id, token=token, bot_user_id=self_id):
                return
            state = dict(cfg)
            state["token"] = token
            state["slot_key"] = slot_key
            threading.Thread(
                target=commands.execute,
                args=(content, prefix, state, token, channel_id, author_id, author_name, bot, _update_state, message_id),
                daemon=True,
            ).start()
            return

        # 2. AFK DM Auto-Responder (DMs only, never self, never while captcha locked)
        if not guild_id and author_id and author_id != self_id:
            if is_captcha_paused(cfg) or str(cfg.get("afk_enabled", "false")).lower() != "true":
                return
            now = time.time()
            last_ts = _AFK_REPLY_COOLDOWN.get(author_id, 0.0)
            if now - last_ts < 45.0:
                return
            _AFK_REPLY_COOLDOWN[author_id] = now
            reply_text = _pick_afk_reply(cfg, slot_key=slot_key)
            try:
                bot.sendMessage(channel_id, reply_text)
                logger.add_log(f"[AFK] Replied to {author_name} ({author_id}) in DM.")
            except Exception:
                pass
