"""
utils.py — Shared Config, Multi-Account, OwO Captcha Lock & Discord Helpers for LOOTBOX JR
"""
import itertools
import os
import random
import re
import threading
import time
from dotenv import load_dotenv

load_dotenv()

PROJECT_NAME = os.getenv("PROJECT_NAME", "LOOTBOX JR")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OWO_BOT_ID = "408785106942164992"

DEFAULT_CONFIG = {
    "token": "",
    "token_status": "enabled",
    "owo_channel": "",
    "listener_id": "self",
    "prefix": ".",
    "owo_prefix": "owo",
    "owo_enabled": "true",
    "hunt_enabled": "true",
    "battle_enabled": "true",
    "pray_enabled": "true",
    "pray_mode": "pray",
    "daily_enabled": "true",
    "lootbox_enabled": "false",
    "quest_enabled": "false",
    "cash_sync_enabled": "true",
    "hunt_delay": "17.5",
    "battle_delay": "21.0",
    "pray_delay": "305.0",
    "cash_delay": "1800.0",
    "afk_enabled": "false",
    "notifications_enabled": "true",
    "owo_balance": "0",
    "hunt_count": "0",
    "battle_count": "0",
    "pray_count": "0",
    "daily_count": "0",
    "lootbox_count": "0",
    "crate_count": "0",
    "bot_status": "running",
    "captcha_paused": "false",
    "captcha_url": "",
    "captcha_channel_id": "",
    "captcha_detected_at": "",
    "captcha_prev_owo": "",
    "dashboard_url": "",
    "custom_loops": "",
}

DEFAULT_STARTER_LOOPS = [
    {
        "id": "econ_starter_1",
        "name": "Economy Routine",
        "enabled": False,
        "loop_repeat": True,
        "repeat_every_sec": 3600,
        "steps": [
            {"command": "{prefix} cash", "delay_after_sec": 5.0, "jitter_sec": 1.0, "channel_id": ""},
            {"command": "{prefix} daily", "delay_after_sec": 6.0, "jitter_sec": 2.0, "channel_id": ""},
            {"command": "{prefix} quest", "delay_after_sec": 6.0, "jitter_sec": 2.0, "channel_id": ""},
            {"command": "{prefix} checklist", "delay_after_sec": 6.0, "jitter_sec": 2.0, "channel_id": ""},
            {"command": "{prefix} inv", "delay_after_sec": 5.0, "jitter_sec": 1.0, "channel_id": ""},
        ],
    }
]


def normalize_custom_loops(loops_raw):
    """Normalizes custom sequential loop definitions into clean, validated dicts."""
    import json
    if isinstance(loops_raw, str):
        s = loops_raw.strip()
        if not s:
            return [dict(DEFAULT_STARTER_LOOPS[0], steps=[dict(st) for st in DEFAULT_STARTER_LOOPS[0]["steps"]])]
        try:
            loops_raw = json.loads(s)
        except Exception:
            return []
    if not isinstance(loops_raw, list):
        return []

    cleaned = []
    for idx, item in enumerate(loops_raw):
        if not isinstance(item, dict):
            continue
        lid = re.sub(r"[^a-zA-Z0-9_-]", "", str(item.get("id") or f"loop_{idx + 1}")) or f"loop_{idx + 1}"
        name = str(item.get("name") or f"Custom Loop {idx + 1}").strip()[:80]
        enabled = bool(item.get("enabled", False))
        loop_repeat = bool(item.get("loop_repeat", True))
        try:
            repeat_every = max(5.0, float(item.get("repeat_every_sec", 300) or 300))
        except (ValueError, TypeError):
            repeat_every = 300.0

        raw_steps = item.get("steps") if isinstance(item.get("steps"), list) else []
        norm_steps = []
        for st in raw_steps:
            if not isinstance(st, dict):
                continue
            cmd = str(st.get("command") or "").strip()[:300]
            if not cmd:
                continue
            try:
                delay_after = max(2.0, float(st.get("delay_after_sec", 5.0) or 5.0))
            except (ValueError, TypeError):
                delay_after = 5.0
            try:
                jitter = max(0.0, min(60.0, float(st.get("jitter_sec", 0.0) or 0.0)))
            except (ValueError, TypeError):
                jitter = 0.0
            norm_steps.append({
                "command": cmd,
                "delay_after_sec": round(delay_after, 2),
                "jitter_sec": round(jitter, 2),
                "channel_id": str(st.get("channel_id") or "").strip(),
            })

        cleaned.append({
            "id": lid,
            "name": name,
            "enabled": enabled,
            "loop_repeat": loop_repeat,
            "repeat_every_sec": round(repeat_every, 2),
            "steps": norm_steps,
        })
    return cleaned


def get_custom_loops(config=None):
    """Returns normalized custom OwO command sequences from config / Supabase `lbjr_config`."""
    cfg = config if config is not None else read_config()
    raw = cfg.get("custom_loops", "")
    if not str(raw or "").strip():
        return normalize_custom_loops("")
    return normalize_custom_loops(raw)


def save_custom_loops(loops_list):
    """Validates and persists custom command sequences synchronously to Supabase/config."""
    import json
    norm = normalize_custom_loops(loops_list)
    write_config({"custom_loops": json.dumps(norm)}, sync=True)
    return norm

_NONCE_COUNTER = itertools.count()
_NONCE_LOCK = threading.Lock()
_CONFIG_RW_LOCK = threading.RLock()
_SUPABASE_ENV_ONLY_KEYS = {"supabase_url", "supabase_key", "supabase_access_token", "supabase_enabled"}
_REMOTE_CFG_CACHE = {"data": None, "ts": 0.0}
_REMOTE_CFG_LOCK = threading.Lock()
_RECENT_LOCAL_WRITES = {}
_RECENT_LOCAL_DELETES = {}
_TOKEN_RECONCILE_CALLBACKS = []
self_info_cache = {}


def register_token_reconcile_callback(fn):
    """Registers a callback invoked immediately whenever account tokens or statuses change."""
    if callable(fn) and fn not in _TOKEN_RECONCILE_CALLBACKS:
        _TOKEN_RECONCILE_CALLBACKS.append(fn)


def _trigger_token_reconcile_if_needed(keys):
    if any(str(k).startswith(("token", "owo_channel", "captcha_")) for k in (keys or ())):
        for fn in list(_TOKEN_RECONCILE_CALLBACKS):
            try:
                fn()
            except Exception:
                pass


def is_render_env():
    """Returns True when running on Render.com."""
    return (
        os.environ.get("RENDER", "").strip().lower() == "true"
        or bool(os.environ.get("RENDER_SERVICE_NAME", "").strip())
        or bool(os.environ.get("RENDER_SERVICE_ID", "").strip())
        or bool(os.environ.get("RENDER_EXTERNAL_URL", "").strip())
        or bool(os.environ.get("RENDER_INSTANCE_ID", "").strip())
    )


def generate_discord_nonce(*_args, **_kwargs):
    """Generates a unique millisecond+counter Discord snowflake nonce."""
    with _NONCE_LOCK:
        seq = next(_NONCE_COUNTER) & 0x3FF
    ts_ms = int(time.time() * 1000) - 1420070400000
    rand_bits = random.randint(0, 0xFFF)
    return str((ts_ms << 22) | (rand_bits << 10) | seq)


def patch_discum_nonce():
    """Patches discum's integer-second calculateNonce to prevent same-second dedup."""
    try:
        import discum.utils.nonce as _nonce_mod
        import discum.messages.messages as _msg_mod
        _nonce_mod.calculateNonce = generate_discord_nonce
        if hasattr(_msg_mod, "calculateNonce"):
            _msg_mod.calculateNonce = generate_discord_nonce
        return True
    except Exception:
        return False


def _is_supabase_env_active():
    url = os.environ.get("SUPABASE_URL", "").strip()
    key = (os.environ.get("SUPABASE_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    enabled = os.environ.get("SUPABASE_ENABLED", "true").strip().lower() not in ("false", "0", "off", "no")
    return bool(enabled and url and key)


def read_local_config(config_path=None):
    """Reads local config.txt fallback without touching Supabase."""
    config = {}
    target_path = config_path or os.path.join(BASE_DIR, "config.txt")
    if os.path.exists(target_path):
        try:
            with open(target_path, "r", encoding="utf-8") as f:
                for line in f:
                    s = line.strip()
                    if not s or s.startswith("#") or "=" not in s:
                        continue
                    k, v = s.split("=", 1)
                    key = k.strip()
                    if key and key not in _SUPABASE_ENV_ONLY_KEYS:
                        config[key] = v.strip()
        except Exception:
            pass
    return config


def set_cached_remote_config(cfg_dict):
    if not isinstance(cfg_dict, dict):
        return
    clean = {k: str(v) for k, v in cfg_dict.items() if k and k not in _SUPABASE_ENV_ONLY_KEYS}
    with _REMOTE_CFG_LOCK:
        _REMOTE_CFG_CACHE["data"] = clean
        _REMOTE_CFG_CACHE["ts"] = time.time()


def invalidate_remote_config_cache():
    with _REMOTE_CFG_LOCK:
        _REMOTE_CFG_CACHE["data"] = None
        _REMOTE_CFG_CACHE["ts"] = 0.0


def _merge_defaults(cfg):
    merged = dict(DEFAULT_CONFIG)
    merged.update({k: str(v) for k, v in (cfg or {}).items() if k and k not in _SUPABASE_ENV_ONLY_KEYS})
    return merged


def read_config():
    """Reads config from Supabase `lbjr_config` when active; otherwise reads `config.txt`."""
    with _CONFIG_RW_LOCK:
        if _is_supabase_env_active():
            now = time.time()
            with _REMOTE_CFG_LOCK:
                if _REMOTE_CFG_CACHE["data"] is not None and (now - _REMOTE_CFG_CACHE["ts"]) < 3.0:
                    return _merge_defaults(_REMOTE_CFG_CACHE["data"])
            try:
                import supabase
                store = supabase.get_supabase_store()
                if store.is_configured():
                    remote = store.pull_config()
                    if remote:
                        now_r = time.time()
                        clean = {k: v for k, v in remote.items() if k and k not in _SUPABASE_ENV_ONLY_KEYS}
                        with _REMOTE_CFG_LOCK:
                            for dk, dts in list(_RECENT_LOCAL_DELETES.items()):
                                if now_r - dts < 8.0:
                                    clean.pop(dk, None)
                                else:
                                    _RECENT_LOCAL_DELETES.pop(dk, None)
                            for lk, (lv, lts) in list(_RECENT_LOCAL_WRITES.items()):
                                if now_r - lts < 8.0:
                                    clean[lk] = lv
                                else:
                                    _RECENT_LOCAL_WRITES.pop(lk, None)
                        set_cached_remote_config(clean)
                        return _merge_defaults(clean)
            except Exception:
                pass
        return _merge_defaults(read_local_config())


def write_config(config_dict, sync=True):
    """Atomically merges updates into Supabase `lbjr_config` (and `config.txt` if present)."""
    config_path = os.path.join(BASE_DIR, "config.txt")
    raw_updates = dict(config_dict or {})
    delete_keys = [
        str(k).strip()
        for k in (raw_updates.pop("_delete_keys", []) or [])
        if str(k).strip() and str(k).strip() not in _SUPABASE_ENV_ONLY_KEYS
    ]
    updates = {
        str(k): str(v)
        for k, v in raw_updates.items()
        if k and str(k) not in _SUPABASE_ENV_ONLY_KEYS
    }

    if delete_keys:
        delete_config_keys(delete_keys)
    if not updates:
        return read_config()

    with _CONFIG_RW_LOCK:
        if _is_supabase_env_active():
            with _REMOTE_CFG_LOCK:
                cached = dict(_REMOTE_CFG_CACHE["data"]) if _REMOTE_CFG_CACHE["data"] is not None else None
            current = cached if cached is not None else read_config()
            current = {k: str(v) for k, v in current.items() if k and k not in _SUPABASE_ENV_ONLY_KEYS}
            current.update(updates)
            now_w = time.time()
            with _REMOTE_CFG_LOCK:
                for uk, uv in updates.items():
                    _RECENT_LOCAL_DELETES.pop(uk, None)
                    _RECENT_LOCAL_WRITES[uk] = (uv, now_w)
            set_cached_remote_config(current)
            try:
                import supabase
                store = supabase.get_supabase_store()
                if store.is_configured():
                    delta_push = dict(updates)
                    if sync:
                        ok = store.push_config(delta_push)
                        if not ok:
                            supabase.run_async_sync(lambda d=delta_push: store.push_config(d))
                    else:
                        supabase.run_async_sync(lambda d=delta_push: store.push_config(d))
            except Exception as e:
                print(f"[{PROJECT_NAME}] Supabase config sync error: {e}")
            if os.path.exists(config_path):
                try:
                    with open(config_path, "w", encoding="utf-8") as f:
                        for k, v in current.items():
                            f.write(f"{k}={v}\n")
                except Exception:
                    pass
            _trigger_token_reconcile_if_needed(updates.keys())
            return _merge_defaults(current)

        current = {k: str(v) for k, v in read_local_config(config_path).items() if k and k not in _SUPABASE_ENV_ONLY_KEYS}
        current.update(updates)
        try:
            with open(config_path, "w", encoding="utf-8") as f:
                for k, v in current.items():
                    f.write(f"{k}={v}\n")
        except Exception as e:
            print(f"[{PROJECT_NAME}] Config write error: {e}")
        _trigger_token_reconcile_if_needed(updates.keys())
        return _merge_defaults(current)


def delete_config_keys(keys):
    """Deletes removed keys from cache, Supabase `lbjr_config`, and `config.txt`."""
    target_keys = [str(k).strip() for k in (keys or []) if str(k).strip() and str(k).strip() not in _SUPABASE_ENV_ONLY_KEYS]
    if not target_keys:
        return read_config()
    config_path = os.path.join(BASE_DIR, "config.txt")
    with _CONFIG_RW_LOCK:
        if _is_supabase_env_active():
            with _REMOTE_CFG_LOCK:
                cached = dict(_REMOTE_CFG_CACHE["data"]) if _REMOTE_CFG_CACHE["data"] is not None else None
            current = cached if cached is not None else read_config()
            now_d = time.time()
            with _REMOTE_CFG_LOCK:
                for dk in target_keys:
                    current.pop(dk, None)
                    _RECENT_LOCAL_WRITES.pop(dk, None)
                    _RECENT_LOCAL_DELETES[dk] = now_d
            set_cached_remote_config(current)
            try:
                import supabase
                store = supabase.get_supabase_store()
                if store.is_configured():
                    store.delete_config_keys(target_keys)
            except Exception as e:
                print(f"[{PROJECT_NAME}] Supabase delete error: {e}")
            if os.path.exists(config_path):
                try:
                    with open(config_path, "w", encoding="utf-8") as f:
                        for k, v in current.items():
                            f.write(f"{k}={v}\n")
                except Exception:
                    pass
            _trigger_token_reconcile_if_needed(target_keys)
            return _merge_defaults(current)

        current = {k: str(v) for k, v in read_local_config(config_path).items() if k and k not in _SUPABASE_ENV_ONLY_KEYS}
        for dk in target_keys:
            current.pop(dk, None)
        try:
            with open(config_path, "w", encoding="utf-8") as f:
                for k, v in current.items():
                    f.write(f"{k}={v}\n")
        except Exception:
            pass
        _trigger_token_reconcile_if_needed(target_keys)
        return _merge_defaults(current)


def mask_secret(value):
    val = (value or "").strip()
    if not val:
        return "NOT SET"
    if len(val) <= 10:
        return "*" * len(val)
    return f"{val[:6]}...{val[-4:]}"


def adjust_cowoncy(delta=0, absolute=None):
    """Atomically updates `owo_balance` under _CONFIG_RW_LOCK."""
    with _CONFIG_RW_LOCK:
        cfg = read_config()
        if absolute is not None:
            new_bal = max(0, int(str(absolute).replace(",", "").strip() or 0))
        else:
            try:
                old_bal = int(str(cfg.get("owo_balance", "0") or "0").replace(",", "").strip() or 0)
            except (ValueError, TypeError):
                old_bal = 0
            new_bal = max(0, old_bal + int(delta))
        write_config({"owo_balance": str(new_bal)}, sync=True)
        return new_bal


def increment_counter(key, delta=1):
    """Atomically increments a numeric config stat counter (hunt_count, battle_count, etc.)."""
    with _CONFIG_RW_LOCK:
        cfg = read_config()
        try:
            old_val = int(float(cfg.get(key, "0") or 0))
        except (ValueError, TypeError):
            old_val = 0
        new_val = max(0, old_val + int(delta))
        write_config({key: str(new_val)}, sync=False)
        return new_val


def extract_owo_captcha_url(text):
    """Extracts the OwO verification URL from text or embeds."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    m = re.search(r"https?://(?:www\.)?owobot\.com/captcha[^\s>\"'\)\]<]*", raw, re.IGNORECASE)
    if not m:
        m = re.search(r"https?://verify\.[^\s>\"'\)\]<]+", raw, re.IGNORECASE)
    if not m:
        m = re.search(r"https?://[^\s>\"'\)\]<]+", raw, re.IGNORECASE)
    if not m:
        return ""
    return m.group(0).rstrip(".,;!?")


def is_owo_captcha_message(raw_text="", embeds=None, components=None):
    """Returns (matched, url) when an OwO message triggers a human verification captcha."""
    blob_parts = [str(raw_text or "")]
    for emb in (embeds or []):
        if isinstance(emb, dict):
            blob_parts.append(str(emb.get("title", "")))
            blob_parts.append(str(emb.get("description", "")))
            url = emb.get("url", "")
            if url:
                blob_parts.append(str(url))
            for f in (emb.get("fields") or []):
                if isinstance(f, dict):
                    blob_parts.append(str(f.get("name", "")))
                    blob_parts.append(str(f.get("value", "")))
    for row in (components or []):
        if isinstance(row, dict):
            for comp in (row.get("components") or []):
                if isinstance(comp, dict):
                    if comp.get("url"):
                        blob_parts.append(str(comp.get("url")))
                    if comp.get("label"):
                        blob_parts.append(str(comp.get("label")))
    full_blob = "\n".join(blob_parts)
    low = full_blob.lower()

    url = extract_owo_captcha_url(full_blob)
    triggers = (
        "verify that you are human",
        "are you a real human",
        "complete your captcha",
        "owobot.com/captcha",
        "beep boop",
        "please use the link below",
        "human verification",
        "i need to check if you are human",
        "if you have trouble solving",
    )
    matched = any(t in low for t in triggers) or ("owobot.com/captcha" in low)
    return matched, (url if "owobot.com" in url.lower() or "verify" in url.lower() or matched else "")


def is_captcha_paused(config=None):
    cfg = config if config is not None else read_config()
    return str((cfg or {}).get("captcha_paused", "false") or "false").strip().lower() == "true"


def trigger_captcha_pause(captcha_url="", channel_id="", raw_content=""):
    """Halts all OwO workers immediately, persists captcha URL + state to Supabase, and alerts UI."""
    clean_url = extract_owo_captcha_url(captcha_url) or extract_owo_captcha_url(raw_content) or str(captcha_url or "").strip()
    with _CONFIG_RW_LOCK:
        cfg = read_config()
        already_paused = is_captcha_paused(cfg)
        prev_owo = cfg.get("captcha_prev_owo") if already_paused else (
            "true" if str(cfg.get("owo_enabled", "true")).lower() != "false" else "false"
        )
        updates = {
            "captcha_paused": "true",
            "bot_status": "captcha_detected",
            "captcha_url": clean_url or str(cfg.get("captcha_url", "") or ""),
            "captcha_channel_id": str(channel_id or cfg.get("captcha_channel_id", "") or ""),
            "captcha_detected_at": str(int(time.time())),
            "captcha_prev_owo": prev_owo or "true",
            "owo_enabled": "false",
        }
        updated = write_config(updates, sync=True)

    try:
        import logger
        logger.add_log(
            f"[CAPTCHA DETECTED] OwO human verification required! Link: {updated.get('captcha_url') or 'Check Discord DMs/Channel'}",
            level="ERROR",
        )
        logger.notify_captcha_alert(
            updated.get("captcha_url", ""),
            channel_id=updated.get("captcha_channel_id", ""),
            detected_at=updated.get("captcha_detected_at", ""),
        )
    except Exception:
        pass
    return updated


def resume_from_captcha(restore_auto=True):
    """Clears persistent OwO captcha lock in Supabase, restores worker state, and notifies UI."""
    with _CONFIG_RW_LOCK:
        invalidate_remote_config_cache()
        cfg = read_config()
        was_paused = is_captcha_paused(cfg)
        prev_owo_raw = str(cfg.get("captcha_prev_owo", "") or "").strip().lower()
        should_restore = restore_auto and (prev_owo_raw != "false")
        updates = {
            "captcha_paused": "false",
            "bot_status": "running" if should_restore else "hanged_up",
            "captcha_url": "",
            "captcha_channel_id": "",
            "captcha_detected_at": "",
            "captcha_prev_owo": "",
        }
        if should_restore:
            updates["owo_enabled"] = "true"
        updated = write_config(updates, sync=True)

    try:
        import logger
        logger.add_log(
            f"[HUMAN VERIFIED] OwO captcha lock cleared (owo_enabled={updated.get('owo_enabled')}, status={updated.get('bot_status')}).",
            level="INFO",
        )
        logger.notify_captcha_resumed(updated)
    except Exception:
        pass
    return {
        "resumed": True,
        "was_paused": was_paused,
        "owo_enabled": updated.get("owo_enabled", "true") == "true",
        "bot_status": updated.get("bot_status", "running"),
        "config": updated,
    }


def get_self_info(token):
    if not token:
        return {"id": "", "username": "", "global_name": ""}
    if token in self_info_cache:
        return self_info_cache[token]
    try:
        headers = {"Authorization": token, "User-Agent": "Mozilla/5.0"}
        r = __import__("requests").get("https://discord.com/api/v9/users/@me", headers=headers, timeout=5)
        if r.status_code == 200:
            data = r.json()
            info = {
                "id": str(data.get("id", "")),
                "username": str(data.get("username", "")),
                "global_name": str(data.get("global_name", "") or data.get("username", "")),
            }
            self_info_cache[token] = info
            return info
    except Exception:
        pass
    return {"id": "", "username": "", "global_name": ""}


def get_self_id(token):
    return get_self_info(token).get("id", "")


def is_authorized(user_id, token=None, bot_user_id=None):
    """Checks authorization against `listener_id` (`self` or comma-separated UIDs)."""
    config = read_config()
    listener_id = config.get("listener_id", "self").strip()
    self_id = str(bot_user_id or "") or (get_self_id(token) if token else "")
    uid = str(user_id)

    if listener_id.lower() == "self":
        return bool(self_id) and uid == self_id
    if listener_id == "":
        return False
    allowed = [
        i.strip().replace("<@", "").replace("!", "").replace(">", "").strip()
        for i in listener_id.split(",")
        if i.strip()
    ]
    if any(i.lower() == "self" for i in allowed) and self_id:
        allowed.append(self_id)
    return uid in allowed
