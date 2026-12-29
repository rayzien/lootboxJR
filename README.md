<div align="center">

# LOOTBOX JR (`lootboxJR`)

**100% Open-Source OwO Automation Controller, Cowoncy Tracker & Real-Time Web UI**

[![Python Version](https://img.shields.io/badge/Python-3.10%2B-blue.svg?style=for-the-badge&logo=python)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-WebSocket-009688.svg?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)
[![Render Deploy](https://img.shields.io/badge/Deploy-Render-46E3B7.svg?style=for-the-badge&logo=render)](https://render.com/)

*Dark obsidian crimson UI, unlimited multi-account OwO automation (Hunt, Battle, Pray/Curse, Daily, Lootboxes, Cowoncy Sync), persistent OwO captcha lock, isolated Supabase `lbjr_*` tables, zero AI/ML bloat, and zero emojis.*

</div>

---

## Core Architecture

- **Zero AI / Vision Bloat:** Purpose-built strictly for OwO workflows (`discum` + `FastAPI` + `uvicorn` + `websockets`). Lightweight enough to run effortlessly on low-RAM cloud tiers, Windows, Linux, and Termux.
- **Unlimited Multi-Account Profiles:** Add, toggle, edit, and delete Discord tokens (`token`, `token2`, ...) live without restarts, complete with real Discord user PFPs, server icons, and unlimited channel selection.
- **Automated OwO Loops:** Randomized Hunt, Battle, Pray/Curse, 12-hour Daily, Lootbox/Crate Opener (`owo lb all` / `owo crate all`), and Cowoncy balance scraping (`owo cash`).
- **Custom Economy & Command Loop Maker (`/loops`):** Visual step-by-step workflow designer to chain OwO Economy commands (`cash`, `daily`, `quest`, `checklist`, `vote`, `shop`, `buy`, `inv`, `give`) and grind commands in any order with custom wait times, random jitter, repeat intervals, and `.loop` Discord triggers.
- **Persistent OwO Captcha Shield:** Detects OwO human verification prompts in any DM or channel, halts all loops immediately, persists `captcha_paused=true` and the exact link to Supabase `lbjr_config`, surfaces a live verification banner across every page, and resumes cleanly via Dashboard button or Discord `.resume`.
- **Isolated Supabase Cloud Persistence (`lbjr_*`):** Uses `.env` credentials (`SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_ACCESS_TOKEN`) to auto-create and sync `lbjr_config`, `lbjr_history`, `lbjr_logs`, and `lbjr_runtime_state` without touching any other tables in shared Supabase projects.

---

## Discord Commands

Replace `.` with your custom prefix if modified via `.prefix`.

| Command | Syntax | Purpose |
| :--- | :--- | :--- |
| **Help** | `.help [category \| command]` | Blockquote command directory |
| **OwO Master** | `.owo` | Toggle OwO automation ON/OFF |
| **Hunt** | `.hunt [on \| off \| now]` | Toggle auto hunt or dispatch once |
| **Battle** | `.battle [on \| off \| now]` | Toggle auto battle or dispatch once |
| **Pray / Curse** | `.pray [pray \| curse \| now]` | Configure or run luck boost |
| **Daily** | `.daily [on \| off]` | Claim daily reward or toggle auto daily |
| **Cash** | `.cash` | Sync live Cowoncy balance |
| **Lootboxes** | `.lb [on \| off]` | Open all lootboxes/crates or toggle auto opener |
| **Custom Loops** | `.loop [run \| on \| off <name>]` | List, toggle, or execute custom Economy/Command loops |
| **Resume** | `.resume` | Clear captcha lock after verification |
| **Stop** | `.stop` | Emergency pause all OwO automation |
| **Status** | `.status [history last <n>]` | View balance, stats & recent events |
| **Channel** | `.set cid [id \| all]` | Bind active target OwO channel(s) |
| **Listener** | `.addl <uid \| @user>` | Authorize an extra Discord user ID |
| **Dashboard** | `.dashboard` | Print live Render / local Web UI URL |

---

## Quick Start

### Windows (One-Click Auto Installer)
Double-click `setup_and_run.bat` (auto-installs Python 3.12 if missing, launches the setup wizard, builds `.venv`, and starts the server).

### Manual / Terminal / Termux
```bash
git clone https://github.com/rayzien/lootboxJR.git
cd lootboxJR
python main.py
```

Run `python main.py --setup` anytime to configure `.env` Supabase credentials or `config.txt` interactively.

---

## License
MIT License — open-source project maintained by **rayzien**.
