"""``nastech cloud`` subcommand parser."""

from __future__ import annotations


def _cmd_cloud(args):
    from nastech_cli.cloud_agents.cli import cmd_cloud

    return cmd_cloud(args)


def build_cloud_parser(subparsers) -> None:
    """Attach the ``cloud`` subcommand to ``subparsers``."""
    parser = subparsers.add_parser(
        "cloud", help="Move this Nastech into a Nastech Cloud agent",
        description="List your Nastech Cloud agents, move this Nastech into one (replacing it, or a new one "
        "created for it), and undo a move. Uses this install's Nastech sign-in (nastech auth add nastech).")
    actions = parser.add_subparsers(dest="cloud_action")
    actions.add_parser("list", help="List your Nastech Cloud agents")

    move = actions.add_parser(
        "transfer", help="Replace a cloud agent with this Nastech, or create a new one for it",
        description="Back up this Nastech and restore it on a Nastech Cloud agent with nastech import --keep-host: "
        "memory, persona, skills, conversations, scheduled jobs, agents, settings and API keys come over; the "
        "cloud agent keeps its Nastech sign-in, model and provider and Nastech Cloud tools. Messaging bots arrive "
        "switched off and scheduled jobs paused, so this machine keeps running them until you move each one. "
        "The cloud agent backs itself up first; the command prints how to undo.")
    target = move.add_mutually_exclusive_group()
    target.add_argument("--agent", metavar="NAME_OR_ID", help="The cloud agent to replace")
    target.add_argument("--new", nargs="?", const="", metavar="NAME",
                        help="Create a new cloud agent (named after this machine unless NAME is given)")
    move.add_argument("--yes", "-y", action="store_true", help="Do not ask for confirmation")

    undo = actions.add_parser("undo", help="Put a cloud agent back the way it was before a transfer")
    undo.add_argument("--agent", metavar="NAME_OR_ID", required=True, help="The cloud agent to restore")
    undo.add_argument("--archive", required=True,
                      help="The undo point the transfer printed (a backup on the cloud agent)")
    undo.add_argument("--yes", "-y", action="store_true", help="Do not ask for confirmation")

    parser.set_defaults(func=_cmd_cloud)
