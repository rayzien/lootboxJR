"""
main.py — LOOTBOX JR Auto-Bootstrap, Termux Adaptor, Always-On Supervisor & Hot Multi-Account Host
Dedicated lightweight OwO stack. Reuses Supabase via isolated `lbjr_*` tables.
"""
import os
import shutil
import socket
import subprocess
import sys
import threading
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_NAME = os.getenv("PROJECT_NAME", "LOOTBOX JR")

DEFAULT_CONFIG_TEMPLATE = """# --- LOOTBOX JR CONFIGURATION ---

# 1. Credentials
token=
token_status=enabled
listener_id=self
prefix=.

# 2. OwO Automation Settings
owo_channel=
owo_prefix=owo
owo_enabled=true
hunt_enabled=true
battle_enabled=true
pray_enabled=true
pray_mode=pray
daily_enabled=true
lootbox_enabled=false
cash_sync_enabled=true
hunt_delay=17.5
battle_delay=21.0
pray_delay=305.0
cash_delay=1800.0

# 3. Alerts & AFK
afk_enabled=false
notifications_enabled=true
"""


def is_termux():
    return bool(os.environ.get("TERMUX_VERSION")) or "com.termux" in os.environ.get("PREFIX", "")


def is_container_env():
    return os.environ.get("DOCKER") == "1" or os.environ.get("RENDER", "").lower() == "true"


def get_venv_python(venv_dir=None):
    target_dir = venv_dir or os.path.join(BASE_DIR, ".venv")
    if os.name == "nt":
        return os.path.join(target_dir, "Scripts", "python.exe")
    return os.path.join(target_dir, "bin", "python")


def should_bootstrap_venv():
    if is_container_env():
        return False
    if os.environ.get("LBJR_BOOTSTRAPPED") == "1" or os.environ.get("LBJR_WORKER") == "1":
        return False
    if sys.prefix != getattr(sys, "base_prefix", sys.prefix):
        return False
    return True


def bootstrap_and_reexec():
    venv_dir = os.path.join(BASE_DIR, ".venv")
    venv_py = get_venv_python(venv_dir)
    if not os.path.exists(venv_py):
        print(f"[{PROJECT_NAME}] Creating isolated .venv environment...")
        cmd = [sys.executable, "-m", "venv"]
        if is_termux():
            cmd.append("--system-site-packages")
        cmd.append(venv_dir)
        subprocess.check_call(cmd)

    try:
        subprocess.check_call(
            [venv_py, "-c", "import fastapi, uvicorn, websockets, discum, requests, dotenv, watchdog"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError:
        print(f"[{PROJECT_NAME}] Installing LOOTBOX JR dependencies (fast zero-ML stack)...")
        req_file = os.path.join(BASE_DIR, "requirements.txt")
        subprocess.check_call([venv_py, "-m", "pip", "install", "--upgrade", "pip"])
        subprocess.check_call([venv_py, "-m", "pip", "install", "--prefer-binary", "-r", req_file])

    env = os.environ.copy()
    env["LBJR_BOOTSTRAPPED"] = "1"
    if os.name == "nt":
        raise SystemExit(subprocess.call([venv_py] + sys.argv, env=env))
    os.execve(venv_py, [venv_py] + sys.argv, env)


def find_available_port(start_port=8080):
    port = int(start_port or 8080)
    for p in range(port, port + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("0.0.0.0", p))
                return p
            except OSError:
                continue
    return port


def should_open_browser():
    if is_container_env() or is_termux():
        return False
    return os.environ.get("NO_BROWSER", "").lower() not in ("1", "true", "yes")


def ensure_default_config():
    from utils import _is_supabase_env_active
    if _is_supabase_env_active():
        return False
    cfg_path = os.path.join(BASE_DIR, "config.txt")
    if not os.path.exists(cfg_path):
        with open(cfg_path, "w", encoding="utf-8") as f:
            f.write(DEFAULT_CONFIG_TEMPLATE)
        return True
    return False


def hydrate_config_from_env():
    from utils import read_config, write_config
    cfg = read_config()
    updates = {}
    placeholders = {"", "YOUR_TOKEN_HERE", "YOUR_DISCORD_USER_TOKEN"}
    mappings = [
        ("token", ["DISCORD_TOKEN", "TOKEN"], True),
        ("owo_channel", ["OWO_CHANNEL", "POKEMON_CHANNEL"], True),
        ("listener_id", ["LISTENER_ID"], False),
        ("prefix", ["PREFIX"], False),
    ]
    for cfg_key, env_names, empty_only in mappings:
        val = next((os.environ.get(n, "").strip() for n in env_names if os.environ.get(n, "").strip()), "")
        if not val:
            continue
        cur = str(cfg.get(cfg_key, "") or "").strip()
        if empty_only and cur in placeholders:
            updates[cfg_key] = val
        elif not empty_only and (not cur or (cfg_key == "listener_id" and cur == "self" and val != "self")):
            updates[cfg_key] = val
    if updates:
        write_config(updates, sync=True)


ACTIVE_INSTANCES = {}
INSTANCES_LOCK = threading.Lock()
RECONCILE_EVENT = threading.Event()
_WAITING_LOGGED = {"done": False}


def collect_account_slots(cfg):
    def _sort_key(item):
        suf = item[0][len("token"):]
        return int(suf) if suf.isdigit() else 1

    slots = {}
    seen = set()
    for k, v in sorted((cfg or {}).items(), key=_sort_key):
        if k.startswith("token") and not k.startswith("token_status") and isinstance(v, str):
            val = v.strip()
            if val and val not in ("YOUR_TOKEN_HERE", "YOUR_DISCORD_USER_TOKEN") and val not in seen:
                s_key = "token_status" + k[len("token"):]
                if str(cfg.get(s_key, "enabled") or "enabled").strip().lower() == "enabled":
                    slots[k] = val
                    seen.add(val)
    return slots


def _stop_slot_instance(slot_key, rec):
    import logger
    import owo_engine
    try:
        rec["stop_event"].set()
        owo_engine.unregister_dispatcher(slot_key)
        bot_obj = rec.get("bot")
        if bot_obj is not None and hasattr(bot_obj, "gateway"):
            try:
                bot_obj.gateway.close()
            except Exception:
                pass
        logger.add_log(f"[REAL-TIME ACCOUNTS] Stopped account slot '{slot_key}' without restart.")
    except Exception:
        pass


def _start_slot_instance(slot_key, token, stop_event, instance_rec):
    import discum
    import interaction_handler
    import logger
    import owo_engine
    import utility_controller

    backoff = 5
    while not stop_event.is_set():
        try:
            logger.add_log(f"Booting OwO node [{slot_key}]: {token[:10]}...")
            bot = discum.Client(token=token, log=False)
            instance_rec["bot"] = bot
            if slot_key == "token":
                interaction_handler.set_bot(bot)
            utility_controller.setup(bot, token, slot_key=slot_key, stop_event=stop_event)
            owo_engine.setup(bot, token, slot_key=slot_key, stop_event=stop_event)
            logger.add_log(f"Node [{slot_key}] ONLINE & OwO Engine armed.")
            bot.gateway.run()
            if stop_event.is_set():
                break
            logger.add_log(f"Node [{slot_key}] disconnected; reconnecting in {backoff}s...")
        except Exception as e:
            if stop_event.is_set():
                break
            logger.add_log(f"Node [{slot_key}] crashed: {e} — retrying in {backoff}s...", level="ERROR")
        if stop_event.wait(timeout=backoff):
            break
        backoff = min(backoff * 2, 30)


def reconcile_account_instances():
    import logger
    from utils import read_config

    cfg = read_config()
    desired = collect_account_slots(cfg)
    with INSTANCES_LOCK:
        for existing in list(ACTIVE_INSTANCES.keys()):
            rec = ACTIVE_INSTANCES[existing]
            if existing not in desired or desired[existing] != rec["token"]:
                _stop_slot_instance(existing, rec)
                ACTIVE_INSTANCES.pop(existing, None)

        for slot_key, tok in desired.items():
            if slot_key not in ACTIVE_INSTANCES:
                ev = threading.Event()
                rec = {"token": tok, "stop_event": ev, "bot": None, "thread": None}
                thr = threading.Thread(target=_start_slot_instance, args=(slot_key, tok, ev, rec), daemon=True)
                rec["thread"] = thr
                ACTIVE_INSTANCES[slot_key] = rec
                logger.add_log(f"[REAL-TIME ACCOUNTS] Hot-launching '{slot_key}'...")
                thr.start()

        if not ACTIVE_INSTANCES and not _WAITING_LOGGED["done"]:
            logger.add_log("No active Discord tokens configured yet. Add one in Profiles or Supabase lbjr_config.")
            _WAITING_LOGGED["done"] = True
        elif ACTIVE_INSTANCES:
            _WAITING_LOGGED["done"] = False


def main_worker():
    os.chdir(BASE_DIR)
    from utils import patch_discum_nonce, register_token_reconcile_callback, read_config
    patch_discum_nonce()

    import logger
    import supabase
    import web_server

    logger.install_terminal_sync()
    web_server.set_slot_counter_fn(lambda: len(ACTIVE_INSTANCES))

    try:
        if supabase.sync_startup_state():
            logger.add_log("[SUPABASE] Synced remote crash-recovery state from isolated lbjr_* tables.")
    except Exception as sb_err:
        print(f"[{PROJECT_NAME}] [SUPABASE] Startup sync skipped: {sb_err}")

    try:
        hydrate_config_from_env()
    except Exception:
        pass

    preferred_port = int(os.environ.get("PORT", 8080))
    http_port = preferred_port if is_container_env() else find_available_port(preferred_port)
    web_server.start_server(port=http_port, open_browser=should_open_browser())

    register_token_reconcile_callback(RECONCILE_EVENT.set)
    reconcile_account_instances()

    try:
        while True:
            RECONCILE_EVENT.wait(timeout=4.0)
            RECONCILE_EVENT.clear()
            reconcile_account_instances()
    except KeyboardInterrupt:
        sys.exit(0)


def run_supervisor():
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer

    class Reloader(FileSystemEventHandler):
        def __init__(self):
            self.process = None
            self.last_reload = 0.0
            self.start_worker()

        def _kill(self, proc):
            if proc and proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=4)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass

        def start_worker(self):
            env = os.environ.copy()
            env["LBJR_WORKER"] = "1"
            env["LBJR_BOOTSTRAPPED"] = "1"
            self.process = subprocess.Popen([sys.executable, __file__], env=env)

        def on_modified(self, event):
            norm = os.path.normpath(event.src_path)
            if any(p in norm for p in (f"{os.sep}.venv{os.sep}", f"{os.sep}.git{os.sep}", f"{os.sep}__pycache__{os.sep}")):
                return
            if norm.endswith(".py") and time.time() - self.last_reload > 2.0:
                print(f"[{PROJECT_NAME}] WATCHDOG: Reloading worker after edit to {os.path.basename(norm)}...")
                self.last_reload = time.time()
                self._kill(self.process)
                self.start_worker()

    handler = Reloader()
    observer = Observer()
    observer.schedule(handler, path=BASE_DIR, recursive=True)
    observer.start()
    try:
        while True:
            if handler.process and handler.process.poll() is not None:
                print(f"[{PROJECT_NAME}] Worker exited ({handler.process.returncode}); restarting...")
                handler.start_worker()
            time.sleep(2)
    except KeyboardInterrupt:
        observer.stop()
        handler._kill(handler.process)
    observer.join()


_INSTANCE_LOCK_FH = None


def _acquire_supervisor_lock():
    global _INSTANCE_LOCK_FH
    lock_path = os.path.join(BASE_DIR, ".lootboxjr.lock")
    try:
        fh = open(lock_path, "a+", encoding="utf-8")
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fh.seek(0)
        fh.truncate()
        fh.write(str(os.getpid()))
        fh.flush()
        _INSTANCE_LOCK_FH = fh
        return True
    except OSError:
        return False
    except Exception:
        return True


# Expose FastAPI app for `uvicorn main:app` deployments too
try:
    from web_server import app  # noqa: F401
except Exception:
    app = None


if __name__ == "__main__":
    os.chdir(BASE_DIR)
    if "--setup" in sys.argv:
        import setup_wizard
        setup_wizard.run_interactive_setup()
        sys.argv = [a for a in sys.argv if a != "--setup"]
    if ensure_default_config():
        print(f"[{PROJECT_NAME}] Created starter config.txt.")
    if os.environ.get("LBJR_WORKER") == "1":
        main_worker()
    else:
        if should_bootstrap_venv():
            bootstrap_and_reexec()
        if not _acquire_supervisor_lock():
            print(f"[{PROJECT_NAME}] Another LOOTBOX JR instance is already running.")
            sys.exit(0)
        run_supervisor()
