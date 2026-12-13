"""
commands/channel_commands.py — Target channel allow/block commands
"""
from utils import read_config, write_config


def handle_allow(bot, token, channel_id, args, state, update_state_func):
    target = args[1].strip() if len(args) > 1 else str(channel_id)
    cfg = read_config()
    cur = [c.strip() for c in str(cfg.get("owo_channel", "") or "").split(",") if c.strip()]
    if target not in cur:
        cur.append(target)
        write_config({"owo_channel": ",".join(cur)}, sync=True)
        return [f"Allowed channel {target}"], "Channel Allowed", f"> **Channel Allowed:** `{target}` added to `owo_channel`."
    return [f"Already allowed: {target}"], "Channel Allowed", f"> **Already Allowed:** `{target}` is already in active targets."


def handle_block(bot, token, channel_id, args, state, update_state_func):
    target = args[1].strip() if len(args) > 1 else str(channel_id)
    cfg = read_config()
    cur = [c.strip() for c in str(cfg.get("owo_channel", "") or "").split(",") if c.strip()]
    if target in cur:
        cur.remove(target)
        write_config({"owo_channel": ",".join(cur)}, sync=True)
        return [f"Blocked channel {target}"], "Channel Blocked", f"> **Channel Removed:** `{target}` removed from `owo_channel`."
    return [f"Not found: {target}"], "Channel Blocked", f"> **Not Present:** `{target}` was not in `owo_channel`."
