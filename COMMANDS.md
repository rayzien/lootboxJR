# OwO Bot Complete Command Catalogue & Research Notes (`LOOTBOX JR`)

> **Research Scope:** Verified Discord **OwO Bot** (`408785106942164992`) command catalogue, aliases, safety tiers, and `owo_engine.py` automation mapping.
> **Prefix Convention:** Default bot prefix is `owo` (case-insensitive). Single-letter shorthands typically substitute `w` where enabled (e.g., `wh` for `owo hunt`, `wb` for `owo battle`, `wz` for `owo zoo`, `wc` for `owo crate`, `wlb` for `owo lootbox`).
> **Grounding Sources:** OwO Bot Fandom Wiki, OwO Bot guides/store docs, and Top.gg docs (checked `2026-12-13`).
> **Live Execution Status:** `PENDING_LIVE_RUN` — `LOOTBOX JR` currently has no active Discord token (`token=""`) or target channel (`owo_channel=""`) configured in `lbjr_config`. Configure a test token + channel in Profiles before dispatching live probes.

---

## Safety Classification Key (Pre-Execution Guard)

| Tier | Meaning | Safe for Automated One-by-One Research? |
| :--- | :--- | :--- |
| `SAFE_READ` | Read-only status/lookup; spends nothing and mutates no inventory | Yes (rate-limited with `>= 4s` gap) |
| `SAFE_HARVEST` | Standard progression loops (`hunt`, `battle`, `pray`, `curse`, `daily`); watch cooldowns & captchas | Yes (with human jitter) |
| `ECONOMY_SPEND` | Spends Cowoncy, opens crates/lootboxes, transfers balance, or wagers in games | Only on explicit user approval |
| `DESTRUCTIVE` | Irreversibly sells/sacrifices animals, dismantles gear, or divorces | Do NOT auto-run blindly |
| `ADMIN_SERVER` | Modifies server-wide bot prefixes/filters/toggles (requires Manage Server) | Skip on shared servers |

---

## 1. Animals, Hunting, Zoo & Autohunt

| Command | Short Alias / `w` Form | Syntax | Safety Tier | Function & Research Notes | `owo_engine.py` Support |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `owo hunt` | `h`, `catch`, `wh` | `owo hunt` | `SAFE_HARVEST` | Hunts animals (~15s cooldown; minimum `15s` in scheduler). Drops animals, XP, and occasional lootboxes/crates. | Automated scheduler + response parser + counter |
| `owo zoo` | `z`, `wz` | `owo zoo` | `SAFE_READ` | Displays all caught animals grouped by tier/rank. Useful for checking total catches before selling/sacrificing. | Not yet parsed |
| `owo owodex` | `wd` | `owo owodex <animal>` | `SAFE_READ` | Inspects species stats and owned count for a specific animal. | Not needed |
| `owo autohunt` | `ah`, `huntbot`, `hb` | `owo autohunt <cowoncy>` | `ECONOMY_SPEND` | Funds an automated huntbot run using Cowoncy over a timed duration; traits upgradeable with essence. | Planned candidate (read status only by default) |
| `owo sell` | `sell` | `owo sell <animal \| rank \| all>` | `DESTRUCTIVE` | Sells unwanted zoo animals for Cowoncy. Never run `sell all` unconfirmed. | Excluded for safety |
| `owo sacrifice` | `sac` | `owo sacrifice <animal \| rank>` | `DESTRUCTIVE` | Converts duplicate animals into essence for autohunt upgrades. | Excluded for safety |

---

## 2. Economy, Currency, Daily, Quests & Checklists

| Command | Aliases | Syntax | Safety Tier | Function & Research Notes | `owo_engine.py` Support |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `owo cowoncy` | `cash`, `balance` | `owo cash` | `SAFE_READ` | Returns current Cowoncy balance (`currently have **X** cowoncy`). | Automated sync + live regex balance parser (`owo_balance`) |
| `owo daily` | `daily` | `owo daily` | `SAFE_HARVEST` | Claims daily Cowoncy stipend and increments streak bonus. | Automated 12h scheduler + `.daily` command + parser |
| `owo quest` | `quest` | `owo quest` / `owo quest rr` | `SAFE_READ` (`rr` mutates once/day) | Shows daily quest objectives and payout rewards (`rr` rerolls a quest once per day). | Quick UI action (`trigger_owo_action('quest')`); parser candidate |
| `owo checklist` | `task`, `tasks`, `cl` | `owo checklist` | `SAFE_READ` | Displays daily/weekly checklist tasks (vote, cookie, hunt, battle) and bonus boxes/shards. | Quick UI action (`trigger_owo_action('checklist')`); parser candidate |
| `owo vote` | `vote` | `owo vote` | `SAFE_READ` | Generates external voting links (rewards extra Cowoncy & lootboxes when voted externally). | Reference only |
| `owo shop` | `shop` | `owo shop` | `SAFE_READ` | Lists purchasable shop items (rings, wallpapers, items) with IDs and prices. | Not yet parsed |
| `owo buy` | `buy` | `owo buy <id>` | `ECONOMY_SPEND` | Purchases an item by ID from the shop. | Manual only |
| `owo inventory` | `inv` | `owo inventory` | `SAFE_READ` | Lists owned items, gems, lootboxes, crates, and rings. | Great candidate for auto gem-check parser |
| `owo give` | `give` | `owo give @user <amount>` | `ECONOMY_SPEND` | Transfers Cowoncy to another Discord user. | Manual only |

---

## 3. Lootboxes, Crates, Weapons & Gems

| Command | Aliases | Syntax | Safety Tier | Function & Research Notes | `owo_engine.py` Support |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `owo lootbox` | `lb`, `wlb` | `owo lootbox [all \| count]` | `ECONOMY_SPEND` | Opens lootboxes (`owo lb all`) to drop gems that boost hunt yield/tiers. | Optional toggle (`lootbox_enabled`), `.lb`, & UI Quick Action |
| `owo crate` | `wc` | `owo crate [all]` | `ECONOMY_SPEND` | Opens weapon crates (`owo crate all`) for weapons and shards. | Paired with `lootbox_enabled` + `.crate` + UI Quick Action |
| `owo weaponshards` | `ws` | `owo weaponshards` | `SAFE_READ` | Checks shards obtained from dismantling weapons (used to reroll passives/stats). | Planned candidate |
| `owo equip` | `equip` | `owo equip <weapon \| item>` | `SAFE_HARVEST` | Equips weapons or upgrades onto active team loadout / hunt gems. | Planned candidate (auto-equip gems) |

---

## 4. Battles, Pets & Team Management

| Command | Aliases | Syntax | Safety Tier | Function & Research Notes | `owo_engine.py` Support |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `owo battle` | `b`, `fight`, `wb` | `owo battle [@user]` | `SAFE_HARVEST` | Pits active pet team in PvE (streak) or PvP (`@user`) combat (~15s+ cooldown). | Automated scheduler + response parser + `.battle` |
| `owo pets` | `pet` | `owo pets` | `SAFE_READ` | Lists active trained battle pets, levels, and XP stats. | Reference |
| `owo team` | `teams` | `owo team` | `SAFE_READ` | Displays active combat lineup (up to 3 pets per team). | Reference |
| `owo setteam` | `setteam` | `owo setteam <preset>` | `SAFE_HARVEST` | Switches between preset PvE and PvP pet teams. | Manual |
| `owo rename` | `rename` | `owo rename <animal> <name>` | `SAFE_HARVEST` | Assigns a custom nickname to a pet. | Manual |

---

## 5. Gambling & Games of Chance

All commands below risk Cowoncy balances and should **not** be run unattended during research unless using a minimal wager on an approved test account:

| Command | Syntax | Safety Tier | Mechanics |
| :--- | :--- | :--- | :--- |
| `owo slots` | `owo slots <amount>` | `ECONOMY_SPEND` | Slot machine wager multiplier |
| `owo coinflip` | `owo coinflip <amount> <h\|t>` | `ECONOMY_SPEND` | 50/50 Heads/Tails Cowoncy wager |
| `owo blackjack` | `owo blackjack <amount>` | `ECONOMY_SPEND` | Interactive Blackjack round against OwO Bot |
| `owo lottery` | `owo lottery` | `ECONOMY_SPEND` | Enters global/server Cowoncy lottery pool |
| `owo highlow` | `owo highlow` | `ECONOMY_SPEND` | Card high/low prediction minigame |
| `owo mines` | `owo mines` | `ECONOMY_SPEND` | Grid minesweeper risk/reward game |

---

## 6. Leaderboards & Personal Rankings

| Command | Aliases | Syntax & Subcategories | Safety Tier | Function |
| :--- | :--- | :--- | :--- | :--- |
| `owo top` | `rank`, `ranking` | `owo top <category> [global] [count]` | `SAFE_READ` | Subcategories: `points`, `guild`, `zoo`, `money`/`cowoncy`, `cookie`, `pet`, `huntbot`, `luck`, `curse`, `battle`, `daily`, `level`, `shard` |
| `owo my` | `me`, `guild` | `owo my <category> [global]` | `SAFE_READ` | Shows your personal or guild rank position across the same categories |

---

## 7. Social, Marriage, Roleplay Actions & Memes

### Social & Blessing Commands
| Command | Syntax | Safety Tier | Function & Research Notes |
| :--- | :--- | :--- | :--- |
| `owo pray` | `owo pray [@user]` | `SAFE_HARVEST` | Grants luck/pray blessing (~5m cooldown). Supported by `owo_engine.py` (`pray_mode=pray`). |
| `owo curse` | `owo curse [@user]` | `SAFE_HARVEST` | Casts curse (~5m cooldown). Supported by `owo_engine.py` (`pray_mode=curse`). |
| `owo cookie` | `owo cookie [@user]` | `SAFE_HARVEST` | Sends daily reputation cookie to another user (part of `checklist`). |
| `owo profile` | `owo profile [@user]` | `SAFE_READ` | Displays user stats, level progress, marital status, and rank card. |
| `owo level` | `owo level` | `SAFE_READ` | Checks current social XP and level. |
| `owo propose` | `owo propose @user` | `ECONOMY_SPEND` | Sends a marriage proposal (typically uses a shop ring). |
| `owo acceptmarriage` | `owo acceptmarriage @user` | `SAFE_HARVEST` | Accepts incoming marriage proposal. |
| `owo declinemarriage` | `owo declinemarriage @user` | `SAFE_HARVEST` | Declines incoming marriage proposal. |
| `owo divorce` | `owo divorce` | `DESTRUCTIVE` | Ends active marriage. |
| `owo ship` | `owo ship @u1 [@u2]` | `SAFE_READ` | Computes playful compatibility score. |
| `owo owoify` | `owo owoify <text>` | `SAFE_READ` | Translates plain text into OwO-style text. |
| `owo translate` | `owo translate <text>` | `SAFE_READ` | Translates text. |
| `owo avatar` | `owo avatar [@user]` | `SAFE_READ` | Displays full-size Discord avatar. |
| `owo wallpaper` | `owo wallpaper` | `SAFE_READ` | Displays/manages OwO wallpaper. |

### Roleplay Actions
`cuddle`, `hug`, `snuggle`, `hold`, `handholding`, `kiss`, `pat`, `pats`, `boop`, `lick`, `nom`, `highfive`, `greet`, `wave`, `poke`, `slap`, `bite`, `tickle`, `bully`, `insult`, `stare`, `kill`, `punch` (`SAFE_READ` social GIF reactions targeting `@user`).

### Meme Generators
`isthisa`, `drake` (`arg1 | arg2`), `distractedbf` (`distracted`), `communism` (`communismcat`), `eject` (`amongus`), `emergency` (`emergencymeeting`), `slapcar`, `headpat`, `spongebobchicken` (`SAFE_READ` image/text memes).

---

## 8. Utility & Server Administration

| Command | Aliases | Syntax | Safety Tier | Function |
| :--- | :--- | :--- | :--- | :--- |
| `owo help` | `help` | `owo help [command]` | `SAFE_READ` | Displays live command documentation and arguments from OwO Bot itself. |
| `owo ping` | `ping` | `owo ping` | `SAFE_READ` | Measures OwO Bot gateway response latency. |
| `owo stats` | `stats` | `owo stats` | `SAFE_READ` | Displays global OwO Bot statistics. |
| `owo shard` | `shards` | `owo shard` | `SAFE_READ` | Displays Discord shard information. |
| `owo math` | `math` | `owo math <expr>` | `SAFE_READ` | Evaluates math expressions. |
| `owo invite` | `invite` | `owo invite` | `SAFE_READ` | Generates OwO Bot invite link. |
| `owo feedback` | `feedback` | `owo feedback <msg>` | `ADMIN_SERVER` | Submits feedback message to developers. |
| `owo prefix` | `prefix` | `owo prefix [new]` | `ADMIN_SERVER` | Views or changes server OwO prefix (Manage Server required). |
| `owo enable` / `owo disable` | `enable`, `disable` | `owo disable <cmd>` | `ADMIN_SERVER` | Enables/disables specific commands in a server channel (Manage Server). |
| `owo censor` / `owo uncensor` | `censor`, `uncensor` | `owo censor ...` | `ADMIN_SERVER` | Configures chat censor settings (Manage Server). |

---

## 9. One-by-One Live Research Log (Template Ready for Active Channel)

Once a valid Discord token and target `owo_channel` are saved in `LOOTBOX JR` (`/profiles` -> Supabase `lbjr_config`), run **non-destructive** batches spaced at `>= 4.5s` intervals (with `owo_engine.py` captcha guard armed) to record exact Discord response embeds and regex signatures below:

| Order | Command Probe | Safety Tier | Observed Status | Key Response Fields / Regex Captured | Notes |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `owo help` | `SAFE_READ` | Pending live token | — | Capture exact current bot-reported categories |
| 2 | `owo ping` | `SAFE_READ` | Pending live token | — | Baseline latency & response text |
| 3 | `owo cash` | `SAFE_READ` | Pending live token | `currently have **X** cowoncy` | Already wired in `parse_cowoncy_amount()` |
| 4 | `owo daily` | `SAFE_HARVEST` | Pending live token | Claim vs cooldown countdown text | Verify exact remaining timer string |
| 5 | `owo quest` | `SAFE_READ` | Pending live token | Quest lines & progress counters | Needed for future auto-quest parser |
| 6 | `owo checklist` | `SAFE_READ` | Pending live token | Checklist tasks (`vote`, `cookie`, `hunt`, `battle`) | Needed for automated task completion |
| 7 | `owo inventory` | `SAFE_READ` | Pending live token | Gem IDs, lootbox count (`lb`), crate count (`wc`) | Enables smart auto-gem equip + auto-open only when count > 0 |
| 8 | `owo zoo` | `SAFE_READ` | Pending live token | Tier breakdown & essence counts | Summary metrics |
| 9 | `owo team` / `owo pets` | `SAFE_READ` | Pending live token | Active 3-pet team names & XP | Combat tracker |
| 10 | `owo hunt` | `SAFE_HARVEST` | Pending live token | Caught animals & bonus drop wording | Already wired in `parse_owo_message()` |
| 11 | `owo battle` | `SAFE_HARVEST` | Pending live token | Win/Loss/Draw & XP gain wording | Already wired in `parse_owo_message()` |
| 12 | `owo pray` | `SAFE_HARVEST` | Pending live token | Pray confirmation & luck point text | Already wired in `parse_owo_message()` |
| 13 | `owo autohunt` | `SAFE_READ` (no amount) | Pending live token | Current Huntbot timer/status & essence traits | Inspect only (`<amount>` omitted so 0 Cowoncy spent) |
| 14 | `owo profile` | `SAFE_READ` | Pending live token | Profile embed fields (cowoncy, level, daily streak) | — |
| 15 | `owo top cowoncy` / `owo my` | `SAFE_READ` | Pending live token | Leaderboard embed layout | — |
| 16 | `owo weaponshards` | `SAFE_READ` | Pending live token | Current shard balance | — |

---

## 10. High-Value Automation Upgrades Discovered from This Research

1. **Smart Inventory Gate (`owo inventory` parser):** Instead of running `owo lb all` blindly every 10 minutes, parse `owo inv` lootbox/crate counts and owned Gem IDs so `LOOTBOX JR` only opens boxes or equips gems when inventory actually contains them.
2. **Quest & Checklist Tracker (`owo quest` + `owo checklist`):** Parse active daily quests (e.g., `"Hunt 10 times"`, `"Battle 5 times"`, `"Use an action command"`) and checklist status automatically to prioritize unfinished bonus rewards.
3. **Zero-Spend Huntbot Supervisor (`owo autohunt` / `hb`):** Read remaining Huntbot duration safely (no amount arg) and optionally trigger/claim when a timer completes if the user enables Huntbot auto-claim in Settings.
4. **Auto-Cookie (`owo cookie`):** Optional daily checklist helper targeting configured friend/self UID.
