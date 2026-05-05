## Formula 1 MCP Backend (FastF1)

This project is a local [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server that exposes tools to retrieve Formula 1 session data via [FastF1](https://docs.fastf1.dev/api_reference/index.html).

It is intended to be run locally and used by an MCP-capable client such as Claude.

### What the server provides

MCP server name: `formula1`

The server registers two tools:

1. `get_laps_by_driver(driver_name, session_type, year, gp)`
   - Downloads the requested event session (qualifying, race, or sprint) using FastF1.
   - Filters laps for the given driver.
   - Returns the driver-specific laps as HTML (`session.laps.pick_drivers(...).to_html()`).

   Parameters:
   - `driver_name`: Driver three-letter abbreviation (e.g. `HAM`, `VER`, `LEC`)
   - `session_type`: One of `Q`, `R`, `Sprint`
   - `year`: Championship year (int)
   - `gp`: Grand Prix identifier (event name/location like `Monaco` or a round number)

2. `get_telemetry_by_driver_and_lap(driver_name, lap_number, session_type, year, gp)`
   - Downloads the requested event session using FastF1.
   - Locates the specified `lap_number` for the driver.
   - Returns an LLM-friendly telemetry payload as a JSON object with:
     - `metadata` (event/session/driver/lap context)
     - `channels` (time/distance/speed/control arrays suitable for reasoning/plotting)
     - `summary` (compact metrics like min/max/mean speed)
     - `notes` (caveats about available channels)

   Parameters:
   - `driver_name`: Driver three-letter abbreviation (e.g. `HAM`, `VER`, `LEC`) or driver number
   - `lap_number`: Lap number to retrieve telemetry for (int)
   - `session_type`: One of `Q`, `R`, `Sprint`
   - `year`: Championship year (int)
   - `gp`: Grand Prix identifier (event name/location like `Silverstone` or a round number)

### Project structure

- `main.py`: MCP server entrypoint (defines the MCP tools via `FastMCP` and runs `mcp.run()`).
- `f1/src.py`: FastF1 helper logic:
  - enables FastF1 caching automatically (cache directory: `f1_cache/`)
  - downloads and loads sessions
  - filters laps by driver
  - extracts/structures telemetry for a specific driver + lap

### Setup (uv + Python)

Requirements:
- Python `>= 3.13` (see `.python-version`)
- [`uv`](https://docs.astral.sh/uv/) for dependency management

1. Install dependencies:
   - `uv sync`
2. Run the MCP server:
   - `uv run python main.py`

The server prints `starting mcp server` when launched.

### Using it with Claude (local MCP)

Follow the official guide to connect local MCP servers:
 - [Connect to local MCP servers (Claude Desktop guide)](https://modelcontextprotocol.io/docs/develop/connect-local-servers)

Example `claude_desktop_config.json` entry (Windows):

```json
{
  "mcpServers": {
    "formula1": {
      "command": "uv",
      "args": ["run", "python", "main.py"]
    }
  }
}
```

After updating the config, restart Claude Desktop so it loads the MCP server.

### Notes

- FastF1 caching is enabled automatically and stores data in `f1_cache/` (ignored by git via `.gitignore`).
- The telemetry payload may omit some channels depending on availability in the underlying FastF1 data.

### References

- MCP local servers: [https://modelcontextprotocol.io/docs/develop/connect-local-servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers)
- FastF1 API reference: [https://docs.fastf1.dev/api_reference/index.html](https://docs.fastf1.dev/api_reference/index.html)
