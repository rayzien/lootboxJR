"""
commands/config.py — Command configuration defaults for LOOTBOX JR
"""

COMMAND_PREFIX = "."
ENABLED_COMMANDS = [
    "help",
    "ping",
    "status",
    "history",
    "prefix",
    "say",
    "set",
    "cid",
    "uid",
    "addl",
    "dashboard",
    "allow",
    "block",
    "purge",
    "owo",
    "hunt",
    "battle",
    "pray",
    "daily",
    "cash",
    "lb",
    "cooldown",
    "stop",
    "resume",
]
DEFAULT_TIMEOUT = 30


class CommandConfig:
    def __init__(self):
        self.prefix = COMMAND_PREFIX
        self.enabled = ENABLED_COMMANDS
        self.timeout = DEFAULT_TIMEOUT

    def is_enabled(self, command_name: str) -> bool:
        return command_name in self.enabled


command_config = CommandConfig()
