# faceit-mcp

An [MCP](https://modelcontextprotocol.io/) server that exposes the
[FACEIT Data API v4](https://docs.faceit.com/docs/data-api/data-api/) as a set
of strongly-typed, LLM-friendly tools. All 64 `GET` endpoints from the
official Swagger spec are generated into per-tag Python modules and
registered with [FastMCP](https://github.com/modelcontextprotocol/python-sdk).

Each tool has an enriched description with an explicit "use this when /
prefer that when" hint so an agent can pick the right tool among similarly
named siblings (e.g. `searchPlayers` vs `getPlayerFromLookup` vs
`getPlayer`, or lifetime vs per-match player stats).

## Requirements

- Python 3.10+ (tested on 3.11)
- A **server-side** FACEIT API key from
  [developers.faceit.com](https://developers.faceit.com) (My Apps → API Keys
  → Server-side).

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Configure

Export the API key, or place it in a `.env` file at the repo root:

```bash
cp .env.example .env
# then edit .env and set FACEIT_API_KEY=...
```

Environment variables:

| Variable | Required | Default | Description |
| -------- | -------- | ------- | ----------- |
| `FACEIT_API_KEY` | yes | — | Server-side API key (sent as `Authorization: Bearer ...`). |
| `FACEIT_API_BASE_URL` | no | `https://open.faceit.com/data/v4` | Override for testing / staging. |
| `FACEIT_API_TIMEOUT` | no | `30` | HTTP timeout in seconds. |

## Run

Stdio transport (the default for local MCP clients):

```bash
faceit-mcp
# or equivalently
python -m faceit_mcp
```

## Try it with the MCP Inspector

The [MCP Inspector](https://github.com/modelcontextprotocol/inspector) is a
browser UI for exploring and calling a live MCP server. The `mcp[cli]`
dependency installs a `mcp dev` helper that launches the Inspector and
wires it to this server over stdio in one command.

Prerequisites:

- Node.js 18+ on `PATH` (the Inspector runs via `npx`).
- [`uv`](https://docs.astral.sh/uv/) on `PATH` (used by `mcp dev` to spawn a
  throwaway env with the package installed).
- `FACEIT_API_KEY` available to the server process. The simplest route is
  a `.env` file at the repo root — it is auto-loaded by `config.py`:

  ```bash
  cp .env.example .env
  # then edit .env and set FACEIT_API_KEY=...
  ```

Launch (with the venv active, so that `mcp` resolves to the one installed
by `mcp[cli]`):

```bash
source .venv/bin/activate
mcp dev src/faceit_mcp/server.py:mcp --with-editable .
```

If you'd rather not activate the venv, call the binary directly:

```bash
./.venv/bin/mcp dev src/faceit_mcp/server.py:mcp --with-editable .
```

What happens:

- `uv` creates a temporary env and installs this project editable so
  `from faceit_mcp.tools import register_all` resolves.
- The `mcp` object in `src/faceit_mcp/server.py` is loaded.
- The Inspector web UI comes up at `http://localhost:6274/` (the proxy
  listens on `:6277`). `mcp dev` prints a URL containing a
  `MCP_PROXY_AUTH_TOKEN` query parameter — open that URL so the session
  authenticates automatically, or copy the token into the UI.
- Your browser is opened automatically. If not, paste the printed URL.

What to try in the UI:

1. Click **Connect** (it usually auto-connects).
2. Open the **Tools** tab; all 64 `faceit_*` tools should be listed with
   their enriched "Use this when / Prefer X when" descriptions.
3. Good end-to-end smoke sequence:
   - `faceit_getAllGames` (no params) — proves auth works.
   - `faceit_searchPlayers` with `nickname: "s1mple"` — grab a `player_id`.
   - `faceit_getPlayer` with that `player_id`.
   - `faceit_getPlayerLifetimeStats` with the same `player_id` and
     `game_id: "cs2"`.
   - `faceit_getPlayerRecentMatchStats` with the same ids and `limit: 5` —
     compare with the lifetime variant.

Stop the Inspector with `Ctrl+C` in the terminal that launched it.

Troubleshooting:

- **401 from a tool call:** `FACEIT_API_KEY` is missing or invalid. Check
  the `.env` file, or re-export the variable in the shell before running
  `mcp dev`.
- **`ImportError: attempted relative import with no known parent package`:**
  you're not on the current `server.py` (it uses absolute imports). Pull
  the latest changes, or run `pip install -e .` again.
- **`EADDRINUSE` on 6274/6277:** a previous Inspector is still bound.
  `pkill -f '@modelcontextprotocol/inspector'` or close the old process.

## Use it from Cursor

Add the server to `~/.cursor/mcp.json` (or the workspace-local
`.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "faceit": {
      "command": "/absolute/path/to/faceit-mcp/.venv/bin/faceit-mcp",
      "env": {
        "FACEIT_API_KEY": "YOUR_KEY_HERE"
      }
    }
  }
}
```

Or, if you prefer `uvx`:

```json
{
  "mcpServers": {
    "faceit": {
      "command": "uvx",
      "args": ["--from", "/absolute/path/to/faceit-mcp", "faceit-mcp"],
      "env": { "FACEIT_API_KEY": "YOUR_KEY_HERE" }
    }
  }
}
```

## Tool catalogue (64 tools across 13 tags)

| Tag | Count | Highlights |
| --- | --- | --- |
| Championships | 5 | `getChampionships`, `getChampionshipMatches`, `getChampionshipResults` |
| Games | 8 | `getAllGames`, `getGame`, `getQueuesByEntityFilters` |
| Hubs | 6 | `getHub`, `getHubMatches`, `getHubMembers` |
| Leaderboards | 7 | `getHubRanking`, `getHubSeasonRanking`, `getChampionshipGroupRanking` |
| Leagues | 3 | `getLeagueById`, `getLeagueSeason`, `getPlayerForLeagueSeason` |
| Matches | 2 | `getMatch`, `getMatchStats` |
| Matchmakings | 1 | `getMatchmaking` |
| Organizers | 6 | `getOrganizer`, `getOrganizerChampionships`, `getOrganizerTournaments` |
| Players | 9 | `getPlayer`, `getPlayerFromLookup`, `getPlayerLifetimeStats`, `getPlayerRecentMatchStats`, `getPlayerHistory` |
| Rankings | 2 | `getGlobalRanking`, `getPlayerRanking` |
| Search | 7 | `searchPlayers`, `searchTeams`, `searchChampionships`, ... |
| Teams | 3 | `getTeam`, `getTeamStats`, `getTeamTournaments` |
| Tournaments | 5 | `getTournament`, `getTournamentBrackets`, `getTournamentMatches` |

All tools are namespaced with a `faceit_` prefix when registered with
FastMCP, e.g. `faceit_getPlayer`. The two operations that shared the
`getPlayerStats` operationId in swagger are exposed as:

- `faceit_getPlayerLifetimeStats` — aggregated career stats (`GET
  /players/{player_id}/stats/{game_id}`).
- `faceit_getPlayerRecentMatchStats` — paginated per-match stats (`GET
  /players/{player_id}/games/{game_id}/stats`).

## Regenerating tools

The generated modules under `src/faceit_mcp/tools/` are committed and should
not be hand-edited. To refresh them from a new Swagger spec:

1. Drop an updated `swagger.json` at the repo root (it is gitignored).
2. Edit `scripts/generate_tools.py` if you want to tune `TAG_HINTS` or
   `OPERATION_OVERRIDES` (that's how you improve tool descriptions).
3. Run:

   ```bash
   python scripts/generate_tools.py
   ```

4. Commit the regenerated files in `src/faceit_mcp/tools/`.

From Cursor you can also run the `/regenerate-tools` slash command defined
in `.cursor/commands/regenerate-tools.md`.

## Project layout

```
faceit-mcp/
├── pyproject.toml
├── swagger.json                       # gitignored; build-time input only
├── scripts/generate_tools.py          # swagger.json -> tool modules
├── src/faceit_mcp/
│   ├── server.py                      # FastMCP app + stdio entrypoint
│   ├── client.py                      # httpx async client + auth + errors
│   ├── config.py                      # env-based settings
│   ├── errors.py                      # FaceitAPIError
│   └── tools/                         # GENERATED; committed
│       └── <one module per swagger tag>.py
├── AGENTS.md
└── .cursor/commands/regenerate-tools.md
```

## License

The wrapper code in this repository is available under the terms in
[LICENSE](./LICENSE). The FACEIT Data API, its Swagger specification and its
responses are the property of FACEIT LTD.
