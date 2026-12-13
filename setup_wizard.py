"""
setup_wizard.py — Zero-dependency interactive setup wizard for LOOTBOX JR.
Supports shared Supabase `.env` (`lbjr_*` tables) or local config.txt mode.
"""
import json
import os
import sys
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
CONFIG_PATH = os.path.join(BASE_DIR, "config.txt")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS public.lbjr_config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS public.lbjr_history (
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
CREATE TABLE IF NOT EXISTS public.lbjr_logs (
    id BIGSERIAL PRIMARY KEY,
    log_time TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL DEFAULT '',
    level TEXT NOT NULL DEFAULT 'INFO',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS public.lbjr_runtime_state (
    node_key TEXT PRIMARY KEY,
    engine_state TEXT NOT NULL DEFAULT 'running',
    last_event TEXT NOT NULL DEFAULT '',
    checkpoint_json TEXT NOT NULL DEFAULT '{}',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
""".strip()


def _ask(prompt, default=""):
    suffix = f" [{default}]" if default else ""
    try:
        ans = input(f"{prompt}{suffix}: ").strip()
    except EOFError:
        ans = ""
    return ans if ans else default


def _provision_schema(url, access_token):
    host = url.replace("https://", "").replace("http://", "").split("/")[0]
    ref = host.split(".")[0] if "." in host else ""
    if not ref or not access_token:
        return False, "Missing ref or access token"
    req = urllib.request.Request(
        f"https://api.supabase.com/v1/projects/{ref}/database/query",
        data=json.dumps({"query": SCHEMA_SQL}).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token.strip()}",
            "Content-Type": "application/json",
            "User-Agent": "lootboxjr-setup",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status in (200, 201), "lbjr_* tables verified"
    except Exception as e:
        return False, str(e)


def run_interactive_setup():
    print("\n============================================================")
    print("  LOOTBOX JR (rayzien/lootboxJR) — Setup Wizard")
    print("============================================================\n")

    existing_env = {}
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s and not s.startswith("#") and "=" in s:
                    k, v = s.split("=", 1)
                    existing_env[k.strip()] = v.strip()

    use_sb = _ask("Use Supabase cloud persistence (.env -> lbjr_* tables)? [Y/n]", "Y").lower() in ("y", "yes", "")
    if use_sb:
        sb_url = _ask("SUPABASE_URL", existing_env.get("SUPABASE_URL", ""))
        sb_key = _ask("SUPABASE_KEY", existing_env.get("SUPABASE_KEY", ""))
        sb_tok = _ask("SUPABASE_ACCESS_TOKEN (optional schema bootstrap)", existing_env.get("SUPABASE_ACCESS_TOKEN", ""))
        with open(ENV_PATH, "w", encoding="utf-8") as f:
            f.write(f"SUPABASE_URL={sb_url}\nSUPABASE_KEY={sb_key}\nSUPABASE_ACCESS_TOKEN={sb_tok}\nSUPABASE_ENABLED=true\n")
        if sb_url and sb_tok:
            ok, msg = _provision_schema(sb_url, sb_tok)
            print(f"[SETUP] Supabase schema: {msg} (ok={ok})")
    else:
        with open(ENV_PATH, "w", encoding="utf-8") as f:
            f.write("SUPABASE_ENABLED=false\n")

    token = _ask("Primary Discord User Token (leave blank to add in Web UI later)", "")
    channel = _ask("Primary OwO Target Channel ID (leave blank to select in Profiles)", "")
    listener = _ask("Command Listener UID ('self' or numeric UID)", "self")
    prefix = _ask("Command Prefix", ".")

    cfg = {
        "listener_id": listener,
        "prefix": prefix or ".",
        "owo_prefix": "owo",
        "owo_enabled": "true",
        "hunt_enabled": "true",
        "battle_enabled": "true",
        "pray_enabled": "true",
        "daily_enabled": "true",
        "cash_sync_enabled": "true",
    }
    if token:
        cfg["token"] = token
        cfg["token_status"] = "enabled"
    if channel:
        cfg["owo_channel"] = channel

    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        for k, v in cfg.items():
            f.write(f"{k}={v}\n")
    print("[SETUP] Configuration saved! Launching LOOTBOX JR...\n")


if __name__ == "__main__":
    run_interactive_setup()
