"""
owo_engine.py — Multi-Account OwO Automation, Balance Scraper & Captcha Lock Engine
Dedicated lightweight OwO workflow engine.
"""
import random
import re
import threading
import time

import logger
from utils import (
    OWO_BOT_ID,
    adjust_cowoncy,
    increment_counter,
    is_captcha_paused,
    is_owo_captcha_message,
    read_config,
    trigger_captcha_pause,
    write_config,
)

ACTIVE_OWO_DISPATCHERS = {}
_DISPATCH_LOCK = threading.Lock()


def _slot_suffix(slot_key):
    raw = str(slot_key or "token")
    if raw == "token":
        return ""
    return raw[len("token"):] if raw.startswith("token") else ""


def get_account_channels(cfg, slot_key="token"):
    """Resolves configured channel IDs for a given token slot."""
    suf = _slot_suffix(slot_key)
    raw = (
        cfg.get(f"owo_channel{suf}")
        or cfg.get("owo_channel")
        or cfg.get("selected_channels")
        or ""
    )
    return [c.strip() for c in str(raw).split(",") if c.strip()]


def parse_cowoncy_amount(text):
    """Extracts cowoncy integer balance from an OwO `cash` reply."""
    raw = str(text or "")
    patterns = (
        r"currently have\s*[*_~`]*([\d,]+)[*_~`]*\s*(?:cowoncy|owo coins?)",
        r"have\s*[*_~`]*([\d,]+)[*_~`]*\s*cowoncy",
        r"cowoncy[^0-9]{0,12}([\d,]+)",
    )
    for pat in patterns:
        m = re.search(pat, raw, re.IGNORECASE)
        if m:
            try:
                return int(m.group(1).replace(",", "").strip())
            except ValueError:
                pass
    return None


def parse_owo_message(raw_text="", embeds=None):
    """
    Classifies an OwO bot message/embed into structured event telemetry.
    Returns dict: {"type": ..., "item": ..., "amount": ..., "details": ...} or None.
    """
    parts = [str(raw_text or "")]
    for emb in (embeds or []):
        if isinstance(emb, dict):
            parts.append(str(emb.get("title", "")))
            parts.append(str(emb.get("description", "")))
            author = emb.get("author") or {}
            if isinstance(author, dict):
                parts.append(str(author.get("name", "")))
            for f in (emb.get("fields") or []):
                if isinstance(f, dict):
                    parts.append(f"{f.get('name', '')} {f.get('value', '')}")
    blob = "\n".join(p for p in parts if p).strip()
    low = blob.lower()
    if not blob:
        return None

    # 1. Slow-down / cooldown check
    if any(k in low for k in ("slow down", "please wait", "try again in", "too fast")):
        return {"type": "COOLDOWN", "item": "Rate Limit Pause", "amount": "", "details": blob[:160]}

    # 2. Cowoncy balance check
    bal = parse_cowoncy_amount(blob)
    if bal is not None and ("currently have" in low or "cowoncy" in low):
        return {"type": "CASH", "item": "Cowoncy Sync", "amount": f"{bal:,}", "raw_amount": bal, "details": blob[:180]}

    # 3. Lootbox / Crate reward or open
    if "lootbox" in low or "weapon crate" in low or "opened a crate" in low or "found a" in low and "crate" in low:
        kind = "CRATE" if "crate" in low and "lootbox" not in low else "LOOTBOX"
        item_label = "Weapon Crate" if kind == "CRATE" else "Lootbox"
        return {"type": kind, "item": item_label, "amount": "+1", "details": blob[:200]}

    # 4. Daily reward
    if "claimed your daily" in low or "here is your daily" in low or ("daily" in low and "cowoncy" in low):
        m_gain = re.search(r"([+\d,]+)\s*cowoncy", low)
        amt = f"+{m_gain.group(1)}" if m_gain else "+Daily"
        return {"type": "DAILY", "item": "Daily Cowoncy", "amount": amt, "details": blob[:180]}

    # 5. Hunt
    if "spent 5 cowoncy" in low or "and caught" in low or "you found:" in low:
        extra_box = "lootbox" in low or "crate" in low
        return {
            "type": "HUNT",
            "item": "Hunt Expedition" + (" (+Box)" if extra_box else ""),
            "amount": "+Hunt",
            "found_box": extra_box,
            "details": blob[:200],
        }

    # 6. Battle
    if "went into battle" in low or "won the battle" in low or "lost the battle" in low or ("battle" in low and "xp" in low):
        outcome = "Victory" if "won" in low else ("Defeat" if "lost" in low else "Battle")
        return {"type": "BATTLE", "item": f"OwO Battle ({outcome})", "amount": outcome, "details": blob[:200]}

    # 7. Pray / Curse
    if "puts a curse" in low or "prays for" in low or "lucky" in low and ("pray" in low or "curse" in low):
        kind = "Curse" if "curse" in low else "Pray"
        return {"type": "PRAY", "item": f"OwO {kind}", "amount": "+1", "details": blob[:160]}

    return None


def _is_owo_author(author):
    if not isinstance(author, dict):
        return False
    aid = str(author.get("id", ""))
    uname = str(author.get("username", "") or "").lower()
    return aid == OWO_BOT_ID or (bool(author.get("bot")) and "owo" in uname)


def trigger_owo_action(action, channel_id="", account_slot="token"):
    """Immediately dispatches a single OwO command from the UI or Discord command handler."""
    clean_action = str(action or "").strip().lower()
    cmd_map = {
        "cash": "cash",
        "balance": "cash",
        "hunt": "hunt",
        "battle": "battle",
        "pray": "pray",
        "curse": "curse",
        "daily": "daily",
        "lb": "lb all",
        "lootbox": "lb all",
        "crate": "crate all",
        "quest": "quest",
        "checklist": "checklist",
    }
    suffix = cmd_map.get(clean_action)
    if not suffix:
        return {"success": False, "error": f"Unknown OwO action: {clean_action}"}

    cfg = read_config()
    if is_captcha_paused(cfg):
        return {"success": False, "error": "Bot paused awaiting captcha verification (.resume required)"}

    owo_prefix = (cfg.get("owo_prefix", "owo") or "owo").strip()
    with _DISPATCH_LOCK:
        sender = ACTIVE_OWO_DISPATCHERS.get(account_slot) or next(iter(ACTIVE_OWO_DISPATCHERS.values()), None)
    if not sender:
        return {"success": False, "error": "No active Discord account gateway online"}

    target_chan = str(channel_id or "").strip()
    if not target_chan:
        chans = get_account_channels(cfg, account_slot)
        target_chan = chans[0] if chans else ""
    if not target_chan:
        return {"success": False, "error": "No target channel configured in Profiles"}

    text_cmd = f"{owo_prefix} {suffix}".strip()
    ok = sender(target_chan, text_cmd)
    return {"success": bool(ok), "action": clean_action, "command": text_cmd, "channel_id": target_chan}


def setup(bot, token, slot_key="token", stop_event=None):
    """Attaches OwO message/captcha listeners and automated OwO scheduler to a Discord client."""
    state = {
        "self_id": "",
        "self_name": f"Account {slot_key}",
        "cooldown_until": 0.0,
        "send_lock": threading.Lock(),
        "last_send_ts": 0.0,
    }
    ev = stop_event or threading.Event()

    def _safe_send(channel_id, text_msg):
        if ev.is_set() or not channel_id or not text_msg:
            return False
        with state["send_lock"]:
            gap = time.time() - state["last_send_ts"]
            if gap < 2.3:
                if ev.wait(2.3 - gap):
                    return False
            try:
                resp = bot.sendMessage(str(channel_id), str(text_msg))
                state["last_send_ts"] = time.time()
                code = getattr(resp, "status_code", None)
                if isinstance(code, int) and code == 429:
                    retry_after = 3.0
                    try:
                        retry_after = min(float(resp.json().get("retry_after", 3.0)), 10.0)
                    except Exception:
                        pass
                    logger.add_log(f"[{slot_key}] Discord 429 rate limit — backing off {retry_after:.1f}s", level="WARNING")
                    ev.wait(retry_after)
                    return False
                return code in (200, 201, None)
            except Exception as e:
                logger.add_log(f"[{slot_key}] Send error in {channel_id}: {e}", level="ERROR")
                return False

    with _DISPATCH_LOCK:
        ACTIVE_OWO_DISPATCHERS[slot_key] = _safe_send

    @bot.gateway.command
    def _on_owo_gateway(resp):
        if ev.is_set():
            return
        if resp.event.ready_supplemental or resp.event.ready:
            try:
                user_obj = (resp.raw or {}).get("d", {}).get("user", {})
                if user_obj.get("id"):
                    state["self_id"] = str(user_obj["id"])
                    state["self_name"] = str(user_obj.get("global_name") or user_obj.get("username") or slot_key)
            except Exception:
                pass
            return

        if not resp.event.message:
            return

        m = resp.parsed.auto()
        channel_id = str(m.get("channel_id", "") or "")
        author = m.get("author") or {}
        content = str(m.get("content", "") or "")
        embeds = m.get("embeds") or []
        components = m.get("components") or []
        attachments = m.get("attachments") or []

        if not _is_owo_author(author):
            return

        # 1. Global pre-filter OwO Captcha detection (DMs + all channels)
        is_cap, cap_url = is_owo_captcha_message(content, embeds=embeds, components=components)
        if not is_cap and attachments and any(
            k in content.lower() for k in ("verify", "human", "captcha", "beep")
        ):
            is_cap = True
            cap_url = cap_url or str(attachments[0].get("url", "") or "")

        if is_cap:
            logger.broadcast_stepper("captcha", "Human verification required")
            trigger_captcha_pause(captcha_url=cap_url, channel_id=channel_id, raw_content=content)
            logger.add_owo_history(
                "CAPTCHA",
                "Human Verification Triggered",
                amount="PAUSED",
                details=cap_url or content[:160],
                account_name=state["self_name"],
                status="failed",
            )
            return

        # 2. Check configured channel scope (allow DMs or configured channels)
        cfg = read_config()
        target_channels = get_account_channels(cfg, slot_key)
        guild_id = str(m.get("guild_id", "") or "")
        is_dm = not bool(guild_id)
        if target_channels and not is_dm and channel_id not in target_channels and guild_id not in target_channels:
            return

        # 3. Parse OwO responses
        parsed = parse_owo_message(content, embeds=embeds)
        if not parsed:
            return

        etype = parsed["type"]
        if etype == "COOLDOWN":
            state["cooldown_until"] = time.time() + random.uniform(6.0, 10.0)
            logger.add_log(f"[{slot_key}] OwO cooldown requested — pausing briefly.")
            return

        if etype == "CASH":
            bal = parsed.get("raw_amount")
            if bal is not None:
                logger.broadcast_balance(bal, persist=True)
                logger.add_log(f"[CASH SYNC] {state['self_name']} balance updated: {bal:,} Cowoncy")
                logger.add_owo_history(
                    "CASH",
                    "Cowoncy Balance",
                    amount=f"{bal:,}",
                    details="Synced via OwO cash response",
                    account_name=state["self_name"],
                    status="success",
                )
        elif etype == "HUNT":
            increment_counter("hunt_count", 1)
            if parsed.get("found_box"):
                increment_counter("lootbox_count", 1)
            logger.broadcast_stepper("looted", parsed["item"])
            logger.add_owo_history("HUNT", parsed["item"], parsed["amount"], parsed["details"], account_name=state["self_name"])
        elif etype == "BATTLE":
            increment_counter("battle_count", 1)
            logger.broadcast_stepper("looted", parsed["item"])
            logger.add_owo_history("BATTLE", parsed["item"], parsed["amount"], parsed["details"], account_name=state["self_name"])
        elif etype == "DAILY":
            increment_counter("daily_count", 1)
            logger.add_owo_history("DAILY", parsed["item"], parsed["amount"], parsed["details"], account_name=state["self_name"])
        elif etype == "PRAY":
            increment_counter("pray_count", 1)
            logger.add_owo_history("PRAY", parsed["item"], parsed["amount"], parsed["details"], account_name=state["self_name"])
        elif etype in ("LOOTBOX", "CRATE"):
            key = "crate_count" if etype == "CRATE" else "lootbox_count"
            increment_counter(key, 1)
            logger.add_owo_history(etype, parsed["item"], parsed["amount"], parsed["details"], account_name=state["self_name"])

    def _automation_loop():
        # Let gateway finish READY handshake first
        if ev.wait(4.0):
            return
        last_hunt = 0.0
        last_battle = 0.0
        last_pray = 0.0
        last_daily = 0.0
        last_lb = 0.0
        last_cash = 0.0
        initial_cash_done = False

        while not ev.is_set():
            try:
                cfg = read_config()
                if is_captcha_paused(cfg):
                    ev.wait(3.0)
                    continue

                owo_on = str(cfg.get("owo_enabled", "true")).lower() == "true"
                bot_st = str(cfg.get("bot_status", "running")).lower()
                channels = get_account_channels(cfg, slot_key)

                if not owo_on or bot_st != "running" or not channels:
                    ev.wait(3.0)
                    continue

                now = time.time()
                if now < state["cooldown_until"]:
                    ev.wait(1.5)
                    continue

                target_chan = random.choice(channels)
                prefix = (cfg.get("owo_prefix", "owo") or "owo").strip()

                def _float_cfg(k, default_val, min_val):
                    try:
                        return max(min_val, float(cfg.get(k, default_val) or default_val))
                    except (ValueError, TypeError):
                        return max(min_val, default_val)

                # Cash sync on boot + scheduled interval
                if str(cfg.get("cash_sync_enabled", "true")).lower() == "true":
                    cash_delay = _float_cfg("cash_delay", 1800.0, 300.0)
                    if not initial_cash_done or (now - last_cash) >= cash_delay:
                        logger.broadcast_stepper("dispatch", "Syncing Cowoncy...")
                        if _safe_send(target_chan, f"{prefix} cash"):
                            last_cash = time.time()
                            initial_cash_done = True
                            logger.add_log(f"[{slot_key}] Dispatched `{prefix} cash` in {target_chan}")

                # Hunt loop
                if not is_captcha_paused() and str(cfg.get("hunt_enabled", "true")).lower() == "true":
                    hunt_delay = _float_cfg("hunt_delay", 17.5, 15.0)
                    if (now - last_hunt) >= hunt_delay:
                        logger.broadcast_stepper("scan", "Preparing OwO Hunt...")
                        if _safe_send(target_chan, f"{prefix} hunt"):
                            last_hunt = time.time() + random.uniform(0.6, 3.2)
                            logger.broadcast_stepper("dispatch", f"Sent `{prefix} hunt`")
                            logger.add_log(f"[{slot_key}] Dispatched `{prefix} hunt` in {target_chan}")

                # Battle loop
                if not is_captcha_paused() and str(cfg.get("battle_enabled", "true")).lower() == "true":
                    battle_delay = _float_cfg("battle_delay", 21.0, 16.0)
                    if (time.time() - last_battle) >= battle_delay:
                        if _safe_send(target_chan, f"{prefix} battle"):
                            last_battle = time.time() + random.uniform(0.8, 3.5)
                            logger.broadcast_stepper("dispatch", f"Sent `{prefix} battle`")
                            logger.add_log(f"[{slot_key}] Dispatched `{prefix} battle` in {target_chan}")

                # Pray / Curse loop
                if not is_captcha_paused() and str(cfg.get("pray_enabled", "true")).lower() == "true":
                    pray_delay = _float_cfg("pray_delay", 305.0, 300.0)
                    if (time.time() - last_pray) >= pray_delay:
                        mode = (cfg.get("pray_mode", "pray") or "pray").strip().lower()
                        if mode not in ("pray", "curse"):
                            mode = "pray"
                        if _safe_send(target_chan, f"{prefix} {mode}"):
                            last_pray = time.time() + random.uniform(2.0, 10.0)
                            logger.add_log(f"[{slot_key}] Dispatched `{prefix} {mode}` in {target_chan}")

                # Daily reward check (every 12h)
                if not is_captcha_paused() and str(cfg.get("daily_enabled", "true")).lower() == "true":
                    if (time.time() - last_daily) >= 43200.0:
                        if _safe_send(target_chan, f"{prefix} daily"):
                            last_daily = time.time()
                            logger.add_log(f"[{slot_key}] Dispatched `{prefix} daily` in {target_chan}")

                # Auto-open Lootboxes / Crates every ~10m when enabled
                if not is_captcha_paused() and str(cfg.get("lootbox_enabled", "false")).lower() == "true":
                    if (time.time() - last_lb) >= 600.0:
                        if _safe_send(target_chan, f"{prefix} lb all"):
                            _safe_send(target_chan, f"{prefix} crate all")
                            last_lb = time.time() + random.uniform(15.0, 45.0)
                            logger.add_log(f"[{slot_key}] Auto-opened lootboxes & crates in {target_chan}")

            except Exception as e:
                logger.add_log(f"[{slot_key}] OwO loop error: {e}", level="ERROR")

            ev.wait(1.5)

    threading.Thread(target=_automation_loop, daemon=True).start()
    logger.add_log(f"OwO Engine armed for account [{slot_key}].")


def unregister_dispatcher(slot_key):
    with _DISPATCH_LOCK:
        ACTIVE_OWO_DISPATCHERS.pop(slot_key, None)
