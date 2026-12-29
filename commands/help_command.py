"""
commands/help_command.py — Structured Zero-Emoji Help Manifest for LOOTBOX JR
"""

COMMANDS_DOC = {
    "core": {
        "title": "CORE & CONFIG",
        "description": "Prefix, echo, channel setup, listeners, dashboard link",
        "commands": {
            "help": ("Show command overview, category submenu, or command usage.", ".help [category | command]"),
            "prefix": ("View or update the active command prefix.", ".prefix [new_char]"),
            "say": ("Echo text into the current channel.", ".say <message>"),
            "set": ("Configure OwO channel IDs, prefix, delay, or listeners.", ".set cid [id | all]"),
            "cid": ("Show current Discord channel ID.", ".cid"),
            "uid": ("Show your UID or a mentioned user's UID.", ".uid [@user]"),
            "addl": ("Authorize an extra Discord UID to issue commands.", ".addl <uid | @user>"),
            "dashboard": ("Show or set live Render / local dashboard URL.", ".dashboard [url]"),
            "ping": ("Check bot connection, state, and Cowoncy balance.", ".ping"),
            "status": ("Show engine metrics or recent OwO activity.", ".status [history last <count>]"),
            "history": ("Browse paginated OwO loot/hunt/battle/cash history.", ".history [page]"),
            "allow": ("Add channel ID to active targets.", ".allow [channel_id]"),
            "block": ("Remove channel ID from active targets.", ".block [channel_id]"),
            "purge": ("Delete recent self messages in current channel.", ".purge [count]"),
        },
    },
    "owo": {
        "title": "OWO AUTOMATION",
        "description": "Hunt, battle, pray, daily, cash, lootbox & captcha controls",
        "commands": {
            "owo": ("Toggle master OwO automation ON/OFF.", ".owo"),
            "hunt": ("Toggle auto hunt or run once with `now`.", ".hunt [on|off|now]"),
            "battle": ("Toggle auto battle or run once with `now`.", ".battle [on|off|now]"),
            "pray": ("Toggle pray/curse mode or run once.", ".pray [pray|curse|now]"),
            "daily": ("Dispatch `owo daily` or toggle auto daily.", ".daily [on|off]"),
            "cash": ("Trigger immediate Cowoncy balance sync.", ".cash"),
            "lb": ("Open all lootboxes/crates or toggle auto opener.", ".lb [on|off]"),
            "loop": ("List, toggle, or execute custom Loop Maker chains.", ".loop [run|on|off <name>]"),
            "send": ("Send any custom OwO or raw Discord command immediately.", ".send <command>"),
            "cooldown": ("Show current hunt/battle/pray/cash intervals.", ".cooldown"),
            "stop": ("Emergency pause all OwO automation.", ".stop"),
            "resume": ("Clear persistent captcha lock after human verification.", ".resume"),
        },
    },
}

COMMAND_SUGGESTIONS = {
    "bal": "cash",
    "balance": "cash",
    "cowoncy": "cash",
    "lootbox": "lb",
    "crate": "lb",
    "crates": "lb",
    "curse": "pray",
    "start": "owo",
    "dark": "owo",
    "cmds": "help",
    "menu": "help",
    "info": "status",
    "hist": "history",
    "dash": "dashboard",
    "dasbaord": "dashboard",
    "url": "dashboard",
    "verify": "resume",
    "verifydone": "resume",
    "unpause": "resume",
    "captcha": "resume",
    "addlistener": "addl",
}


def _blockquote(lines):
    return "\n".join(f"> {line}" if line else ">" for line in lines)


def get_help_manifest(prefix, query=None):
    prefix = prefix or "."
    query = query.strip().lower() if query else ""

    if query in COMMANDS_DOC:
        cat = COMMANDS_DOC[query]
        lines = [f"[ {cat['title']} ]", cat["description"]]
        embed = [f"### **LOOTBOX JR — {cat['title']}**", f"*{cat['description']}*", ""]
        for cname, (desc, usage) in cat["commands"].items():
            u = usage.replace(".", prefix, 1) if usage.startswith(".") else usage
            lines.append(f"{prefix}{cname}: {desc}")
            embed.append(f"**`{u}`** — {desc}")
        embed.extend(["", f"-# Type `{prefix}help` for main menu • `{prefix}help <command>` for details"])
        return lines, f"Help - {cat['title']}", _blockquote(embed)

    if query:
        for cat in COMMANDS_DOC.values():
            for cname, (desc, usage) in cat["commands"].items():
                if query == cname:
                    u = usage.replace(".", prefix, 1) if usage.startswith(".") else usage
                    return [f"{prefix}{cname}: {desc}"], f"Help - {cname}", _blockquote([
                        f"### **COMMAND: `{prefix}{cname}`**",
                        f"**Category:** {cat['title']}",
                        f"**Description:** {desc}",
                        f"**Usage:** `{u}`",
                    ])
        sug = COMMAND_SUGGESTIONS.get(query)
        if sug:
            return [f"Unknown: {prefix}{query} -> {prefix}{sug}"], "Help Suggestion", _blockquote([
                f"**Unknown Command:** `{prefix}{query}`",
                f"Did you mean **`{prefix}{sug}`**?",
            ])
        return [f"Unknown help topic: {query}"], "Help", _blockquote([f"Unknown command `{query}`. Type `{prefix}help`."])

    embed = [
        "### **LOOTBOX JR — COMMAND DIRECTORY**",
        f"Active Prefix: **`{prefix}`**  •  OwO Automation & Monitor",
        "",
    ]
    lines = ["[ LOOTBOX JR COMMANDS ]"]
    for cat_key, cat in COMMANDS_DOC.items():
        names = "  ".join(f"`{prefix}{k}`" for k in cat["commands"].keys())
        embed.append(f"**{cat['title']}** *(type `{prefix}help {cat_key}`)*")
        embed.append(names)
        embed.append("")
        lines.append(f"{cat['title']}: {', '.join(cat['commands'].keys())}")
    embed.append(f"-# Example: `{prefix}cash` • `{prefix}lb` • `{prefix}set cid` • `{prefix}resume`")
    return lines, "Help Directory", _blockquote(embed)


def handle_unknown_command(cmd, prefix):
    sug = COMMAND_SUGGESTIONS.get(cmd)
    if sug:
        return [f"Did you mean {prefix}{sug}?"], "Unknown Command", _blockquote([
            f"**Unknown Command:** `{prefix}{cmd}`",
            f"Did you mean **`{prefix}{sug}`**?",
        ])
    return [f"Unknown command: {prefix}{cmd}"], "Unknown Command", _blockquote([
        f"**Unknown Command:** `{prefix}{cmd}` — type `{prefix}help` for commands."
    ])
