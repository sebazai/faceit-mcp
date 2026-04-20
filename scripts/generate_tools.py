#!/usr/bin/env python3
"""Generate FACEIT MCP tool modules from swagger.json.

Reads the FACEIT Data API v4 Swagger 2.0 spec (``swagger.json`` at the repo
root) and writes one Python module per Swagger ``tag`` into
``src/faceit_mcp/tools/``. Each module exposes a ``register(mcp)`` function
that declares every operation in that tag as a FastMCP tool.

The output is committed to git so the MCP server runs without the spec.

Usage
-----

    python scripts/generate_tools.py

Customise
---------

* ``OPERATION_OVERRIDES`` - per-operation renames and tweaks (used for the
  two ``getPlayerStats`` entries in swagger).
* ``TAG_HINTS`` - per-tool "Use this when / Don't use this when" disambiguation
  text that's appended to the tool description. This is the main lever for
  making tools easier for an agent to pick correctly.
"""

from __future__ import annotations

import json
import keyword
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SWAGGER_PATH = ROOT / "swagger.json"
TOOLS_DIR = ROOT / "src" / "faceit_mcp" / "tools"


# ---------------------------------------------------------------------------
# Overrides: fix operationId collisions and clean summaries.
# Keyed by (operationId, path) so we disambiguate the two getPlayerStats.
# ---------------------------------------------------------------------------
OPERATION_OVERRIDES: dict[tuple[str, str], dict[str, str]] = {
    ("getPlayerStats", "/players/{player_id}/games/{game_id}/stats"): {
        "tool_name": "faceit_getPlayerRecentMatchStats",
        "summary": "Retrieve paginated per-match statistics for a player in a specific game.",
    },
    ("getPlayerStats", "/players/{player_id}/stats/{game_id}"): {
        "tool_name": "faceit_getPlayerLifetimeStats",
        "summary": "Retrieve lifetime aggregate statistics for a player in a specific game.",
    },
}


# ---------------------------------------------------------------------------
# Disambiguation hints: appended to the tool description so an LLM agent can
# pick the right tool among similarly-named siblings. Keys are operationId;
# for the getPlayerStats collision, use the override's tool_name (without the
# "faceit_" prefix) to key the hint.
# ---------------------------------------------------------------------------
TAG_HINTS: dict[str, str] = {
    # --- Championships ---
    "getChampionships": (
        "Use when listing all championships for a given game, optionally filtered by "
        "status (upcoming/ongoing/past). For free-text search by championship name use "
        "searchChampionships instead."
    ),
    "getChampionship": (
        "Use when you already have a championship_id and want the full championship "
        "record. Use the `expanded` parameter to include the organizer and game inline "
        "in a single call."
    ),
    "getChampionshipMatches": (
        "Use to page through matches of a known championship. For a flat list of "
        "finished-match results (winners only) use getChampionshipResults."
    ),
    "getChampionshipResults": (
        "Use when you only care about the final results of a championship's matches. "
        "For live/upcoming match details use getChampionshipMatches."
    ),
    "getChampionshipSubscriptions": (
        "Use to list the teams or players that subscribed to a championship "
        "(registrations). Not for hub members - use getHubMembers for that."
    ),
    "searchChampionships": (
        "Use when you only have a (possibly partial) championship name. Once you have "
        "the id, switch to getChampionship for the full record."
    ),

    # --- Games ---
    "getAllGames": (
        "Use to enumerate every game supported on FACEIT (CS2, Dota 2, LoL, etc.). "
        "Often the first step to discover valid game_id values for other tools."
    ),
    "getGame": (
        "Use to fetch the canonical record for one game by its game_id (string slug). "
        "Call getParentGame if the id points to a region-specific variant and you want "
        "the parent."
    ),
    "getParentGame": (
        "Use when the game_id is a region-specific variant (e.g. a regional CS2 pool) "
        "and you want the canonical parent game."
    ),
    "getGameMatchmakings": (
        "Use to list the matchmaking queues a game exposes. Drill down with "
        "getMatchmaking for details about a single matchmaking."
    ),
    "getQueuesByEntityFilters": (
        "Use to list queues for a game with arbitrary entity filters. If you already "
        "know the region use getQueuesByRegion; if you know the queue_id use "
        "getQueueById."
    ),
    "getQueueById": (
        "Use when you already have a queue_id and want its configuration and current "
        "state."
    ),
    "getQueueBans": (
        "Use to list the map/region/etc. bans currently active on a queue."
    ),
    "getQueuesByRegion": (
        "Use to list queues available in a specific region of a game (e.g. EU, NA). "
        "Pick getQueuesByEntityFilters instead when filtering by non-region entities."
    ),

    # --- Hubs ---
    "getHub": (
        "Use when you already have a hub_id. Use the `expanded` parameter to inline the "
        "organizer and game records in one call. For fuzzy name search use searchHubs."
    ),
    "getHubMatches": (
        "Use to list a hub's matches (upcoming/ongoing/past). For hub members use "
        "getHubMembers, for hub leaderboards use getHubLeaderboards."
    ),
    "getHubMembers": (
        "Use to list the players that belong to a hub, optionally filtered by role. "
        "For ranking of members use getHubRanking."
    ),
    "getHubRoles": "Use to list the roles that members of a hub can hold (admin, member, etc.).",
    "getHubRules": "Use to read the rules document attached to a hub.",
    "getHubStats": (
        "Use to fetch aggregate hub-wide statistics (matches played, top players, etc.)."
    ),

    # --- Leaderboards ---
    "getChampionshipLeaderboards": (
        "Use to list all leaderboards (groups / stages) inside a championship. For a "
        "specific group's ranking use getChampionshipGroupRanking."
    ),
    "getChampionshipGroupRanking": (
        "Use when you have a championship_id and a group number and want the full "
        "ordered ranking of that group."
    ),
    "getHubLeaderboards": (
        "Use to list all leaderboards attached to a hub. For a specific named ranking "
        "use getHubRanking (all-time) or getHubSeasonRanking (per season)."
    ),
    "getHubRanking": (
        "Use for the hub's all-time ranking across every season. Use "
        "getHubSeasonRanking for a specific season."
    ),
    "getHubSeasonRanking": (
        "Use for the ranking of a hub for one specific season number. Use getHubRanking "
        "for all-time."
    ),
    "getLeaderboard": (
        "Use when you already have a leaderboard_id (from "
        "getChampionshipLeaderboards or getHubLeaderboards) and want its ranking."
    ),
    "getPlayerRankingInLeaderboard": (
        "Use to look up where a single player sits on a specific leaderboard. Returns "
        "the entry with position and score rather than the whole board."
    ),

    # --- Leagues ---
    "getLeagueById": (
        "Use to fetch a FACEIT league's configuration by its league_id."
    ),
    "getLeagueSeason": (
        "Use to fetch one season of a league (standings, divisions, dates)."
    ),
    "getPlayerForLeagueSeason": (
        "Use to look up a single player's division/placement within one season of a "
        "league. Requires league_id, season_id, and player_id together."
    ),

    # --- Matches ---
    "getMatch": (
        "Use to fetch the full record of one match by match_id (lobby, factions, "
        "results, voting, etc.). For per-round/player stats use getMatchStats."
    ),
    "getMatchStats": (
        "Use to fetch detailed statistics of a finished match (rounds, K/D/A per "
        "player, map, score). Returns empty/404 for matches that have not finished."
    ),

    # --- Matchmakings ---
    "getMatchmaking": (
        "Use to fetch one matchmaking configuration by matchmaking_id. For the list of "
        "matchmakings belonging to a game use getGameMatchmakings."
    ),

    # --- Organizers ---
    "getOrganizerByName": (
        "Use when you only have an organizer name string and need the canonical "
        "organizer record (including organizer_id). For id-based lookup use "
        "getOrganizer."
    ),
    "getOrganizer": (
        "Use when you already have an organizer_id. For name-based lookup use "
        "getOrganizerByName, for fuzzy search use searchOrganizers."
    ),
    "getOrganizerChampionships": (
        "Use to list championships run by a known organizer, optionally restricted to "
        "published ones."
    ),
    "getOrganizerGames": "Use to list the games an organizer runs events for.",
    "getOrganizerHubs": "Use to list hubs owned by a known organizer.",
    "getOrganizerTournaments": (
        "Use to list tournaments run by a known organizer, optionally filtered to "
        "past or upcoming."
    ),

    # --- Players ---
    "getPlayerFromLookup": (
        "Use when you have an exact nickname OR a game-specific id (Steam ID, Riot id, "
        "etc.) and want the canonical FACEIT player record in a single call. Prefer "
        "this over searchPlayers when the nickname is exact. Prefer getPlayer when you "
        "already have the player_id."
    ),
    "getPlayer": (
        "Use when you already have the FACEIT player_id (UUID). For nickname or "
        "game-id lookup use getPlayerFromLookup; for fuzzy search use searchPlayers."
    ),
    "getPlayerBans": "Use to list active and historical bans for a known player.",
    "getPlayerRecentMatchStats": (
        "Use to page through a player's recent per-match stats for a game (returns one "
        "entry per match). For career totals use getPlayerLifetimeStats. For the "
        "timeline of matches without stats use getPlayerHistory."
    ),
    "getPlayerLifetimeStats": (
        "Use for a player's aggregated lifetime stats in a game (overall K/D, win "
        "rate, map-level totals). For per-match stats use getPlayerRecentMatchStats."
    ),
    "getPlayerHistory": (
        "Use to list matches a player has played across a time window (offset/limit, "
        "from/to UNIX seconds). Returns match metadata, not stats; pair with "
        "getMatchStats for per-match detail."
    ),
    "getPlayerHubs": "Use to list hubs a player belongs to.",
    "getPlayerTeams": "Use to list teams a player is a member of.",
    "getPlayerTournaments": "Use to list tournaments a player has participated in.",

    # --- Rankings ---
    "getGlobalRanking": (
        "Use for a page of the global game/region leaderboard. For where a specific "
        "player sits use getPlayerRanking (id) or pass `player_id` to this tool to "
        "center the page on them."
    ),
    "getPlayerRanking": (
        "Use to fetch one player's position and nearby context on the global "
        "game/region ranking. For the full leaderboard use getGlobalRanking."
    ),

    # --- Search ---
    "searchChampionships": (
        "Use when you only have a (possibly partial) championship name. Switch to "
        "getChampionship once you have the id."
    ),
    "searchClans": (
        "Use when you only have a clan name. Returns clan records with ids."
    ),
    "searchHubs": (
        "Use when you only have a (possibly partial) hub name. Switch to getHub once "
        "you have the hub_id."
    ),
    "searchOrganizers": (
        "Use for fuzzy organizer name search. For an exact name use "
        "getOrganizerByName; for id-based lookup use getOrganizer."
    ),
    "searchPlayers": (
        "Use for fuzzy nickname search. Prefer getPlayerFromLookup when the nickname "
        "is exact, or getPlayer when you already have the player_id."
    ),
    "searchTeams": (
        "Use when you only have a (possibly partial) team name. Switch to getTeam once "
        "you have the team_id."
    ),
    "searchTournaments": (
        "Use when you only have a (possibly partial) tournament name. Switch to "
        "getTournament once you have the tournament_id."
    ),

    # --- Teams ---
    "getTeam": "Use when you already have the team_id and want the full team record.",
    "getTeamStats": (
        "Use for a team's aggregated statistics in a specific game. Not for "
        "tournament-specific or match-specific stats."
    ),
    "getTeamTournaments": "Use to list tournaments that a team has participated in.",

    # --- Tournaments ---
    "getTournamentsList": (
        "DEPRECATED v1 tournaments list. Prefer searchTournaments, "
        "getOrganizerTournaments, or getTournament as appropriate."
    ),
    "getTournament": (
        "Use when you already have a tournament_id. Use the `expanded` parameter to "
        "inline the organizer and game in one call."
    ),
    "getTournamentBrackets": (
        "Use to fetch the bracket structure of a tournament (stages, matches, seeds)."
    ),
    "getTournamentMatches": "Use to list all matches of a known tournament.",
    "getTournamentTeams": "Use to list teams registered to a known tournament.",
}


# ---------------------------------------------------------------------------
# Swagger type -> Python type rendering.
# ---------------------------------------------------------------------------
TYPE_MAP = {
    "string": "str",
    "integer": "int",
    "number": "float",
    "boolean": "bool",
}


@dataclass
class Parameter:
    swagger_name: str
    py_name: str
    location: str  # "path" or "query"
    py_type: str
    required: bool
    default_literal: str | None  # rendered Python expression for the default
    description: str
    enum: list[Any] | None = None
    minimum: Any | None = None
    maximum: Any | None = None


@dataclass
class Operation:
    tag: str
    path: str
    method: str
    operation_id: str
    tool_name: str
    summary: str
    description: str
    parameters: list[Parameter]
    returns: str
    hint: str = ""


def py_name_for(swagger_name: str) -> str:
    if keyword.iskeyword(swagger_name):
        return swagger_name + "_"
    # camelCase -> snake_case for readability (e.g. publishedOnly -> published_only)
    snake = re.sub(r"(?<!^)(?=[A-Z])", "_", swagger_name).lower()
    return snake


def render_default(param_schema: dict[str, Any], py_type: str) -> str | None:
    if "default" not in param_schema:
        return None
    value = param_schema["default"]
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return repr(value)
    if value is None:
        return "None"
    return repr(value)


def build_parameter(swagger_param: dict[str, Any]) -> Parameter:
    location = swagger_param["in"]
    name = swagger_param["name"]
    required = swagger_param.get("required", False)
    swagger_type = swagger_param.get("type", "string")
    description = swagger_param.get("description", "").strip()
    enum = swagger_param.get("enum")
    minimum = swagger_param.get("minimum")
    maximum = swagger_param.get("maximum")

    if swagger_type == "array":
        item_type = swagger_param.get("items", {}).get("type", "string")
        py_item = TYPE_MAP.get(item_type, "str")
        base_type = f"list[{py_item}]"
    else:
        base_type = TYPE_MAP.get(swagger_type, "str")

    default_literal = render_default(swagger_param, base_type)
    if required and default_literal is None:
        py_type = base_type
    else:
        py_type = f"{base_type} | None"
        if default_literal is None:
            default_literal = "None"

    return Parameter(
        swagger_name=name,
        py_name=py_name_for(name),
        location=location,
        py_type=py_type,
        required=required and default_literal is None,
        default_literal=default_literal,
        description=description,
        enum=enum,
        minimum=minimum,
        maximum=maximum,
    )


def build_operation(
    tag: str,
    path: str,
    method: str,
    spec: dict[str, Any],
) -> Operation:
    op_id = spec["operationId"]
    override = OPERATION_OVERRIDES.get((op_id, path), {})
    tool_name = override.get("tool_name", f"faceit_{op_id}")
    summary = override.get("summary", spec.get("summary") or spec.get("description", "")).strip()
    description = (spec.get("description") or summary).strip()

    params = [build_parameter(p) for p in spec.get("parameters", [])]

    responses = spec.get("responses", {})
    ok = responses.get("200") or responses.get("default") or {}
    returns = ok.get("description", "").strip() or "JSON payload from FACEIT."

    # Hint lookup: prefer tool_name without the faceit_ prefix (so overrides work),
    # fall back to operationId.
    hint_key = tool_name.removeprefix("faceit_")
    hint = TAG_HINTS.get(hint_key) or TAG_HINTS.get(op_id, "")

    return Operation(
        tag=tag,
        path=path,
        method=method.upper(),
        operation_id=op_id,
        tool_name=tool_name,
        summary=summary,
        description=description,
        parameters=params,
        returns=returns,
        hint=hint,
    )


def load_operations() -> dict[str, list[Operation]]:
    data = json.loads(SWAGGER_PATH.read_text())
    by_tag: dict[str, list[Operation]] = {}
    for path, methods in data["paths"].items():
        for method, spec in methods.items():
            tag = (spec.get("tags") or ["Misc"])[0]
            op = build_operation(tag, path, method, spec)
            by_tag.setdefault(tag, []).append(op)
    for ops in by_tag.values():
        ops.sort(key=lambda o: o.tool_name)
    return by_tag


# ---------------------------------------------------------------------------
# Rendering.
# ---------------------------------------------------------------------------

HEADER = '''\
"""AUTO-GENERATED by scripts/generate_tools.py. Do not edit by hand.

Run `python scripts/generate_tools.py` to regenerate. Hand-edit the hints in
``scripts/generate_tools.py`` (TAG_HINTS / OPERATION_OVERRIDES) instead.

FACEIT Data API v4 - {tag} tools.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from ..client import request as _request


def register(mcp: FastMCP) -> None:
'''


def _fmt_param_range(param: Parameter) -> str:
    parts = []
    if param.minimum is not None:
        parts.append(f"min {param.minimum}")
    if param.maximum is not None:
        parts.append(f"max {param.maximum}")
    return f" ({', '.join(parts)})" if parts else ""


def render_docstring(op: Operation) -> str:
    lines: list[str] = []
    lines.append(op.summary or op.description or op.operation_id)
    if op.hint:
        lines.append("")
        lines.append(op.hint)
    lines.append("")
    lines.append(f"Endpoint: {op.method} {op.path}")
    if op.parameters:
        lines.append("")
        lines.append("Parameters:")
        for p in op.parameters:
            desc = p.description or ""
            if p.enum:
                enum_str = ", ".join(repr(e) for e in p.enum)
                desc = (desc + f" One of: {enum_str}.").strip()
            rng = _fmt_param_range(p)
            req = ", required" if p.required else ""
            lines.append(
                f"  - {p.py_name} ({p.location}, {p.py_type}{rng}{req}): {desc}".rstrip()
            )
    lines.append("")
    lines.append(f"Returns: {op.returns}")
    return "\n".join(lines)


def render_function(op: Operation) -> str:
    sig_params = ["*"]
    sorted_params = sorted(op.parameters, key=lambda p: 0 if p.required else 1)
    for p in sorted_params:
        if p.required:
            sig_params.append(f"{p.py_name}: {p.py_type}")
        else:
            default = p.default_literal if p.default_literal is not None else "None"
            sig_params.append(f"{p.py_name}: {p.py_type} = {default}")

    sig = ", ".join(sig_params) if len(sig_params) > 1 else ""

    path_params = [p for p in op.parameters if p.location == "path"]
    query_params = [p for p in op.parameters if p.location == "query"]

    path_dict = (
        "{"
        + ", ".join(f'"{p.swagger_name}": {p.py_name}' for p in path_params)
        + "}"
        if path_params
        else "None"
    )
    query_dict = (
        "{"
        + ", ".join(f'"{p.swagger_name}": {p.py_name}' for p in query_params)
        + "}"
        if query_params
        else "None"
    )

    description = render_docstring(op)

    lines = [
        f"    @mcp.tool(",
        f"        name={op.tool_name!r},",
        f"        description={description!r},",
        f"    )",
        f"    async def {op.operation_id}({sig}) -> Any:",
        f"        return await _request(",
        f"            {op.method!r},",
        f"            {op.path!r},",
        f"            path_params={path_dict},",
        f"            query={query_dict},",
        f"        )",
        "",
    ]
    return "\n".join(lines)


def render_module(tag: str, ops: list[Operation]) -> str:
    body_parts = [HEADER.format(tag=tag)]
    # Deduplicate python function names within a module by appending a suffix if
    # two operations share the same operationId.
    seen: dict[str, int] = {}
    for op in ops:
        base = op.operation_id
        count = seen.get(base, 0)
        if count:
            op.operation_id = f"{base}_{count}"
        seen[base] = count + 1
        body_parts.append(render_function(op))
    return "\n".join(body_parts).rstrip() + "\n"


INIT_HEADER = '''\
"""AUTO-GENERATED. FACEIT MCP tool registry."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

'''


def render_init(tag_modules: list[str]) -> str:
    lines = [INIT_HEADER]
    for mod in tag_modules:
        lines.append(f"from . import {mod} as _{mod}")
    lines.append("")
    lines.append("")
    lines.append("def register_all(mcp: FastMCP) -> None:")
    lines.append('    """Register every FACEIT tool with the given FastMCP instance."""')
    for mod in tag_modules:
        lines.append(f"    _{mod}.register(mcp)")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    if not SWAGGER_PATH.exists():
        raise SystemExit(
            f"swagger.json not found at {SWAGGER_PATH}. The spec is gitignored; "
            "place a copy at the repo root before running this generator."
        )

    by_tag = load_operations()
    TOOLS_DIR.mkdir(parents=True, exist_ok=True)

    tag_modules: list[str] = []
    total = 0
    for tag, ops in sorted(by_tag.items()):
        module_name = tag.lower().replace(" ", "_")
        tag_modules.append(module_name)
        out_path = TOOLS_DIR / f"{module_name}.py"
        out_path.write_text(render_module(tag, ops))
        total += len(ops)
        print(f"  wrote {out_path.relative_to(ROOT)} ({len(ops)} tool(s))")

    (TOOLS_DIR / "__init__.py").write_text(render_init(tag_modules))
    print(f"\nGenerated {total} tools across {len(tag_modules)} modules.")


if __name__ == "__main__":
    main()
