"""
commands/__init__.py — Central Command Router, Message/Reply Tracker & Dispatcher for LOOTBOX JR
"""
from collections import deque
import threading
import time

from utils import mask_secret, patch_discum_nonce

patch_discum_nonce()

from .help_command import get_help_manifest, handle_unknown_command
from .core_commands import (
    handle_ping,
    handle_status,
    handle_prefix,
    handle_say,
    handle_set,
    handle_cid,
    handle_uid,
    handle_addl,
    handle_dashboard,
)
from .owo_commands import (
    handle_owo,
    handle_hunt,
    handle_battle,
    handle_pray,
    handle_daily,
    handle_cash,
    handle_lb,
    handle_loop,
    handle_send,
    handle_cooldown,
    handle_stop,
    handle_resume,
)
from .channel_commands import handle_allow, handle_block
from .history_command import handle_history
from .purge_commands import handle_purge
from .prompt_commands import handle_prompt_action

COMMAND_TRACKER = deque(maxlen=100)
_TRACKER_LOCK = threading.Lock()


def _sanitize_for_log(text, cmd=""):
    val = str(text or "")
    parts = val.split()
    if cmd == "set" and len(parts) >= 3 and parts[1].lower() in ("token", "discord_token"):
        return f"{parts[0]} {parts[1]} {mask_secret(parts[2])}"
    return val


def get_command_tracker(limit=50):
    with _TRACKER_LOCK:
        items = list(COMMAND_TRACKER)
    items.reverse()
    return items[:max(1, int(limit or 50))]


def dispatch_command(cmd, args, content, prefix, state, token, channel_id, author_id, author_name, bot, update_state_func):
    cmd = cmd.lower()

    if cmd == "help":
        query = args[1] if len(args) > 1 else None
        return get_help_manifest(prefix, query)
    if cmd == "ping":
        return handle_ping(bot, token, channel_id, state)
    if cmd == "status":
        return handle_status(bot, token, channel_id, state, args=args)
    if cmd in ("history", "hist", "logs"):
        return handle_history(bot, token, channel_id, args, state)
    if cmd == "allow":
        return handle_allow(bot, token, channel_id, args, state, update_state_func)
    if cmd == "block":
        return handle_block(bot, token, channel_id, args, state, update_state_func)
    if cmd in ("prefix", "prefixx"):
        return handle_prefix(bot, token, channel_id, state, args, update_state_func)
    if cmd in ("say", "echo"):
        return handle_say(bot, token, channel_id, content, prefix, args)
    if cmd == "set":
        return handle_set(bot, token, channel_id, args, state, update_state_func)
    if cmd == "cid":
        return handle_cid(bot, token, channel_id)
    if cmd == "uid":
        return handle_uid(bot, token, channel_id, author_id, args, prefix)
    if cmd in ("addl", "addlistener"):
        return handle_addl(bot, token, channel_id, args, state, update_state_func)
    if cmd in ("dashboard", "dasbaord"):
        return handle_dashboard(bot, token, channel_id, args, state, update_state_func)
    if cmd in ("owo", "start", "dark"):
        return handle_owo(bot, token, channel_id, state, update_state_func)
    if cmd == "hunt":
        return handle_hunt(bot, token, channel_id, state, args, update_state_func)
    if cmd == "battle":
        return handle_battle(bot, token, channel_id, state, args, update_state_func)
    if cmd in ("pray", "curse"):
        return handle_pray(bot, token, channel_id, state, args, update_state_func, mode_hint=cmd)
    if cmd == "daily":
        return handle_daily(bot, token, channel_id, state, args, update_state_func)
    if cmd in ("cash", "bal", "balance", "cowoncy"):
        return handle_cash(bot, token, channel_id, state)
    if cmd in ("lb", "lootbox", "crate", "crates"):
        return handle_lb(bot, token, channel_id, state, args, update_state_func, mode_hint=cmd)
    if cmd in ("loop", "loops"):
        return handle_loop(bot, token, channel_id, state, args=args)
    if cmd in ("send", "cmd", "custom"):
        return handle_send(bot, token, channel_id, content, prefix, args)
    if cmd == "cooldown":
        return handle_cooldown(bot, token, channel_id, prefix)
    if cmd == "stop":
        return handle_stop(bot, token, channel_id, update_state_func, prefix)
    if cmd in ("resume", "verifydone", "unpause"):
        return handle_resume(bot, token, channel_id, state, args=args, update_state_func=update_state_func)
    if cmd in ("purge", "purgeall"):
        return handle_purge(bot, token, channel_id, author_id, args, state)
    if cmd in ("yes", "accept"):
        return handle_prompt_action("yes", bot, channel_id, prefix)
    if cmd in ("no", "disagree"):
        return handle_prompt_action("no", bot, channel_id, prefix)

    return handle_unknown_command(cmd, prefix)


def _send_with_retry(bot, channel_id, text_msg):
    resp = bot.sendMessage(str(channel_id), text_msg)
    status = getattr(resp, "status_code", None)
    if isinstance(status, int) and status == 429:
        retry_after = 1.5
        try:
            retry_after = min(float(resp.json().get("retry_after", 1.5)), 5.0)
        except Exception:
            pass
        time.sleep(retry_after + 0.1)
        resp = bot.sendMessage(str(channel_id), text_msg)
    return resp


def execute(content, prefix, state, token, channel_id, author_id, author_name, bot, update_state_func, message_id=""):
    args = content[len(prefix):].split()
    if not args:
        return None

    cmd = args[0].lower()
    safe_in = _sanitize_for_log(content, cmd)
    in_log = f"CMD IN [ch:{channel_id}] {author_name} ({author_id}) msg_id={message_id or '-'}: {safe_in}"
    print(f"[CMD TRACK] {in_log}")

    res = dispatch_command(cmd, args, content, prefix, state, token, channel_id, author_id, author_name, bot, update_state_func)
    if not res or len(res) < 3:
        return None
    text_msg = res[2]

    record = {
        "ts": time.time(),
        "channel_id": str(channel_id),
        "author_id": str(author_id),
        "author_name": str(author_name),
        "command": cmd,
        "input_msg_id": str(message_id or ""),
        "input_content": safe_in,
        "reply_msg_id": "",
        "reply_status": None,
        "reply_preview": "",
    }

    if text_msg:
        try:
            resp = _send_with_retry(bot, channel_id, text_msg)
            status = getattr(resp, "status_code", None)
            record["reply_status"] = status if isinstance(status, int) else 200
            reply_id = ""
            if resp is not None and hasattr(resp, "json"):
                try:
                    raw = resp.json()
                    if isinstance(raw, dict) and raw.get("id") is not None:
                        reply_id = str(raw["id"])
                except Exception:
                    pass
            record["reply_msg_id"] = reply_id
            preview = " | ".join(line.strip() for line in text_msg.splitlines() if line.strip())[:140]
            record["reply_preview"] = preview
            print(f"[CMD TRACK] REPLY [ch:{channel_id}] HTTP {record['reply_status']} msg_id={reply_id or '-'}: {preview}")
        except Exception as e:
            record["reply_status"] = "ERROR"
            record["reply_preview"] = str(e)[:140]

    with _TRACKER_LOCK:
        COMMAND_TRACKER.append(record)
    return record
