"""
interaction_handler.py — Manual & Automated Discord Component Click & Reaction Helper
"""
import requests
import logger

_ACTIVE_BOT = None


def set_bot(bot):
    global _ACTIVE_BOT
    _ACTIVE_BOT = bot


def _get_token():
    if _ACTIVE_BOT and hasattr(_ACTIVE_BOT, "_Client__user_token"):
        return _ACTIVE_BOT._Client__user_token
    from utils import read_config
    return read_config().get("token", "")


def react_to_message(channel_id, message_id, emoji):
    if not channel_id or not message_id or not emoji:
        return {"success": False, "error": "Channel ID, Message ID, and Emoji are required"}
    try:
        if _ACTIVE_BOT:
            _ACTIVE_BOT.addReaction(str(channel_id), str(message_id), str(emoji))
            logger.add_log(f"Reaction '{emoji}' pushed to message {message_id}")
            return {"success": True, "action": "react"}
        token = _get_token()
        if not token:
            return {"success": False, "error": "No active Discord token"}
        from urllib.parse import quote
        enc = quote(str(emoji), safe="")
        r = requests.put(
            f"https://discord.com/api/v9/channels/{channel_id}/messages/{message_id}/reactions/{enc}/@me",
            headers={"Authorization": token},
            timeout=6,
        )
        ok = r.status_code in (200, 204)
        return {"success": ok, "action": "react", "error": "" if ok else f"HTTP {r.status_code}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def click_button(channel_id, message_id, button_label="", custom_id=""):
    if not channel_id or not message_id:
        return {"success": False, "error": "Channel ID and Message ID are required"}
    try:
        token = _get_token()
        if not token:
            return {"success": False, "error": "No active Discord token"}
        headers = {"Authorization": token, "Content-Type": "application/json"}
        msg_resp = requests.get(
            f"https://discord.com/api/v9/channels/{channel_id}/messages/{message_id}",
            headers=headers,
            timeout=6,
        )
        if msg_resp.status_code != 200:
            return {"success": False, "error": f"Message fetch HTTP {msg_resp.status_code}"}
        msg_data = msg_resp.json()
        app_id = (msg_data.get("author") or {}).get("id")
        guild_id = msg_data.get("guild_id")
        target_custom_id = custom_id
        if not target_custom_id:
            for row in (msg_data.get("components") or []):
                for comp in (row.get("components") or []):
                    lbl = str(comp.get("label") or "").lower()
                    if not button_label or button_label.lower() in lbl:
                        target_custom_id = comp.get("custom_id")
                        break
                if target_custom_id:
                    break
        if not target_custom_id or not app_id:
            return {"success": False, "error": "Matching component button not found"}

        if _ACTIVE_BOT and hasattr(_ACTIVE_BOT, "click"):
            session_id = _ACTIVE_BOT.gateway.session_id if hasattr(_ACTIVE_BOT, "gateway") else "session"
            _ACTIVE_BOT.click(app_id, str(channel_id), str(message_id), 3, session_id, guildID=guild_id, data={"component_type": 2, "custom_id": target_custom_id})
            logger.add_log(f"Clicked component button '{button_label or target_custom_id}' on {message_id}")
            return {"success": True, "action": "click_button"}
        return {"success": False, "error": "Gateway click client offline"}
    except Exception as e:
        return {"success": False, "error": str(e)}
