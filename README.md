# BGP AI Copilot (MikroTik RouterOS 7 + Linux FRRouting)

An MCP (Model Context Protocol) toolset and knowledge base for AI agents to deploy, verify, and troubleshoot IPv6/IPv4 eBGP sessions over overlay tunnels (SIT/GRE/WireGuard) between **MikroTik RouterOS 7.25+** and **Linux (FRRouting 8.4+)**.

## Features
- **Safe Execution:** Splits `read` and `write` operations, creating automatic RouterOS backups before modifying state.
- **Non-Interactive FRR Wrapper:** Wraps `vtysh` commands with automatic `configure terminal` and `write memory`.
- **Bounded Network Probes:** Built-in `ping`, `route_check`, and timeout-guarded `tcpdump` so the LLM never hangs on infinite packet captures.
- **Battle-Tested Guardrails:** Encodes real-world RouterOS 7.25 quirks (VRF table caching, IPv4-mapped next-hop traps, TCP MD5 mismatches, and Linux `proxy_ndp`/`ndppd`).

## Quick Start
1. Clone the repository and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy `config.example.yaml` to `config.yaml` and fill in your SSH credentials (ensure `config.yaml` is in `.gitignore`).
3. Connect `src/server.py` as an MCP server in Cursor, Claude Desktop, or your Python agent loop, and load `prompts/system_prompt.md` as the system instructions.
