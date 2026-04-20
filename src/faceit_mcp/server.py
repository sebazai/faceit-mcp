"""FACEIT MCP server entrypoint."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from faceit_mcp.tools import register_all


INSTRUCTIONS = """\
This MCP server wraps the FACEIT Data API v4 (https://open.faceit.com/data/v4).

Use these tools to look up FACEIT players, teams, hubs, championships, tournaments,
matches, matchmakings, leaderboards, leagues, organizers, and global rankings.

Tool selection hints:
- If you only have a nickname or display name, prefer a `search*` tool first to
  resolve the canonical id, then call the specific `get*` tool with that id.
- If you already have an id (player_id, match_id, team_id, hub_id, ...), call the
  dedicated `get*` tool directly; don't go through search.
- Lifetime/aggregate stats and per-match stats live on different tools for players;
  pick the variant that matches what the caller asked for.

All tools return raw JSON from FACEIT; fields are documented in each tool's
description. Authentication uses a server-side API key from the FACEIT developer
portal, configured via the FACEIT_API_KEY environment variable.
"""


mcp = FastMCP("faceit", instructions=INSTRUCTIONS)
register_all(mcp)


def main() -> None:
    """Run the server over stdio (the default FastMCP transport)."""
    mcp.run()


if __name__ == "__main__":
    main()
