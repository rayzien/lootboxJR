"""
supabase.py — Supabase Persistence & Crash-Recovery Layer for LOOTBOX JR
Uses isolated `jr_*` tables on the shared Supabase project so `zeus_*` tables remain untouched.
"""
from datetime import datetime, timezone
import json
import os
import queue
import threading
from urllib.parse import quote, urlparse

from dotenv import load_dotenv
import requests

from utils import read_local_config

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SUPABASE_TABLES = [
    "jr_config",
    "jr_history",
    "jr_logs",
    "jr_runtime_state",
]

SCHEMA_SQL = """
DO $$
BEGIN
    IF to_regclass('public.lbjr_config') IS NOT NULL AND to_regclass('public.jr_config') IS NULL THEN
        ALTER TABLE public.lbjr_config RENAME TO jr_config;
    END IF;
    IF to_regclass('public.lbjr_history') IS NOT NULL AND to_regclass('public.jr_history') IS NULL THEN
        ALTER TABLE public.lbjr_history RENAME TO jr_history;
    END IF;
    IF to_regclass('public.lbjr_logs') IS NOT NULL AND to_regclass('public.jr_logs') IS NULL THEN
        ALTER TABLE public.lbjr_logs RENAME TO jr_logs;
    END IF;
    IF to_regclass('public.lbjr_runtime_state') IS NOT NULL AND to_regclass('public.jr_runtime_state') IS NULL THEN
        ALTER TABLE public.lbjr_runtime_state RENAME TO jr_runtime_state;
    END IF;
END $$;
CREATE TABLE IF NOT EXISTS public.jr_config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS public.jr_history (
    id BIGSERIAL PRIMARY KEY,
    event_time TEXT NOT NULL DEFAULT '',
    event_type TEXT NOT NULL DEFAULT 'OWO',
    item_name TEXT NOT NULL DEFAULT '',
    amount TEXT NOT NULL DEFAULT '',
    details TEXT NOT NULL DEFAULT '',
    account_name TEXT NOT NULL DEFAULT 'Account 1',
    status TEXT NOT NULL DEFAULT 'success',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS public.jr_logs (
    id BIGSERIAL PRIMARY KEY,
    log_time TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL DEFAULT '',
    level TEXT NOT NULL DEFAULT 'INFO',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS public.jr_runtime_state (
    node_key TEXT PRIMARY KEY,
    engine_state TEXT NOT NULL DEFAULT 'running',
    last_event TEXT NOT NULL DEFAULT '',
    checkpoint_json TEXT NOT NULL DEFAULT '{}',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public.jr_config ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.jr_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.jr_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.jr_runtime_state ENABLE ROW LEVEL SECURITY;
""".strip()

_CONFIG_SKIP_KEYS = {"supabase_url", "supabase_key", "supabase_access_token", "supabase_enabled"}
_SYNC_LOCK = threading.Lock()
_SYNC_QUEUE = None
_SYNC_WORKER_STARTED = False
_REAL_THREAD = threading.Thread


def extract_project_ref(supabase_url):
    """Extracts the Supabase project ref slug from https://<ref>.supabase.co."""
    if not supabase_url:
        return ""
    host = urlparse(supabase_url.strip()).netloc
    return host.split(".")[0] if host else ""


def ensure_jr_schema(access_token, project_ref=None, supabase_url=""):
    """Creates all 4 isolated `jr_*` tables (renaming legacy `lbjr_*` if present) via Supabase Management API SQL."""
    ref = project_ref or extract_project_ref(supabase_url)
    if not access_token or not ref:
        return False, "Missing access token or project ref"

    resp = requests.post(
        f"https://api.supabase.com/v1/projects/{ref}/database/query",
        headers={
            "Authorization": f"Bearer {access_token.strip()}",
            "Content-Type": "application/json",
        },
        json={"query": SCHEMA_SQL},
        timeout=15,
    )
    if resp.status_code in (200, 201):
        return True, "jr_* schema ready"
    return False, f"HTTP {resp.status_code}: {resp.text[:200]}"


ensure_lbjr_schema = ensure_jr_schema


def is_history_supabase_enabled():
    """History sync defaults true for LootboxJR unless SUPABASE_SYNC_HISTORY=false."""
    return os.environ.get("SUPABASE_SYNC_HISTORY", "true").strip().lower() not in ("0", "false", "no", "off")


class SupabaseStore:
    """Lightweight REST client syncing LOOTBOX JR state to isolated Supabase `jr_*` tables."""

    def __init__(self, url=None, api_key=None, access_token=None, enabled=None):
        cfg = read_local_config()
        self.url = (url if url is not None else os.environ.get("SUPABASE_URL") or cfg.get("supabase_url", "")).strip().rstrip("/")
        self.api_key = (
            api_key
            if api_key is not None
            else os.environ.get("SUPABASE_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or cfg.get("supabase_key", "")
        ).strip()
        self.access_token = (
            access_token if access_token is not None else os.environ.get("SUPABASE_ACCESS_TOKEN") or cfg.get("supabase_access_token", "")
        ).strip()
        if enabled is not None:
            self.enabled = bool(enabled)
        else:
            raw_flag = (os.environ.get("SUPABASE_ENABLED") or cfg.get("supabase_enabled", "true")).strip().lower()
            self.enabled = raw_flag not in ("false", "0", "off", "no")

    def is_configured(self):
        return bool(self.enabled and self.url and self.api_key)

    def _headers(self, prefer=None):
        headers = {
            "apikey": self.api_key,
            "Content-Type": "application/json",
        }
        if not self.api_key.startswith("sb_publishable_"):
            headers["Authorization"] = f"Bearer {self.api_key}"
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def _rest(self, table):
        return f"{self.url}/rest/v1/{table}"

    def health_check(self):
        if not self.is_configured():
            return False
        try:
            r = requests.get(
                f"{self._rest('jr_runtime_state')}?select=node_key&limit=1",
                headers=self._headers(),
                timeout=6,
            )
            return r.status_code == 200
        except Exception:
            return False

    # ── Config (`jr_config`) ─────────────────────────────────────────────────

    def pull_config(self):
        if not self.is_configured():
            return {}
        try:
            r = requests.get(
                f"{self._rest('jr_config')}?select=key,value",
                headers=self._headers(),
                timeout=8,
            )
            if r.status_code == 200:
                return {
                    str(row["key"]): str(row.get("value", ""))
                    for row in r.json()
                    if isinstance(row, dict) and row.get("key")
                }
        except Exception:
            pass
        return {}

    def push_config(self, cfg_dict):
        if not self.is_configured() or not isinstance(cfg_dict, dict):
            return False
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = [
            {"key": str(k), "value": str(v), "updated_at": now_iso}
            for k, v in cfg_dict.items()
            if k and k not in _CONFIG_SKIP_KEYS
        ]
        if not payload:
            return True
        try:
            r = requests.post(
                self._rest("jr_config"),
                headers=self._headers(prefer="resolution=merge-duplicates,return=minimal"),
                json=payload,
                timeout=8,
            )
            return r.status_code in (200, 201, 204)
        except Exception:
            return False

    def delete_config_keys(self, keys):
        target_keys = [str(k).strip() for k in (keys or []) if str(k).strip() and str(k) not in _CONFIG_SKIP_KEYS]
        if not self.is_configured() or not target_keys:
            return False
        try:
            quoted = ",".join(quote(k, safe="") for k in target_keys)
            r = requests.delete(
                f"{self._rest('jr_config')}?key=in.({quoted})",
                headers=self._headers(prefer="return=minimal"),
                timeout=8,
            )
            return r.status_code in (200, 201, 204)
        except Exception:
            return False

    # ── History (`jr_history`) ───────────────────────────────────────────────

    def pull_history(self, limit=500):
        if not self.is_configured():
            return []
        try:
            r = requests.get(
                f"{self._rest('jr_history')}?select=event_time,event_type,item_name,amount,details,account_name,status&order=id.desc&limit={int(limit)}",
                headers=self._headers(),
                timeout=10,
            )
            if r.status_code == 200:
                return [
                    {
                        "time": row.get("event_time", ""),
                        "event_type": row.get("event_type", "OWO"),
                        "item_name": row.get("item_name", ""),
                        "amount": row.get("amount", ""),
                        "details": row.get("details", ""),
                        "account_name": row.get("account_name", "Account 1"),
                        "status": row.get("status", "success"),
                    }
                    for row in r.json()
                    if isinstance(row, dict)
                ]
        except Exception:
            pass
        return []

    def push_history_entry(self, entry):
        if not self.is_configured() or not isinstance(entry, dict):
            return False
        row = {
            "event_time": str(entry.get("time", "")),
            "event_type": str(entry.get("event_type", "OWO"))[:40],
            "item_name": str(entry.get("item_name", ""))[:200],
            "amount": str(entry.get("amount", ""))[:60],
            "details": str(entry.get("details", ""))[:500],
            "account_name": str(entry.get("account_name", "Account 1"))[:120],
            "status": str(entry.get("status", "success"))[:32],
        }
        try:
            r = requests.post(
                self._rest("jr_history"),
                headers=self._headers(prefer="return=minimal"),
                json=row,
                timeout=8,
            )
            return r.status_code in (200, 201, 204)
        except Exception:
            return False

    def clear_history(self):
        if not self.is_configured():
            return False
        try:
            r = requests.delete(
                f"{self._rest('jr_history')}?id=gt.0",
                headers=self._headers(),
                timeout=8,
            )
            return r.status_code in (200, 204)
        except Exception:
            return False

    # ── Logs (`jr_logs`) ─────────────────────────────────────────────────────

    def pull_logs(self, limit=250):
        if not self.is_configured():
            return []
        try:
            r = requests.get(
                f"{self._rest('jr_logs')}?select=log_time,message,level&order=id.desc&limit={int(limit)}",
                headers=self._headers(),
                timeout=8,
            )
            if r.status_code == 200:
                rows = r.json()
                rows.reverse()
                return [{"time": row.get("log_time", ""), "msg": row.get("message", ""), "level": row.get("level", "INFO")} for row in rows]
        except Exception:
            pass
        return []

    def push_log(self, log_time, message, level="INFO"):
        if not self.is_configured() or not message:
            return False
        try:
            r = requests.post(
                self._rest("jr_logs"),
                headers=self._headers(prefer="return=minimal"),
                json={"log_time": str(log_time), "message": str(message)[:2000], "level": str(level)[:24]},
                timeout=5,
            )
            return r.status_code in (200, 201, 204)
        except Exception:
            return False

    def clear_logs(self):
        if not self.is_configured():
            return False
        try:
            r = requests.delete(
                f"{self._rest('jr_logs')}?id=gt.0",
                headers=self._headers(),
                timeout=8,
            )
            return r.status_code in (200, 204)
        except Exception:
            return False

    # ── Runtime State (`jr_runtime_state`) ───────────────────────────────────

    def save_runtime_state(self, node_key, engine_state, last_event="", checkpoint=None):
        if not self.is_configured():
            return False
        try:
            payload = {
                "node_key": str(node_key or "default"),
                "engine_state": str(engine_state or "running"),
                "last_event": str(last_event or ""),
                "checkpoint_json": json.dumps(checkpoint or {}),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            r = requests.post(
                self._rest("jr_runtime_state"),
                headers=self._headers(prefer="resolution=merge-duplicates,return=minimal"),
                json=payload,
                timeout=6,
            )
            return r.status_code in (200, 201, 204)
        except Exception:
            return False

    def load_runtime_state(self, node_key="default"):
        if not self.is_configured():
            return {}
        try:
            r = requests.get(
                f"{self._rest('jr_runtime_state')}?node_key=eq.{quote(str(node_key), safe='')}&select=node_key,engine_state,last_event,checkpoint_json&limit=1",
                headers=self._headers(),
                timeout=6,
            )
            if r.status_code == 200 and r.json():
                return r.json()[0]
        except Exception:
            pass
        return {}


def get_supabase_store():
    """Returns a configured SupabaseStore instance from current env/local config."""
    return SupabaseStore()


def _ensure_sync_worker():
    global _SYNC_QUEUE, _SYNC_WORKER_STARTED
    if _SYNC_WORKER_STARTED:
        return
    with _SYNC_LOCK:
        if _SYNC_WORKER_STARTED:
            return
        _SYNC_QUEUE = queue.SimpleQueue()

        def _worker():
            while True:
                task = _SYNC_QUEUE.get()
                if task is None:
                    continue
                fn, args, kwargs = task
                try:
                    fn(*args, **kwargs)
                except Exception:
                    pass

        _REAL_THREAD(target=_worker, daemon=True).start()
        _SYNC_WORKER_STARTED = True


def run_async_sync(fn, *args, **kwargs):
    """Queues Supabase sync operations sequentially in FIFO order."""
    _ensure_sync_worker()
    _SYNC_QUEUE.put((fn, args, kwargs))


def sync_startup_state():
    """
    Bootstraps isolated `jr_*` tables and hydrates config/logs/history/state on startup
    so restarts/crashes resume cleanly without altering any `zeus_*` table.
    """
    store = get_supabase_store()
    if not store.is_configured():
        return False

    if store.access_token:
        ensure_jr_schema(store.access_token, supabase_url=store.url)

    from utils import DEFAULT_CONFIG, invalidate_remote_config_cache, set_cached_remote_config

    invalidate_remote_config_cache()
    remote_cfg = {k: v for k, v in store.pull_config().items() if k not in _CONFIG_SKIP_KEYS}
    local_cfg = {k: v for k, v in read_local_config().items() if k not in _CONFIG_SKIP_KEYS}
    placeholders = {"", "YOUR_TOKEN_HERE", "YOUR_DISCORD_USER_TOKEN"}

    merged = dict(DEFAULT_CONFIG)
    if local_cfg:
        for k, v in local_cfg.items():
            if k:
                merged[k] = v
    if remote_cfg:
        for k, v in remote_cfg.items():
            if k:
                merged[k] = v
        # Keep non-placeholder local token only if remote lacks one
        for k, v in local_cfg.items():
            if k.startswith("token") and not k.startswith("token_status"):
                if merged.get(k, "") in placeholders and v not in placeholders:
                    merged[k] = v

    set_cached_remote_config(merged)
    missing_in_remote = {
        k: str(v) for k, v in merged.items()
        if k not in _CONFIG_SKIP_KEYS and remote_cfg.get(k) != str(v)
    }
    if missing_in_remote:
        store.push_config(missing_in_remote)

    try:
        import logger
        if is_history_supabase_enabled():
            remote_hist = store.pull_history(limit=500)
            if remote_hist and not logger.OWO_HISTORY:
                logger.OWO_HISTORY[:] = remote_hist
                logger.save_history()

        remote_logs = store.pull_logs(limit=250)
        if remote_logs:
            existing_set = {(l.get("time"), l.get("msg")) for l in logger.LOGS}
            for item in remote_logs:
                if (item.get("time"), item.get("msg")) not in existing_set:
                    logger.LOGS.append(item)
            if len(logger.LOGS) > 1000:
                logger.LOGS[:] = logger.LOGS[-1000:]
    except Exception:
        pass

    try:
        store.load_runtime_state("default")
    except Exception:
        pass

    return True
