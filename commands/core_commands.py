"""
commands/core_commands.py — Core utility & config commands for LOOTBOX JR (0 Emojis)
"""
from utils import read_config, write_config


def _persist_updates(token, update_state_func, updates):
    if update_state_func:
        try:
            update_state_func(token, updates)
            return
        except Exception:
            pass
    write_config(updates, sync=True)


def handle_ping(bot, token, channel_id, state):
    cfg = read_config()
    st = cfg.get("bot_status", "running").upper()
    lines = ["Connection: ONLINE", f"Bot State: {st}", "Mode: OwO Automation (Zero AI Bloat)"]
    text_msg = (
        f"> **PONG! LOOTBOX JR is ONLINE**\n"
        f"> **Status:** `{st}`  •  **Cowoncy:** `{int(cfg.get('owo_balance', 0) or 0):,}`"
    )
    return lines, "Latency Monitor", text_msg


def _parse_history_count(args, default=5):
    for item in args[2:]:
        s = item.strip()
        if s.isdigit():
            return max(1, min(int(s), 50))
    return default


def handle_status(bot, token, channel_id, state, args=None):
    import logger

    history = logger.OWO_HISTORY
    if args and len(args) >= 2 and args[1].lower() in ("history", "hist", "logs"):
        cnt = _parse_history_count(args, default=5)
        recent = history[:cnt]
        if not recent:
            return ["No OwO history yet."], f"STATUS HISTORY (LAST {cnt})", f"> ### **LOOTBOX JR — HISTORY (Last {cnt})**\n> No OwO events recorded yet."
        rows = [f"> • `[{e.get('event_type', 'OWO')}] {e.get('item_name', '')} ({e.get('amount', '-')}) @ {e.get('time', '')}`" for e in recent]
        msg = f"> ### **LOOTBOX JR — RECENT ACTIVITY (Last {len(recent)})**\n" + "\n".join(rows[:15])
        return [r[2:] for r in rows[:10]], f"STATUS HISTORY (LAST {len(recent)})", msg

    cfg = read_config()
    prefix = cfg.get("prefix", ".") or "."
    owo_on = str(cfg.get("owo_enabled", "true")).lower() == "true"
    paused = str(cfg.get("captcha_paused", "false")).lower() == "true"
    bal = int(str(cfg.get("owo_balance", "0") or "0").replace(",", "") or 0)
    hunts = int(cfg.get("hunt_count", "0") or 0)
    battles = int(cfg.get("battle_count", "0") or 0)
    prays = int(cfg.get("pray_count", "0") or 0)
    lbs = int(cfg.get("lootbox_count", "0") or 0)
    chans = cfg.get("owo_channel", "") or "NOT SET"

    engine_label = "CAPTCHA LOCKED" if paused else ("RUNNING (ONLINE)" if owo_on else "PAUSED / HANGED UP")
    lines = [
        f"ENGINE: {engine_label}",
        f"COWONCY BALANCE: {bal:,}",
        f"HUNTS: {hunts} | BATTLES: {battles} | PRAYS: {prays} | LOOTBOXES: {lbs}",
        f"PREFIX: {prefix} | CHANNELS: {chans}",
    ]
    text_msg = (
        f"> ### **LOOTBOX JR — SYSTEM STATUS**\n"
        f"> **Engine:** `{engine_label}`  •  **Cowoncy:** `{bal:,}`\n"
        f"> **Stats:** Hunts `{hunts}`  •  Battles `{battles}`  •  Prays `{prays}`  •  Lootboxes `{lbs}`\n"
        f"> **Toggles:** Hunt `{cfg.get('hunt_enabled', 'true')}` • Battle `{cfg.get('battle_enabled', 'true')}` • Pray `{cfg.get('pray_enabled', 'true')}` • Daily `{cfg.get('daily_enabled', 'true')}`\n"
        f"> **Channels:** `{chans}`  •  **Prefix:** `{prefix}`"
    )
    return lines, "SYSTEM STATUS", text_msg


def handle_prefix(bot, token, channel_id, state, args, update_state_func):
    cur = state.get("prefix", ".") or "."
    if len(args) >= 2:
        new_p = args[1].strip()[:3]
        if not new_p:
            return None, None, f"> **Error:** Prefix cannot be empty. Usage: `{cur}prefix <char>`"
        _persist_updates(token, update_state_func, {"prefix": new_p})
        return [f"Prefix set to {new_p}"], "Prefix Updated", f"> **Prefix Updated!** Active prefix is now **`{new_p}`**."
    return [f"Current Prefix: {cur}"], "Prefix Config", f"> **Current Prefix:** `{cur}`  •  Usage: `{cur}prefix <char>`"


def handle_say(bot, token, channel_id, content, prefix, args):
    cmd_word = args[0] if args else "say"
    text = content[len(prefix) + len(cmd_word):].strip()
    if text:
        return None, None, text
    return [f"Syntax: {prefix}say <message>"], "Say Usage", f"> **Usage:** `{prefix}say <message>`"


def handle_set(bot, token, channel_id, args, state, update_state_func):
    prefix = state.get("prefix", ".") or "."
    if len(args) < 2:
        text_msg = (
            f"> ### **CONFIG COMMAND (`{prefix}set`)**\n"
            f"> `{prefix}set cid` — Set target OwO channel to this channel (`{channel_id}`)\n"
            f"> `{prefix}set cid <id1,id2>` — Set specific channel ID(s)\n"
            f"> `{prefix}set cid all` — Clear channel filter\n"
            f"> `{prefix}set prefix <char>` — Change command prefix\n"
            f"> `{prefix}set owoprefix <str>` — Change OwO bot prefix (`owo` / `w`)\n"
            f"> `{prefix}set delay <sec>` — Set Hunt interval (min 15s)\n"
            f"> `{prefix}set listener <uid>` — Authorize another user ID"
        )
        return ["Set command usage"], "Set Config", text_msg

    sub = args[1].lower().strip()
    if sub in ("cid", "channel", "channels"):
        raw = " ".join(args[2:]).strip() if len(args) > 2 else str(channel_id)
        if raw.lower() in ("all", "clear", "none", "*"):
            new_cid, label = "", "ALL CHANNELS"
        else:
            new_cid = ",".join(c.strip() for c in raw.split(",") if c.strip())
            label = new_cid
        _persist_updates(token, update_state_func, {"owo_channel": new_cid})
        return [f"owo_channel={label}"], "Channel Configured", f"> **Target OwO Channel Updated!** `owo_channel` set to **`{label}`**."

    if sub == "prefix":
        return handle_prefix(bot, token, channel_id, state, [args[0]] + args[2:], update_state_func)

    if sub in ("owoprefix", "oprefix"):
        val = args[2].strip()[:8] if len(args) > 2 else "owo"
        _persist_updates(token, update_state_func, {"owo_prefix": val})
        return [f"owo_prefix={val}"], "OwO Prefix", f"> **OwO Command Prefix Updated:** `{val}`"

    if sub in ("delay", "huntdelay"):
        try:
            sec = max(15.0, float(args[2]))
        except Exception:
            return ["Invalid delay"], "Delay Error", f"> **Error:** Provide seconds >= 15 (e.g. `{prefix}set delay 18`)."
        _persist_updates(token, update_state_func, {"hunt_delay": str(sec)})
        return [f"hunt_delay={sec}"], "Delay Updated", f"> **Hunt Delay Updated:** `{sec}s`"

    if sub in ("dashboard", "url", "link"):
        return handle_dashboard(bot, token, channel_id, [args[0]] + args[2:], state, update_state_func)

    if sub in ("listener", "listeners"):
        return handle_addl(bot, token, channel_id, [args[0]] + args[2:], state, update_state_func)

    return [f"Unknown set option: {sub}"], "Set Error", f"> **Unknown `{prefix}set` option:** `{sub}`"


def handle_cid(bot, token, channel_id):
    return None, None, f"> **Current Channel ID:** `{channel_id}`"


def handle_uid(bot, token, channel_id, author_id, args, prefix):
    target_uid = author_id
    if len(args) > 1 and args[1].startswith("<@") and args[1].endswith(">"):
        target_uid = args[1].replace("<@", "").replace("!", "").replace(">", "")
    return None, None, f"> **User ID:** `{target_uid}`"


def handle_addl(bot, token, channel_id, args, state, update_state_func):
    prefix = state.get("prefix", ".") or "."
    cfg = read_config()
    raw_existing = cfg.get("listener_id", "self")
    listeners = [x.strip() for x in str(raw_existing).split(",") if x.strip()]

    if len(args) < 2:
        cur = ", ".join(listeners) if listeners else "NONE"
        return [f"Listeners: {cur}"], "Authorized Listeners", f"> ### **AUTHORIZED LISTENERS**\n> **Active `listener_id`:** `{cur}`\n> **Add:** `{prefix}addl <discord_uid>`"

    valid, invalid = [], []
    for part in args[1:]:
        for chunk in part.split(","):
            val = chunk.strip().replace("<@", "").replace("!", "").replace(">", "").strip()
            if not val:
                continue
            if val.lower() == "self" or (val.isdigit() and len(val) >= 10):
                valid.append("self" if val.lower() == "self" else val)
            else:
                invalid.append(val)

    if not valid:
        return ["Invalid listener UID"], "Listener Error", f"> **Invalid Listener UID.** Example: `{prefix}addl 1579902970408214704`"

    added = [u for u in valid if u not in listeners]
    for u in added:
        listeners.append(u)
    updated_str = ",".join(listeners)
    if added:
        _persist_updates(token, update_state_func, {"listener_id": updated_str})

    return [f"Listeners: {updated_str}"], "Authorized Listeners", (
        f"> ### **LOOTBOX JR — AUTHORIZED LISTENERS**\n"
        f"> **Added:** `{', '.join(added) if added else 'None (already present)'}`\n"
        f"> **Active `listener_id`:** `{updated_str}`"
    )


def handle_dashboard(bot, token, channel_id, args, state, update_state_func):
    from web_server import ACTIVE_PORT, get_dashboard_url

    prefix = state.get("prefix", ".") or "."
    cfg = read_config()
    if len(args) >= 2:
        cand = args[1].strip().rstrip("/")
        if cand.lower() in ("clear", "reset", "local", "default"):
            _persist_updates(token, update_state_func, {"dashboard_url": ""})
            resolved = get_dashboard_url(read_config())
            return [f"Dashboard URL: {resolved}"], "Dashboard Link", f"> **Dashboard URL Override Cleared**\n> **Active Link:** {resolved}"
        if not cand.startswith(("http://", "https://")):
            cand = f"https://{cand}"
        _persist_updates(token, update_state_func, {"dashboard_url": cand})
        resolved = get_dashboard_url(read_config())
        return [f"Dashboard URL saved: {cand}"], "Dashboard Link", f"> **Dashboard URL Updated:** {resolved}"

    url = get_dashboard_url(cfg)
    ws_url = url.replace("https://", "wss://", 1).replace("http://", "ws://", 1).rstrip("/") + "/ws"
    env_label = "Render / Public URL" if not url.startswith(("http://localhost", "http://127.0.0.1")) else f"Local Server (port {ACTIVE_PORT})"
    return [f"Dashboard URL: {url}"], "Dashboard Link", (
        f"> ### **LOOTBOX JR — DASHBOARD LINK**\n"
        f"> **URL:** {url}\n"
        f"> **WebSocket:** `{ws_url}`\n"
        f"> **Mode:** `{env_label}`  •  Override: `{prefix}dashboard <url>`"
    )
