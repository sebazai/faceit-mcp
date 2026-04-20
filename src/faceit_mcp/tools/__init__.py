"""AUTO-GENERATED. FACEIT MCP tool registry."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP


from . import championships as _championships
from . import games as _games
from . import hubs as _hubs
from . import leaderboards as _leaderboards
from . import leagues as _leagues
from . import matches as _matches
from . import matchmakings as _matchmakings
from . import organizers as _organizers
from . import players as _players
from . import rankings as _rankings
from . import search as _search
from . import teams as _teams
from . import tournaments as _tournaments


def register_all(mcp: FastMCP) -> None:
    """Register every FACEIT tool with the given FastMCP instance."""
    _championships.register(mcp)
    _games.register(mcp)
    _hubs.register(mcp)
    _leaderboards.register(mcp)
    _leagues.register(mcp)
    _matches.register(mcp)
    _matchmakings.register(mcp)
    _organizers.register(mcp)
    _players.register(mcp)
    _rankings.register(mcp)
    _search.register(mcp)
    _teams.register(mcp)
    _tournaments.register(mcp)
