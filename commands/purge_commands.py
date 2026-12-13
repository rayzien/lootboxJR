"""
commands/purge_commands.py — Self-message purge utility
"""
import threading
import time


def handle_purge(bot, token, channel_id, author_id, args, state):
    count = 10
    if len(args) > 1 and args[1].isdigit():
        count = max(1, min(int(args[1]), 50))

    def _run_purge():
        try:
            import requests
            headers = {"Authorization": token}
            r = requests.get(f"https://discord.com/api/v9/channels/{channel_id}/messages?limit=50", headers=headers, timeout=6)
            if r.status_code != 200:
                return
            deleted = 0
            for m in r.json():
                if deleted >= count:
                    break
                if str((m.get("author") or {}).get("id")) == str(author_id):
                    requests.delete(f"https://discord.com/api/v9/channels/{channel_id}/messages/{m['id']}", headers=headers, timeout=5)
                    deleted += 1
                    time.sleep(0.75)
        except Exception:
            pass

    threading.Thread(target=_run_purge, daemon=True).start()
    return [f"Purging up to {count} self messages"], "Purge", f"> **Purge Initiated:** Cleaning up to `{count}` recent self message(s) in this channel."
