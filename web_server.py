"""
web_server.py — Unified FastAPI HTTP + WebSocket Control Server for LOOTBOX JR
Single-port server with live stdout/stderr sync, OwO actions, Discord proxies, and Supabase alerts.
"""
import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import threading
import time
import webbrowser

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import requests as req_lib
import uvicorn

import logger
from utils import (
    _CONFIG_RW_LOCK,
    is_captcha_paused,
    read_config,
    resume_from_captcha,
    write_config,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ACTIVE_PORT = int(os.environ.get("PORT", 8080))
PUBLIC_DASHBOARD_URL = ""
_RENDER_URL_CACHE = {"url": "", "ts": 0.0}
_WATCHDOG_STARTED = False

ACTIVE_SLOT_COUNT_FN = lambda: 0

SVG_MARK = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <rect width="128" height="128" rx="24" fill="#07070b"/>
  <rect x="6" y="6" width="116" height="116" rx="20" fill="none" stroke="#e50914" stroke-width="4"/>
  <polygon points="64,18 106,44 106,84 64,110 22,84 22,44" fill="rgba(229,9,20,0.14)" stroke="#ff3b4e" stroke-width="4"/>
  <text x="64" y="74" text-anchor="middle" fill="#ffffff" font-family="Arial Black, sans-serif" font-size="34" font-weight="900" letter-spacing="2">LB</text>
</svg>"""


def set_slot_counter_fn(fn):
    global ACTIVE_SLOT_COUNT_FN
    if callable(fn):
        ACTIVE_SLOT_COUNT_FN = fn


def _fetch_render_service_url_live():
    now = time.time()
    if _RENDER_URL_CACHE["url"] and now - _RENDER_URL_CACHE["ts"] < 120:
        return _RENDER_URL_CACHE["url"]

    api_key = os.environ.get("RENDER_API_KEY", "").strip()
    if not api_key:
        return ""
    service_id = os.environ.get("RENDER_SERVICE_ID", "").strip()
    service_name = os.environ.get("RENDER_SERVICE_NAME", "").strip()
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    try:
        if service_id:
            r = req_lib.get(f"https://api.render.com/v1/services/{service_id}", headers=headers, timeout=5)
            if r.status_code == 200:
                url = (r.json().get("serviceDetails") or {}).get("url", "").strip().rstrip("/")
                if url:
                    _RENDER_URL_CACHE.update({"url": url, "ts": now})
                    return url
        if service_name:
            r = req_lib.get("https://api.render.com/v1/services?limit=20", headers=headers, timeout=5)
            if r.status_code == 200:
                for item in r.json():
                    svc = item.get("service") if isinstance(item, dict) else item
                    if isinstance(svc, dict) and svc.get("name") == service_name:
                        url = (svc.get("serviceDetails") or {}).get("url", "").strip().rstrip("/")
                        if url:
                            _RENDER_URL_CACHE.update({"url": url, "ts": now})
                            return url
    except Exception:
        pass
    return ""


def get_dashboard_url(config=None):
    """Resolves active Render / public / tunnel / local dashboard URL."""
    cfg = config if isinstance(config, dict) else read_config()
    for env_key in ("RENDER_EXTERNAL_URL", "DASHBOARD_URL", "PUBLIC_URL"):
        val = os.environ.get(env_key, "").strip().rstrip("/")
        if val:
            return val
    render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if render_host:
        return f"https://{render_host.rstrip('/')}"
    live_render = _fetch_render_service_url_live()
    if live_render:
        return live_render
    if PUBLIC_DASHBOARD_URL:
        return PUBLIC_DASHBOARD_URL
    cfg_url = str(cfg.get("dashboard_url", "") or "").strip().rstrip("/")
    if cfg_url:
        return cfg_url
    try:
        ng = req_lib.get("http://127.0.0.1:4040/api/tunnels", timeout=0.4)
        if ng.status_code == 200:
            for tun in ng.json().get("tunnels", []):
                pub = (tun.get("public_url") or "").strip().rstrip("/")
                if pub.startswith("https://"):
                    return pub
    except Exception:
        pass
    port = ACTIVE_PORT or int(os.environ.get("PORT", 8080))
    return f"http://localhost:{port}"


def _start_watchdog():
    global _WATCHDOG_STARTED
    if _WATCHDOG_STARTED:
        return
    _WATCHDOG_STARTED = True
    try:
        from watchdog.events import FileSystemEventHandler
        from watchdog.observers import Observer

        class ConfigWatcher(FileSystemEventHandler):
            def __init__(self):
                self._last = 0.0

            def on_modified(self, event):
                if event.src_path.replace("\\", "/").endswith("config.txt"):
                    now = time.time()
                    if now - self._last < 0.5:
                        return
                    self._last = now
                    time.sleep(0.1)
                    logger.broadcast_frame({"type": "config", "data": read_config()})

        obs = Observer()
        obs.schedule(ConfigWatcher(), BASE_DIR, recursive=False)
        obs.start()
    except Exception:
        pass


@asynccontextmanager
async def _lifespan(_app):
    logger.set_event_loop(asyncio.get_running_loop())
    _start_watchdog()
    yield


app = FastAPI(title="LOOTBOX JR", version="2.1.0", lifespan=_lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _host_capture_and_headers(request: Request, call_next):
    global PUBLIC_DASHBOARD_URL
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    if host and not host.startswith(("127.0.0.1", "localhost", "0.0.0.0")):
        proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "https").split(",")[0].strip()
        PUBLIC_DASHBOARD_URL = f"{proto}://{host.split(',')[0].strip()}".rstrip("/")
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.endswith((".html", ".js", ".css")):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


def _read_page(filename):
    path = Path(BASE_DIR) / "pages" / filename
    if not path.exists():
        return HTMLResponse(f"<h1>Page '{filename}' not found</h1>", status_code=404)
    return HTMLResponse(path.read_text(encoding="utf-8"))


# ── Page Routes & Clean Aliases ──────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
@app.get("/index.html", response_class=HTMLResponse)
async def page_home():
    return _read_page("index.html")


@app.get("/profiles", response_class=HTMLResponse)
@app.get("/accounts", response_class=HTMLResponse)
@app.get("/pages/profiles.html", response_class=HTMLResponse)
async def page_profiles():
    return _read_page("profiles.html")


@app.get("/settings", response_class=HTMLResponse)
@app.get("/config", response_class=HTMLResponse)
@app.get("/pages/settings.html", response_class=HTMLResponse)
async def page_settings():
    return _read_page("settings.html")


@app.get("/logs", response_class=HTMLResponse)
@app.get("/pages/logs.html", response_class=HTMLResponse)
async def page_logs():
    return _read_page("logs.html")


@app.get("/loops", response_class=HTMLResponse)
@app.get("/pages/loops.html", response_class=HTMLResponse)
@app.get("/history", response_class=HTMLResponse)
@app.get("/pages/history.html", response_class=HTMLResponse)
async def page_loops():
    return _read_page("loops.html")


@app.get("/interact", response_class=HTMLResponse)
@app.get("/pages/interact.html", response_class=HTMLResponse)
async def page_interact():
    return _read_page("interact.html")


@app.get("/about", response_class=HTMLResponse)
@app.get("/pages/about.html", response_class=HTMLResponse)
async def page_about():
    return _read_page("about.html")


@app.get("/favicon.ico")
@app.get("/assets/favicon.svg")
@app.get("/logo.svg")
async def serve_brand_svg():
    return HTMLResponse(content=SVG_MARK, media_type="image/svg+xml")


# ── Health & Status API ──────────────────────────────────────────────────────

@app.get("/health")
@app.get("/api/health")
async def get_health():
    cfg = read_config()
    paused = is_captcha_paused(cfg)
    owo_on = str(cfg.get("owo_enabled", "true")).lower() == "true"
    st = "captcha_detected" if paused else (cfg.get("bot_status", "running") if owo_on else "hanged_up")
    try:
        bal = int(str(cfg.get("owo_balance", "0") or "0").replace(",", "") or 0)
    except ValueError:
        bal = 0
    return JSONResponse({
        "status": "ok",
        "app": "LOOTBOX JR",
        "bot_status": st,
        "captcha_paused": paused,
        "captcha_url": cfg.get("captcha_url", ""),
        "owo_balance": bal,
        "active_accounts": ACTIVE_SLOT_COUNT_FN(),
        "supabase_active": bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_KEY")),
    })


@app.get("/api/status")
async def api_get_status():
    cfg = read_config()
    paused = is_captcha_paused(cfg)
    owo_on = str(cfg.get("owo_enabled", "true")).lower() == "true"
    st = "captcha_detected" if paused else (cfg.get("bot_status", "running") if owo_on else "hanged_up")
    token = (cfg.get("token") or "").strip()
    masked = f"{token[:10]}...***" if len(token) > 10 else "Not Configured"
    try:
        bal = int(str(cfg.get("owo_balance", "0") or "0").replace(",", "") or 0)
    except ValueError:
        bal = 0
    return JSONResponse({
        "status": st,
        "account": masked,
        "owo_balance": bal,
        "coins_formatted": f"{bal:,}",
        "captcha_paused": paused,
        "captcha_url": cfg.get("captcha_url", ""),
    })


@app.post("/api/status")
async def api_post_status(payload: dict):
    new_st = str(payload.get("status", "")).strip().lower()
    updates = {}
    if new_st in ("running", "hanged_up", "captcha_detected"):
        updates["bot_status"] = new_st
        if new_st == "running":
            updates["owo_enabled"] = "true"
            updates["captcha_paused"] = "false"
        elif new_st == "hanged_up":
            updates["owo_enabled"] = "false"
        elif new_st == "captcha_detected":
            updates["owo_enabled"] = "false"
            updates["captcha_paused"] = "true"
    if "owo_balance" in payload:
        try:
            updates["owo_balance"] = str(max(0, int(str(payload["owo_balance"]).replace(",", ""))))
        except (ValueError, TypeError):
            pass
    if updates:
        with _CONFIG_RW_LOCK:
            cfg = write_config(updates, sync=True)
        logger.broadcast_status(cfg.get("bot_status", "running"))
        logger.broadcast_balance(cfg.get("owo_balance", "0"), persist=False)
        logger.broadcast_frame({"type": "config", "data": cfg})
    return await api_get_status()


# ── Config, Captcha & OwO Action APIs ────────────────────────────────────────

@app.get("/api/config")
async def api_get_config():
    return JSONResponse(read_config())


@app.post("/api/config")
async def api_post_config(payload: dict):
    with _CONFIG_RW_LOCK:
        updated = write_config(payload, sync=True)
    logger.add_log(f"Config synced: {[k for k in payload.keys() if k != '_delete_keys']}")
    logger.broadcast_frame({"type": "config", "data": updated})
    return JSONResponse({"success": True, "config": updated})


@app.post("/api/captcha/resume")
async def api_captcha_resume(request: Request):
    restore_auto = True
    try:
        body = await request.json()
        if isinstance(body, dict) and "restore_auto" in body:
            restore_auto = bool(body["restore_auto"])
    except Exception:
        pass
    res = resume_from_captcha(restore_auto=restore_auto)
    return JSONResponse({"status": "resumed", **res})


@app.post("/api/owo/action")
async def api_owo_action(payload: dict):
    from owo_engine import trigger_owo_action
    action = str((payload or {}).get("action", "")).strip()
    channel_id = str((payload or {}).get("channel_id", "")).strip()
    slot = str((payload or {}).get("slot", "token")).strip() or "token"
    res = await asyncio.to_thread(trigger_owo_action, action, channel_id, slot)
    return JSONResponse(res, status_code=200 if res.get("success") else 400)


@app.post("/api/owo/custom")
async def api_owo_custom_command(payload: dict):
    from owo_engine import trigger_custom_command
    cmd_text = str((payload or {}).get("command", "")).strip()
    channel_id = str((payload or {}).get("channel_id", "")).strip()
    slot = str((payload or {}).get("slot", "token")).strip() or "token"
    res = await asyncio.to_thread(trigger_custom_command, cmd_text, channel_id, slot)
    return JSONResponse(res, status_code=200 if res.get("success") else 400)


@app.get("/api/loops")
async def api_get_loops():
    from utils import get_custom_loops
    return JSONResponse({"loops": get_custom_loops()})


@app.post("/api/loops")
async def api_post_loops(request: Request):
    from utils import save_custom_loops
    body = await request.json()
    raw_loops = body.get("loops") if isinstance(body, dict) else body
    if raw_loops is None:
        return JSONResponse({"success": False, "error": "Missing loops payload"}, status_code=400)
    saved = save_custom_loops(raw_loops)
    logger.add_log(f"[LOOP MAKER] Saved {len(saved)} custom OwO command loop(s).")
    logger.broadcast_frame({"type": "loops_updated", "data": saved})
    logger.broadcast_frame({"type": "config", "data": read_config()})
    return JSONResponse({"success": True, "loops": saved})


@app.post("/api/loops/{loop_id}/run")
async def api_run_loop(loop_id: str, request: Request):
    from owo_engine import run_custom_loop_once
    slot = "token"
    try:
        body = await request.json()
        if isinstance(body, dict) and body.get("slot"):
            slot = str(body["slot"]).strip()
    except Exception:
        pass
    res = await asyncio.to_thread(run_custom_loop_once, loop_id, slot)
    return JSONResponse(res, status_code=200 if res.get("success") else 400)


# ── Logs, History & Command Tracker APIs ─────────────────────────────────────

@app.get("/api/logs")
async def api_get_logs():
    return JSONResponse(logger.LOGS)


@app.post("/api/logs/clear")
async def api_clear_logs():
    logger.clear_logs()
    return JSONResponse({"status": "cleared"})


@app.get("/api/history")
async def api_get_history():
    return JSONResponse(logger.OWO_HISTORY)


@app.post("/api/history/clear")
async def api_clear_history():
    logger.clear_history()
    return JSONResponse({"status": "cleared"})


@app.get("/api/commands")
async def api_get_commands():
    try:
        import commands
        return JSONResponse(commands.get_command_tracker(limit=50))
    except Exception:
        return JSONResponse([])


# ── Discord Manual Interactions & Live REST Proxies (No Fake Fallbacks) ──────

@app.post("/api/interact/click")
async def api_interact_click(payload: dict):
    from interaction_handler import click_button
    res = await asyncio.to_thread(
        click_button,
        payload.get("channel_id", ""),
        payload.get("message_id", ""),
        payload.get("button_label", ""),
        payload.get("custom_id", ""),
    )
    return JSONResponse(res)


@app.post("/api/interact/react")
async def api_interact_react(payload: dict):
    from interaction_handler import react_to_message
    res = await asyncio.to_thread(
        react_to_message,
        payload.get("channel_id", ""),
        payload.get("message_id", ""),
        payload.get("emoji", ""),
    )
    return JSONResponse(res)


@app.get("/api/discord/me")
async def api_discord_me(token: str = ""):
    tok = (token or read_config().get("token", "")).strip()
    if not tok:
        return JSONResponse({"error": "Missing token"}, status_code=400)
    try:
        r = await asyncio.to_thread(
            lambda: req_lib.get("https://discord.com/api/v9/users/@me", headers={"Authorization": tok}, timeout=6)
        )
        return JSONResponse(r.json(), status_code=r.status_code)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/api/discord/user")
async def api_discord_user(id: str = ""):
    tok = read_config().get("token", "").strip()
    if not tok or not id:
        return JSONResponse({"error": "Missing token or user id"}, status_code=400)
    try:
        r = await asyncio.to_thread(
            lambda: req_lib.get(f"https://discord.com/api/v9/users/{id.strip()}", headers={"Authorization": tok}, timeout=6)
        )
        return JSONResponse(r.json(), status_code=r.status_code)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/api/discord/guilds")
async def api_discord_guilds(token: str = ""):
    tok = (token or read_config().get("token", "")).strip()
    if not tok:
        return JSONResponse({"error": "Missing token"}, status_code=400)
    try:
        r = await asyncio.to_thread(
            lambda: req_lib.get("https://discord.com/api/v9/users/@me/guilds", headers={"Authorization": tok}, timeout=6)
        )
        return JSONResponse(r.json(), status_code=r.status_code)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/api/discord/channels")
async def api_discord_channels(guild_id: str = "", token: str = ""):
    tok = (token or read_config().get("token", "")).strip()
    if not tok or not guild_id:
        return JSONResponse({"error": "Missing token or guild_id"}, status_code=400)
    try:
        r = await asyncio.to_thread(
            lambda: req_lib.get(f"https://discord.com/api/v9/guilds/{guild_id.strip()}/channels", headers={"Authorization": tok}, timeout=6)
        )
        return JSONResponse(r.json(), status_code=r.status_code)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


# ── Unified WebSocket (/ws) + Legacy Log Stream (/ws/logs) ──────────────────

@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await websocket.accept()
    logger.WS_CLIENTS.add(websocket)
    logger.set_event_loop(asyncio.get_running_loop())
    try:
        cfg = read_config()
        await websocket.send_json({"type": "config", "data": cfg})
        await websocket.send_json({"type": "logs", "data": logger.LOGS[-250:]})
        await websocket.send_json({"type": "owo_history", "data": logger.OWO_HISTORY[:300]})
        from utils import get_custom_loops
        await websocket.send_json({"type": "loops_updated", "data": get_custom_loops(cfg)})
        await websocket.send_json({"type": "balance_update", "data": cfg.get("owo_balance", "0")})
        paused = is_captcha_paused(cfg)
        owo_on = str(cfg.get("owo_enabled", "true")).lower() == "true"
        st = "captcha_detected" if paused else (cfg.get("bot_status", "running") if owo_on else "hanged_up")
        await websocket.send_json({"type": "status_update", "data": st})
        if paused:
            await websocket.send_json({
                "type": "captcha_alert",
                "data": {
                    "paused": True,
                    "url": cfg.get("captcha_url", ""),
                    "channel_id": cfg.get("captcha_channel_id", ""),
                    "detected_at": cfg.get("captcha_detected_at", ""),
                },
            })

        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            msg_type = data.get("type")

            if msg_type == "update_config":
                delta = data.get("data") or {}
                with _CONFIG_RW_LOCK:
                    updated = write_config(delta, sync=True)
                logger.add_log(f"Config updated: {list(delta.keys())}")
                payload = json.dumps({"type": "config", "data": updated})
                for other in list(logger.WS_CLIENTS):
                    if other is not websocket:
                        try:
                            await other.send_text(payload)
                        except Exception:
                            pass

            elif msg_type == "get_config":
                await websocket.send_json({"type": "config", "data": read_config()})

            elif msg_type == "clear_history":
                logger.clear_history()

            elif msg_type == "resume_captcha":
                res = resume_from_captcha(restore_auto=True)
                await websocket.send_json({"type": "action_result", "data": {"success": True, "action": "resume_captcha", **res}})

            elif msg_type == "owo_action":
                from owo_engine import trigger_owo_action
                res = await asyncio.to_thread(
                    trigger_owo_action,
                    data.get("action", ""),
                    data.get("channel_id", ""),
                    data.get("slot", "token"),
                )
                await websocket.send_json({"type": "action_result", "data": res})

            elif msg_type == "save_loops":
                from utils import save_custom_loops
                saved = save_custom_loops(data.get("data", []))
                logger.broadcast_frame({"type": "loops_updated", "data": saved})

            elif msg_type == "run_loop":
                from owo_engine import run_custom_loop_once
                res = await asyncio.to_thread(run_custom_loop_once, data.get("loop_id", ""), data.get("slot", "token"))
                await websocket.send_json({"type": "action_result", "data": res})

            elif msg_type == "send_custom_command":
                from owo_engine import trigger_custom_command
                res = await asyncio.to_thread(
                    trigger_custom_command,
                    data.get("command", ""),
                    data.get("channel_id", ""),
                    data.get("slot", "token"),
                )
                await websocket.send_json({"type": "action_result", "data": res})

            elif msg_type == "click_button":
                from interaction_handler import click_button
                res = await asyncio.to_thread(
                    click_button,
                    data.get("channel_id", ""),
                    data.get("message_id", ""),
                    data.get("button_label", ""),
                    data.get("custom_id", ""),
                )
                await websocket.send_json({"type": "action_result", "data": res})

            elif msg_type == "react":
                from interaction_handler import react_to_message
                res = await asyncio.to_thread(
                    react_to_message,
                    data.get("channel_id", ""),
                    data.get("message_id", ""),
                    data.get("emoji", ""),
                )
                await websocket.send_json({"type": "action_result", "data": res})

    except WebSocketDisconnect:
        logger.WS_CLIENTS.discard(websocket)
    except Exception:
        logger.WS_CLIENTS.discard(websocket)


@app.websocket("/ws/logs")
async def ws_legacy_logs(websocket: WebSocket):
    await websocket.accept()
    logger.LEGACY_LOG_CLIENTS.add(websocket)
    logger.set_event_loop(asyncio.get_running_loop())
    try:
        for line in list(logger.log_history):
            await websocket.send_text(line)
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        logger.LEGACY_LOG_CLIENTS.discard(websocket)
    except Exception:
        logger.LEGACY_LOG_CLIENTS.discard(websocket)


for _subdir in ("pages", "common", "assets"):
    _dir_path = os.path.join(BASE_DIR, _subdir)
    if os.path.isdir(_dir_path):
        app.mount(f"/{_subdir}", StaticFiles(directory=_dir_path), name=_subdir)


def start_server(port=8080, open_browser=True):
    global ACTIVE_PORT
    ACTIVE_PORT = int(port or 8080)

    def _run_uvicorn():
        uvicorn.run(app, host="0.0.0.0", port=ACTIVE_PORT, log_level="warning")

    threading.Thread(target=_run_uvicorn, daemon=True).start()
    logger.add_log(f"LOOTBOX JR Dashboard live at http://localhost:{ACTIVE_PORT}")
    logger.add_log(f"WebSocket active at ws://localhost:{ACTIVE_PORT}/ws")
    if open_browser:
        def _open():
            time.sleep(0.9)
            try:
                webbrowser.open(f"http://localhost:{ACTIVE_PORT}")
            except Exception:
                pass
        threading.Thread(target=_open, daemon=True).start()
