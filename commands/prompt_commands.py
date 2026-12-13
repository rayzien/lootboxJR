"""
commands/prompt_commands.py — Confirm/Cancel prompt helpers (.yes / .no)
"""
from interaction_handler import click_button


def handle_prompt_action(action, bot, channel_id, prefix):
    return [f"Prompt action requested: {action}"], "Prompt Action", f"> **Prompt `{action.upper()}` acknowledged.** Use the dashboard Interact tab for targeted message IDs."
