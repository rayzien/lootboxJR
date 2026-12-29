"""
commands/owo_commands.py — OwO Automation & Captcha Resume Commands (0 Emojis)
"""
from owo_engine import run_custom_loop_once, trigger_custom_command, trigger_owo_action
from utils import get_custom_loops, read_config, resume_from_captcha, save_custom_loops, write_config


def _toggle_bool_key(key, label, update_state_func, token, args=None):
    cfg = read_config()
    cur = str(cfg.get(key, "true")).lower() == "true"
    if args and len(args) >= 2 and args[1].lower() in ("on", "true", "enable"):
        new_val = True
    elif args and len(args) >= 2 and args[1].lower() in ("off", "false", "disable"):
        new_val = False
    else:
        new_val = not cur
    str_val = "true" if new_val else "false"
    updates = {key: str_val}
    if key == "owo_enabled":
        updates["bot_status"] = "running" if new_val else "hanged_up"
    if update_state_func:
        update_state_func(token, updates)
    else:
        write_config(updates, sync=True)
    status_str = "ENGAGED (ON)" if new_val else "PAUSED (OFF)"
    return [f"{label}: {status_str}"], f"{label} Toggled", f"> **{label}:** `{status_str}`"


def handle_owo(bot, token, channel_id, state, update_state_func):
    return _toggle_bool_key("owo_enabled", "OwO Automation Engine", update_state_func, token)


def handle_hunt(bot, token, channel_id, state, args, update_state_func):
    if args and len(args) >= 2 and args[1].lower() == "now":
        res = trigger_owo_action("hunt", channel_id=channel_id)
        return [str(res)], "OwO Hunt", f"> **Hunt Dispatched:** `{res.get('command', 'owo hunt')}`" if res.get("success") else f"> **Error:** `{res.get('error')}`"
    return _toggle_bool_key("hunt_enabled", "Auto Hunt", update_state_func, token, args)


def handle_battle(bot, token, channel_id, state, args, update_state_func):
    if args and len(args) >= 2 and args[1].lower() == "now":
        res = trigger_owo_action("battle", channel_id=channel_id)
        return [str(res)], "OwO Battle", f"> **Battle Dispatched:** `{res.get('command', 'owo battle')}`" if res.get("success") else f"> **Error:** `{res.get('error')}`"
    return _toggle_bool_key("battle_enabled", "Auto Battle", update_state_func, token, args)


def handle_pray(bot, token, channel_id, state, args, update_state_func, mode_hint="pray"):
    if args and len(args) >= 2 and args[1].lower() in ("pray", "curse"):
        mode = args[1].lower()
        write_config({"pray_mode": mode, "pray_enabled": "true"}, sync=True)
        return [f"Pray mode={mode}"], "Pray Mode", f"> **Auto {mode.title()} ENGAGED**"
    if args and len(args) >= 2 and args[1].lower() == "now":
        res = trigger_owo_action(mode_hint, channel_id=channel_id)
        return [str(res)], "OwO Pray", f"> **Dispatched:** `{res.get('command', 'owo pray')}`" if res.get("success") else f"> **Error:** `{res.get('error')}`"
    return _toggle_bool_key("pray_enabled", f"Auto {mode_hint.title()}", update_state_func, token, args)


def handle_daily(bot, token, channel_id, state, args, update_state_func):
    if args and len(args) >= 2 and args[1].lower() in ("on", "off", "true", "false"):
        return _toggle_bool_key("daily_enabled", "Auto Daily", update_state_func, token, args)
    res = trigger_owo_action("daily", channel_id=channel_id)
    if res.get("success"):
        return ["Dispatched daily"], "OwO Daily", f"> **Daily Dispatched:** `{res.get('command', 'owo daily')}`"
    return [f"Error: {res.get('error')}"], "OwO Daily", f"> **Error:** `{res.get('error')}`"


def handle_cash(bot, token, channel_id, state):
    res = trigger_owo_action("cash", channel_id=channel_id)
    cfg = read_config()
    bal = int(str(cfg.get("owo_balance", "0") or "0").replace(",", "") or 0)
    if res.get("success"):
        return [f"Balance sync requested (current cached: {bal:,})"], "Cowoncy Sync", (
            f"> **Cowoncy Sync Dispatched (`{res.get('command')}`)**\n"
            f"> **Last Recorded Balance:** `{bal:,}` Cowoncy"
        )
    return [f"Cached Balance: {bal:,}"], "Cowoncy Balance", f"> **Cached Cowoncy:** `{bal:,}` *(Gateway dispatch: {res.get('error')})*"


def handle_lb(bot, token, channel_id, state, args, update_state_func, mode_hint="lb"):
    if args and len(args) >= 2 and args[1].lower() in ("on", "off", "true", "false"):
        return _toggle_bool_key("lootbox_enabled", "Auto Lootbox/Crate Opener", update_state_func, token, args)
    act = "crate" if "crate" in mode_hint else "lb"
    res = trigger_owo_action(act, channel_id=channel_id)
    if res.get("success"):
        return [f"Dispatched {res.get('command')}"], "Lootbox Trigger", f"> **Triggered:** `{res.get('command')}`"
    return [f"Error: {res.get('error')}"], "Lootbox Trigger", f"> **Error:** `{res.get('error')}`"


def handle_cooldown(bot, token, channel_id, prefix):
    cfg = read_config()
    lines = [
        f"Hunt Delay: {cfg.get('hunt_delay', '17.5')}s + jitter",
        f"Battle Delay: {cfg.get('battle_delay', '21.0')}s + jitter",
        f"Pray Delay: {cfg.get('pray_delay', '305.0')}s + jitter",
        f"Cash Sync: {cfg.get('cash_delay', '1800.0')}s",
    ]
    text_msg = (
        f"> ### **LOOTBOX JR — COOLDOWNS & JITTER**\n"
        f"> **Hunt:** `{cfg.get('hunt_delay', '17.5')}s`  •  **Battle:** `{cfg.get('battle_delay', '21.0')}s`\n"
        f"> **Pray:** `{cfg.get('pray_delay', '305.0')}s`  •  **Cash Sync:** `{cfg.get('cash_delay', '1800.0')}s`\n"
        f"> Use `{prefix}set delay <sec>` to tune Hunt cooldown."
    )
    return lines, "Cooldowns", text_msg


def handle_stop(bot, token, channel_id, update_state_func, prefix):
    updates = {"owo_enabled": "false", "bot_status": "hanged_up"}
    if update_state_func:
        update_state_func(token, updates)
    else:
        write_config(updates, sync=True)
    return ["Emergency Halt"], "Emergency Halt", f"> **EMERGENCY HALT!** OwO automation paused.\n> Type `{prefix}owo` to re-enable."


def handle_resume(bot, token, channel_id, state, args=None, update_state_func=None):
    prefix = (state or {}).get("prefix", ".") or "."
    res = resume_from_captcha(restore_auto=True)
    eng = "RUNNING (ONLINE)" if res["owo_enabled"] else "PAUSED"
    lines = ["Captcha Lock: CLEARED", f"OwO Engine: {eng}", "Supabase Sync: COMPLETE"]
    text_msg = (
        f"> ### **LOOTBOX JR — HUMAN VERIFIED & RESUMED**\n"
        f"> **Captcha Lock:** `CLEARED`  •  **OwO Engine:** `{eng}`\n"
        f"> **Tip:** Type `{prefix}status` for live stats or `{prefix}dashboard` for the Web UI."
    )
    return lines, "Human Verification Cleared", text_msg


def handle_loop(bot, token, channel_id, state, args=None):
    """Lists, toggles, or immediately executes custom Loop Maker sequences."""
    prefix = (state or {}).get("prefix", ".") or "."
    loops = get_custom_loops()
    if not args or len(args) < 2:
        if not loops:
            return ["No custom loops configured"], "Custom Loops", f"> No custom loops configured. Create chains in Web UI `{prefix}dashboard` -> Loops."
        rows = [
            f"> • **`{lp['name']}`** (`{lp['id']}`) — `{'ON' if lp.get('enabled') else 'OFF'}` • `{len(lp.get('steps') or [])}` step(s) • repeat `{lp.get('repeat_every_sec')}s`"
            for lp in loops
        ]
        msg = "> ### **LOOTBOX JR — CUSTOM LOOPS**\n" + "\n".join(rows) + f"\n> Use `{prefix}loop run <name>` or `{prefix}loop on <name>`."
        return [lp["name"] for lp in loops], "Custom Loops", msg

    sub = args[1].strip().lower()
    query = " ".join(args[2:]).strip().lower() if len(args) > 2 else ""
    if sub == "run":
        target = query or (loops[0]["id"] if loops else "")
        res = run_custom_loop_once(target)
        if res.get("success"):
            return [f"Loop running: {res.get('name')}"], "Loop Dispatched", f"> **Loop Started:** `{res.get('name')}` ({res.get('steps')} steps)"
        return [f"Loop error: {res.get('error')}"], "Loop Error", f"> **Loop Error:** `{res.get('error')}`"

    if sub in ("on", "off", "enable", "disable"):
        enable_val = sub in ("on", "enable")
        matched = False
        for lp in loops:
            if not query or lp["id"].lower() == query or lp["name"].lower() == query:
                lp["enabled"] = enable_val
                matched = True
        if not matched:
            return [f"Loop '{query}' not found"], "Loop Error", f"> **Not Found:** `{query}`"
        save_custom_loops(loops)
        state_lbl = "ENABLED" if enable_val else "DISABLED"
        return [f"Loop {state_lbl}"], "Custom Loop", f"> **Custom Loop `{query or 'all'}`:** `{state_lbl}`"

    return ["Unknown loop subcommand"], "Loop Usage", f"> Usage: `{prefix}loop` | `{prefix}loop run <name>` | `{prefix}loop on|off <name>`"


def handle_send(bot, token, channel_id, content, prefix, args):
    """Dispatches any custom OwO or raw Discord command (`{prefix}` supported) immediately."""
    cmd_word = args[0] if args else "send"
    raw = content[len(prefix) + len(cmd_word):].strip()
    if not raw:
        return [f"Syntax: {prefix}send <command>"], "Custom Send Usage", f"> **Usage:** `{prefix}send <command>` (supports `{{prefix}}`, e.g. `{prefix}send {{prefix}} slots 100`)"
    res = trigger_custom_command(raw, channel_id=channel_id)
    if res.get("success"):
        return [f"Sent custom command: {res.get('command')}"], "Custom Command Sent", f"> **Dispatched:** `{res.get('command')}`"
    return [f"Error: {res.get('error')}"], "Custom Send Error", f"> **Error:** `{res.get('error')}`"
