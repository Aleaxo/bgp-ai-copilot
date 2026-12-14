from mcp.server.fastmcp import FastMCP
from tools import BGPAgentTools

mcp = FastMCP("bgp-ai-copilot")
agent_tools = BGPAgentTools("config.yaml")


@mcp.tool()
def routeros_exec(mode: str, commands: list[str], create_backup: bool = True) -> dict:
    """Execute CLI commands on MikroTik RouterOS 7. Automatically creates a backup in write mode."""
    return agent_tools.routeros_exec(mode=mode, commands=commands, create_backup=create_backup)


@mcp.tool()
def frr_vtysh(mode: str, commands: list[str]) -> dict:
    """Run 'show' or 'configure' commands in FRRouting via vtysh on Linux VPS."""
    return agent_tools.frr_vtysh(mode=mode, commands=commands)


@mcp.tool()
def linux_exec(mode: str, command: str, timeout: int = 15) -> dict:
    """Execute bash commands on Linux VPS (sysctl, ufw, ndppd, iproute2)."""
    return agent_tools.linux_exec(mode=mode, command=command, timeout=timeout)


@mcp.tool()
def net_probe(
    node: str,
    probe_type: str,
    target: str = "",
    src_address: str = "",
    vrf: str = "",
    interface: str = "",
    bpf_filter: str = "",
    count: int = 4,
) -> dict:
    """Run safe network diagnostics: ping, route_check, or bounded tcpdump."""
    return agent_tools.net_probe(
        node=node,
        probe_type=probe_type,
        target=target,
        src_address=src_address,
        vrf=vrf,
        interface=interface,
        bpf_filter=bpf_filter,
        count=count,
    )


if __name__ == "__main__":
    mcp.run()
