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
    get_custom_loops,
    increment_counter,
    is_captcha_paused,
    is_owo_captcha_message,
    read_config,
    trigger_captcha_pause,
    write_config,
)

ACTIVE_OWO_DISPATCHERS = {}
_DISPATCH_LOCK = threading.Lock()
_MANUAL_LOOP_EVENTS = {}


def _render_loop_command(raw_cmd, owo_prefix="owo"):
    """Substitutes `{prefix}` placeholder with configured OwO prefix."""
    cmd = str(raw_cmd or "").strip()
    if not cmd:
        return ""
    pfx = (owo_prefix or "owo").strip()
    return re.sub(r"\{prefix\}", pfx, cmd, flags=re.IGNORECASE).strip()


def _execute_loop_sequence(loop_obj, sender_fn, default_channel_fn, ev, slot_key="token"):
    """Executes steps of a custom OwO command loop in exact order with per-step delays."""
    steps = loop_obj.get("steps") or []
    if not steps:
        return False
    loop_id = str(loop_obj.get("id", "loop"))
    loop_name = str(loop_obj.get("name", loop_id))
    completed = True

    try:
        for idx, st in enumerate(steps):
            if ev.is_set():
                completed = False
                return False
            cfg = read_config()
            if is_captcha_paused(cfg):
                logger.add_log(f"[LOOP:{loop_name}] Halted cleanly (captcha lock active).")
                completed = False
                break

            owo_prefix = (cfg.get("owo_prefix", "owo") or "owo").strip()
            cmd_text = _render_loop_command(st.get("command", ""), owo_prefix)
            if not cmd_text:
                continue

            target_chan = str(st.get("channel_id") or "").strip() or default_channel_fn(cfg)
            if not target_chan:
                logger.add_log(f"[LOOP:{loop_name}] Skipped step {idx + 1}: no target channel configured.", level="WARNING")
                completed = False
                break

            logger.broadcast_frame({
                "type": "loop_progress",
                "data": {
                    "loop_id": loop_id,
                    "loop_name": loop_name,
                    "step_index": idx,
                    "total_steps": len(steps),
                    "command": cmd_text,
                    "status": "running",
                },
            })
            logger.broadcast_stepper("dispatch", f"[{loop_name}] Step {idx + 1}/{len(steps)}: {cmd_text}")

            ok = sender_fn(target_chan, cmd_text)
            logger.add_log(f"[LOOP:{loop_name}] Step {idx + 1}/{len(steps)} -> `{cmd_text}` (ok={ok}) in {target_chan}")

            if idx < len(steps) - 1:
                delay_s = max(2.0, float(st.get("delay_after_sec", 5.0) or 5.0))
                jitter_s = max(0.0, float(st.get("jitter_sec", 0.0) or 0.0))
                total_wait = delay_s + (random.uniform(0.0, jitter_s) if jitter_s > 0 else 0.0)
                logger.add_log(f"[LOOP:{loop_name}] Waiting {total_wait:.1f}s before step {idx + 2}...")
                if ev.wait(total_wait):
                    completed = False
                    return False
    finally:
        logger.broadcast_frame({
            "type": "loop_progress",
            "data": {
                "loop_id": loop_id,
                "loop_name": loop_name,
                "step_index": -1,
                "total_steps": len(steps),
                "command": "",
                "status": "idle",
            },
        })
        if completed:
            logger.broadcast_stepper("looted", f"[{loop_name}] Sequence completed")
    return completed


def run_custom_loop_once(loop_id, account_slot="token"):
    """Runs a saved custom loop one time immediately on the active Discord account."""
    cfg = read_config()
    if is_captcha_paused(cfg):
        return {"success": False, "error": "Bot paused awaiting captcha verification (.resume required)"}
    loops = get_custom_loops(cfg)
    target = next((l for l in loops if l["id"] == loop_id or l["name"].lower() == str(loop_id).lower()), None)
    if not target:
        return {"success": False, "error": f"Loop '{loop_id}' not found"}
    if not target.get("steps"):
        return {"success": False, "error": f"Loop '{target['name']}' has no steps"}

    with _DISPATCH_LOCK:
        sender = ACTIVE_OWO_DISPATCHERS.get(account_slot) or next(iter(ACTIVE_OWO_DISPATCHERS.values()), None)
    if not sender:
        return {"success": False, "error": "No active Discord account gateway online"}

    def _default_chan(c):
        chans = get_account_channels(c, account_slot)
        return chans[0] if chans else ""

    if not _default_chan(cfg) and not any(s.get("channel_id") for s in target["steps"]):
        return {"success": False, "error": "No target channel configured in Profiles"}

    stop_ev = _MANUAL_LOOP_EVENTS.get(account_slot) or threading.Event()
    threading.Thread(
        target=_execute_loop_sequence,
        args=(target, sender, _default_chan, stop_ev, account_slot),
        daemon=True,
    ).start()
    return {"success": True, "loop_id": target["id"], "name": target["name"], "steps": len(target["steps"])}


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
    """Immediately dispatches an OwO command (single or with args) from UI or Discord handler."""
    parts = str(action or "").strip().split()
    clean_action = parts[0].lower() if parts else ""
    extra_args = " ".join(parts[1:]).strip()
    cmd_map = {
        "cash": "cash",
        "balance": "cash",
        "hunt": "hunt",
        "battle": "battle",
        "pets": "pets",
        "pet": "pets",
        "team": "team",
        "teams": "team",
        "setteam": "setteam",
        "rename": "rename",
        "pray": "pray",
        "curse": "curse",
        "daily": "daily",
        "lb": "lb all",
        "lootbox": "lb all",
        "crate": "crate all",
        "quest": "quest",
        "checklist": "checklist",
        "shop": "shop",
        "inv": "inv",
        "inventory": "inv",
        "vote": "vote",
        "buy": "buy",
        "give": "give",
        "slots": "slots",
        "coinflip": "coinflip",
        "blackjack": "blackjack",
        "lottery": "lottery",
        "highlow": "highlow",
        "mines": "mines",
    }
    base_cmd = cmd_map.get(clean_action)
    if not base_cmd:
        return {"success": False, "error": f"Unknown OwO action: {clean_action}"}

    suffix = f"{base_cmd} {extra_args}".strip() if extra_args else base_cmd
    res = trigger_custom_command(f"{{prefix}} {suffix}", channel_id=channel_id, account_slot=account_slot)
    if res.get("success"):
        res["action"] = clean_action
    return res


def trigger_custom_command(command_text, channel_id="", account_slot="token", respect_captcha=True):
    """Immediately sends any custom command or message (`{prefix}` supported) via active Discord gateway."""
    raw = str(command_text or "").strip()
    if not raw:
        return {"success": False, "error": "Command text cannot be empty"}

    cfg = read_config()
    if respect_captcha and is_captcha_paused(cfg):
        return {"success": False, "error": "Bot paused awaiting captcha verification (.resume required)"}

    owo_prefix = (cfg.get("owo_prefix", "owo") or "owo").strip()
    rendered = _render_loop_command(raw, owo_prefix)
    if not rendered:
        return {"success": False, "error": "Rendered command is empty"}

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

    ok = sender(target_chan, rendered)
    logger.add_log(f"[CUSTOM CMD] `{rendered}` -> {target_chan} (ok={bool(ok)})")
    logger.broadcast_stepper("dispatch", f"Sent `{rendered}`")
    return {"success": bool(ok), "action": "custom", "command": rendered, "channel_id": target_chan}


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
        _MANUAL_LOOP_EVENTS[slot_key] = ev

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

    def _custom_loops_worker():
        if ev.wait(6.0):
            return
        next_run_map = {}
        while not ev.is_set():
            try:
                cfg = read_config()
                if is_captcha_paused(cfg):
                    ev.wait(3.0)
                    continue
                owo_on = str(cfg.get("owo_enabled", "true")).lower() == "true"
                bot_st = str(cfg.get("bot_status", "running")).lower()
                if not owo_on or bot_st != "running":
                    ev.wait(3.0)
                    continue

                loops = get_custom_loops(cfg)
                now = time.time()

                def _pick_chan(c):
                    chans = get_account_channels(c, slot_key)
                    return random.choice(chans) if chans else ""

                for lp in loops:
                    if ev.is_set() or is_captcha_paused():
                        break
                    if not lp.get("enabled") or not lp.get("steps"):
                        continue
                    lid = lp["id"]
                    due = next_run_map.get(lid, 0.0)
                    if now >= due:
                        ok = _execute_loop_sequence(lp, _safe_send, _pick_chan, ev, slot_key=slot_key)
                        repeat_sec = max(5.0, float(lp.get("repeat_every_sec", 300) or 300))
                        next_run_map[lid] = time.time() + repeat_sec
                        if not lp.get("loop_repeat", True) and ok:
                            updated = [
                                (dict(x, enabled=False) if x["id"] == lid else x)
                                for x in get_custom_loops()
                            ]
                            from utils import save_custom_loops
                            saved = save_custom_loops(updated)
                            logger.broadcast_frame({"type": "loops_updated", "data": saved})
            except Exception as e:
                logger.add_log(f"[{slot_key}] Custom Loop worker error: {e}", level="ERROR")
            ev.wait(2.0)

    threading.Thread(target=_automation_loop, daemon=True).start()
    threading.Thread(target=_custom_loops_worker, daemon=True).start()
    logger.add_log(f"OwO Engine + Custom Loop Sequencer armed for account [{slot_key}].")


def unregister_dispatcher(slot_key):
    with _DISPATCH_LOCK:
        ACTIVE_OWO_DISPATCHERS.pop(slot_key, None)
        _MANUAL_LOOP_EVENTS.pop(slot_key, None)
