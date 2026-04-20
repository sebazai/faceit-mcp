# /regenerate-tools

Regenerate the FACEIT MCP tool modules from `swagger.json` and verify the
server still assembles.

When this command is invoked, do the following in order:

1. Fetch the latest `swagger.json` from the FACEIT Data API and save it to
   the repo root (it is gitignored by design):

   ```bash
   curl -fsSL https://open.faceit.com/data/v4/docs/swagger.json -o swagger.json
   ```

   If the download fails, stop and report the error to the user.
2. If the user asked for description improvements or renames, edit
   `scripts/generate_tools.py` — specifically `TAG_HINTS` for disambiguation
   hints and `OPERATION_OVERRIDES` for renames. Never hand-edit files under
   `src/faceit_mcp/tools/`.
3. Run the generator:

   ```bash
   python scripts/generate_tools.py
   ```

   Expect output ending with `Generated 64 tools across 13 modules.` If the
   count changes, mention it explicitly to the user.
4. Run the smoke test:

   ```bash
   FACEIT_API_KEY=placeholder python -c "
   import asyncio
   from faceit_mcp.server import mcp
   tools = asyncio.run(mcp.list_tools())
   print(len(tools))
   "
   ```

   The output must be `64` (or the new expected count).
5. Summarise the diff under `src/faceit_mcp/tools/` — which tool
   descriptions changed and why. Do not commit unless the user asked you
   to.
