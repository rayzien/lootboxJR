"""
commands/history_command.py — Paginated OwO event history command
"""
import math
import logger


def handle_history(bot, token, channel_id, args, state):
    page = 1
    if len(args) > 1 and args[1].isdigit():
        page = max(1, int(args[1]))
    logs = logger.OWO_HISTORY
    per_page = 6
    total_pages = max(1, math.ceil(len(logs) / per_page))
    page = min(page, total_pages)
    slice_rows = logs[(page - 1) * per_page : page * per_page]
    if not slice_rows:
        return ["No OwO history yet."], "OwO History", "> **LOOTBOX JR — HISTORY**\n> No OwO events recorded yet."
    lines = [f"[{r.get('event_type', 'OWO')}] {r.get('item_name', '')} ({r.get('amount', '-')}) @ {r.get('time', '')}" for r in slice_rows]
    msg = (
        f"> ### **LOOTBOX JR — OWO HISTORY (Page {page}/{total_pages})**\n"
        + "\n".join(f"> • `{row}`" for row in lines)
    )
    return lines, f"OwO History ({page}/{total_pages})", msg
