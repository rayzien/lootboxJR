"""
logger.py — Real-Time Stdout/Stderr Terminal Sync, OwO History Store & WebSocket Broadcaster
"""
import asyncio
from collections import deque
import copy
from datetime import datetime, timedelta, timezone
import json
import logging
import os
import re
import sys
import threading
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_FILE = os.path.join(BASE_DIR, "history.json")

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_log_tls = threading.local()
_RECENT_MANUAL_LOGS = []
_TERMINAL_SYNC_INSTALLED = False

WS_CLIENTS = set()
LEGACY_LOG_CLIENTS = set()
_EVENT_LOOP = None

LOGS = []
log_history = deque(maxlen=500)


def _get_time_str():
    now_utc = datetime.now(timezone.utc)
    sf_time = now_utc - timedelta(hours=8)
    return sf_time.strftime("%H:%M:%S")


def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                raw = f.read().strip()
                if not raw:
                    return []
                if raw.startswith("["):
                    data = json.loads(raw)
                    return [x for x in data if isinstance(x, dict)]
                out = []
                for line in raw.splitlines():
                    line = line.strip()
                    if line:
                        try:
                            obj = json.loads(line)
                            if isinstance(obj, dict):
                                out.append(obj)
                        except Exception:
                            pass
                return out
        except Exception:
            pass
    return []


def save_history():
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            for item in OWO_HISTORY:
                f.write(json.dumps(item) + "\n")
    except Exception as e:
        print(f"[LOOTBOX JR] Error saving history.json: {e}")


OWO_HISTORY = load_history()


def set_event_loop(loop):
    global _EVENT_LOOP
    _EVENT_LOOP = loop


def _sync_supabase(method_name, *args):
    try:
        import supabase
        store = supabase.get_supabase_store()
        if store.is_configured():
            fn = getattr(store, method_name, None)
            if fn:
                supabase.run_async_sync(fn, *args)
    except Exception:
        pass


def broadcast_frame(payload_dict):
    """Thread-safe broadcast of JSON payloads to all connected /ws clients."""
    if not _EVENT_LOOP or not WS_CLIENTS:
        return
    msg = json.dumps(payload_dict)

    async def _send():
        stale = []
        for ws in list(WS_CLIENTS):
            try:
                await ws.send_text(msg)
            except Exception:
                stale.append(ws)
        for ws in stale:
            WS_CLIENTS.discard(ws)

    try:
        asyncio.run_coroutine_threadsafe(_send(), _EVENT_LOOP)
    except Exception:
        pass


def _broadcast_legacy_line(line_text):
    if not _EVENT_LOOP or not LEGACY_LOG_CLIENTS:
        return

    async def _send():
        stale = []
        for ws in list(LEGACY_LOG_CLIENTS):
            try:
                await ws.send_text(line_text)
            except Exception:
                stale.append(ws)
        for ws in stale:
            LEGACY_LOG_CLIENTS.discard(ws)

    try:
        asyncio.run_coroutine_threadsafe(_send(), _EVENT_LOOP)
    except Exception:
        pass


def add_log(msg, level="INFO", sync_remote=True):
    clean_msg = _ANSI_RE.sub("", str(msg or "")).rstrip("\r\n")
    if not clean_msg:
        return
    t_str = _get_time_str()
    upper = clean_msg.upper()
    resolved_level = level
    if resolved_level == "INFO" and any(k in upper for k in ("ERROR", "FAIL", "CRASH", "CAPTCHA", "ALERT")):
        resolved_level = "ERROR"

    entry = {"time": t_str, "msg": clean_msg, "level": resolved_level}
    LOGS.append(entry)
    if len(LOGS) > 1000:
        LOGS.pop(0)

    ansi_line = f"{t_str} - {resolved_level} - {clean_msg}"
    log_history.append(ansi_line)

    _RECENT_MANUAL_LOGS.append((time.time(), clean_msg))
    if len(_RECENT_MANUAL_LOGS) > 40:
        _RECENT_MANUAL_LOGS.pop(0)

    broadcast_frame({"type": "log", "data": entry})
    _broadcast_legacy_line(ansi_line)

    if sync_remote:
        _sync_supabase("push_log", t_str, clean_msg, resolved_level)


def clear_logs():
    global LOGS
    LOGS = []
    log_history.clear()
    broadcast_frame({"type": "logs_cleared"})
    _sync_supabase("clear_logs")


def add_owo_history(event_type, item_name, amount="", details="", account_name="Account 1", status="success"):
    """Records an OwO activity event (HUNT, BATTLE, DAILY, PRAY, LOOTBOX, CRATE, CASH) & broadcasts live."""
    t_str = _get_time_str()
    entry = {
        "time": t_str,
        "event_type": str(event_type or "OWO").upper(),
        "item_name": str(item_name or "OwO Activity"),
        "amount": str(amount or ""),
        "details": str(details or ""),
        "account_name": str(account_name or "Account 1"),
        "status": str(status or "success"),
    }
    OWO_HISTORY.insert(0, entry)
    if len(OWO_HISTORY) > 1000:
        OWO_HISTORY.pop()
    save_history()

    try:
        import supabase
        if supabase.is_history_supabase_enabled():
            _sync_supabase("push_history_entry", entry)
    except Exception:
        pass

    broadcast_frame({"type": "owo_event", "data": entry})
    return entry


def clear_history():
    global OWO_HISTORY
    OWO_HISTORY = []
    save_history()
    try:
        import supabase
        if supabase.is_history_supabase_enabled():
            _sync_supabase("clear_history")
    except Exception:
        pass
    broadcast_frame({"type": "history_cleared"})


def broadcast_balance(cowoncy, persist=True):
    from utils import write_config
    clean_val = str(max(0, int(str(cowoncy).replace(",", "").strip() or 0)))
    if persist:
        try:
            write_config({"owo_balance": clean_val}, sync=True)
        except Exception:
            pass
    broadcast_frame({"type": "balance_update", "data": clean_val})


def broadcast_status(status_str):
    broadcast_frame({"type": "status_update", "data": str(status_str)})


def broadcast_stepper(stage, detail=""):
    broadcast_frame({"type": "engine_state", "data": str(stage), "detail": str(detail)})


def notify_captcha_alert(captcha_url="", channel_id="", detected_at=""):
    from utils import read_config
    _sync_supabase(
        "save_runtime_state",
        "default",
        "captcha_detected",
        str(captcha_url or ""),
        {"state": "captcha_detected", "url": str(captcha_url or ""), "channel_id": str(channel_id or ""), "ts": time.time()},
    )
    broadcast_frame({
        "type": "captcha_alert",
        "data": {
            "paused": True,
            "url": str(captcha_url or ""),
            "channel_id": str(channel_id or ""),
            "detected_at": str(detected_at or ""),
        },
    })
    broadcast_frame({"type": "status_update", "data": "captcha_detected"})
    broadcast_frame({"type": "config", "data": read_config()})


def notify_captcha_resumed(updated_cfg=None):
    from utils import read_config
    cfg = updated_cfg or read_config()
    st = cfg.get("bot_status", "running")
    _sync_supabase("save_runtime_state", "default", st, "", {"state": st, "ts": time.time()})
    broadcast_frame({"type": "captcha_alert", "data": {"paused": False, "url": ""}})
    broadcast_frame({"type": "status_update", "data": st})
    broadcast_frame({"type": "engine_state", "data": "reset", "detail": "Captcha cleared — OwO engines resumed."})
    broadcast_frame({"type": "config", "data": cfg})


class _TerminalTeeStream:
    """Mirrors Python stdout/stderr directly into the live dashboard terminal feed."""

    def __init__(self, wrapped):
        self._wrapped = wrapped
        self._buf = ""

    def write(self, data):
        if self._wrapped:
            self._wrapped.write(data)
        if not data or getattr(_log_tls, "in_emit", False):
            return len(data) if data else 0
        self._buf += str(data)
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            clean = _ANSI_RE.sub("", line).strip()
            if not clean:
                continue
            now = time.time()
            if any((now - ts) < 1.0 and m == clean for ts, m in _RECENT_MANUAL_LOGS[-15:]):
                continue
            _log_tls.in_emit = True
            try:
                add_log(clean, sync_remote=True)
            finally:
                _log_tls.in_emit = False
        return len(data)

    def flush(self):
        if self._wrapped:
            self._wrapped.flush()

    def isatty(self):
        return bool(self._wrapped and getattr(self._wrapped, "isatty", lambda: False)())

    def __getattr__(self, item):
        return getattr(self._wrapped, item)


def install_terminal_sync():
    global _TERMINAL_SYNC_INSTALLED
    if _TERMINAL_SYNC_INSTALLED:
        return
    if not isinstance(sys.stdout, _TerminalTeeStream):
        sys.stdout = _TerminalTeeStream(sys.stdout)
    if not isinstance(sys.stderr, _TerminalTeeStream):
        sys.stderr = _TerminalTeeStream(sys.stderr)
    _TERMINAL_SYNC_INSTALLED = True


class MemoryLogHandler(logging.Handler):
    def emit(self, record):
        try:
            msg = self.format(record)
            add_log(msg, level=record.levelname, sync_remote=True)
        except Exception:
            self.handleError(record)


class ColorfulFormatter(logging.Formatter):
    COLORS = {
        "DEBUG": "\033[94m",
        "INFO": "\033[92m",
        "WARNING": "\033[93m",
        "ERROR": "\033[91m",
        "CRITICAL": "\033[1;91m",
    }
    RESET = "\033[0m"

    def format(self, record):
        rc = copy.copy(record)
        c = self.COLORS.get(rc.levelname, self.RESET)
        rc.levelname = f"{c}{rc.levelname}{self.RESET}"
        rc.msg = f"{c}{rc.msg}{self.RESET}"
        return super().format(rc)


def get_logger(name="lootboxjr"):
    logger_inst = logging.getLogger(name)
    if not logger_inst.handlers:
        logger_inst.setLevel(logging.INFO)
        fmt = ColorfulFormatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(fmt)
        mh = MemoryLogHandler()
        mh.setFormatter(logging.Formatter("%(name)s - %(levelname)s - %(message)s"))
        logger_inst.addHandler(ch)
        logger_inst.addHandler(mh)
    return logger_inst


log = get_logger()
