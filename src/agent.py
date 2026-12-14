import argparse
import json
import os
import sys
from openai import OpenAI
from tools import BGPAgentTools, load_config

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "routeros_exec",
            "description": "Execute CLI commands on MikroTik RouterOS 7. Automatically creates a backup in write mode.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["read", "write"]},
                    "commands": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Full RouterOS 7 command paths, e.g. /ipv6/route/print where routing-table=vds2-v6",
                    },
                    "create_backup": {"type": "boolean", "default": True},
                },
                "required": ["mode", "commands"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "frr_vtysh",
            "description": "Run 'show' or 'configure' commands in FRRouting via vtysh on Linux VPS.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["show", "configure"]},
                    "commands": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["mode", "commands"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "linux_exec",
            "description": "Execute bash commands on Linux VPS (sysctl, ufw, ndppd, iproute2).",
            "parameters": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["read", "write"]},
                    "command": {"type": "string"},
                    "timeout": {"type": "integer", "default": 15},
                },
                "required": ["mode", "command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "net_probe",
            "description": "Run safe network diagnostics: ping, route_check, or bounded tcpdump.",
            "parameters": {
                "type": "object",
                "properties": {
                    "node": {"type": "string", "enum": ["mikrotik", "linux"]},
                    "probe_type": {"type": "string", "enum": ["ping", "tcpdump", "route_check"]},
                    "target": {"type": "string"},
                    "src_address": {"type": "string"},
                    "vrf": {"type": "string"},
                    "interface": {"type": "string"},
                    "bpf_filter": {"type": "string"},
                    "count": {"type": "integer", "default": 4},
                },
                "required": ["node", "probe_type"],
            },
        },
    },
]


def load_system_prompt(path: str = "prompts/system_prompt.md") -> str:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    return "You are an autonomous network engineering agent for MikroTik RouterOS 7 and Linux FRR."


def run_agent(task: str, config_path: str = "config.yaml", dry_run: bool = False):
    cfg = load_config(config_path)
    llm_cfg = cfg.get("llm", {})

    client = OpenAI(
        base_url=llm_cfg.get("base_url", "https://openai.com"),
        api_key=llm_cfg.get("api_key", os.getenv("OPENAI_API_KEY")),
    )
    model = llm_cfg.get("model", "gpt-4o")
    max_steps = llm_cfg.get("max_steps", 15)

    agent_tools = BGPAgentTools(config_path)
    tool_map = {
        "routeros_exec": agent_tools.routeros_exec,
        "frr_vtysh": agent_tools.frr_vtysh,
        "linux_exec": agent_tools.linux_exec,
        "net_probe": agent_tools.net_probe,
    }

    messages = [
        {"role": "system", "content": load_system_prompt()},
        {"role": "user", "content": task},
    ]

    print(f"[*] Starting BGP AI Agent (model: {model}, dry_run: {dry_run})")
    print(f"[*] Task: {task}\n" + "-" * 60)

    for step in range(1, max_steps + 1):
        print(f"\n[Step {step}/{max_steps}] Thinking...")
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOLS_SCHEMA,
            tool_choice="auto",
        )

        msg = response.choices[0].message
        messages.append(msg)

        if msg.content:
            print(f"[Agent]: {msg.content}")

        if not msg.tool_calls:
            print("\n[+] Task completed.")
            break

        for tc in msg.tool_calls:
            fn_name = tc.function.name
            fn_args = json.loads(tc.function.arguments)
            print(f"  -> Tool Call: {fn_name}({json.dumps(fn_args, ensure_ascii=False)})")

            if dry_run and fn_args.get("mode") in ("write", "configure"):
                result = {"status": "dry_run_blocked", "message": "Write operation skipped in dry-run mode."}
            else:
                fn = tool_map.get(fn_name)
                result = fn(**fn_args) if fn else {"error": f"Unknown tool {fn_name}"}

            result_str = json.dumps(result, ensure_ascii=False)
            preview = result_str[:300] + "..." if len(result_str) > 300 else result_str
            print(f"  <- Result: {preview}")

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result_str,
                }
            )
    else:
        print("\n[!] Reached max_steps limit without final completion.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Autonomous BGP AI Agent for MikroTik & FRR")
    parser.add_argument("task", help="Task description in natural language")
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml")
    parser.add_argument("--dry-run", action="store_true", help="Block write/configure commands for safe testing")
    args = parser.parse_args()

    run_agent(task=args.task, config_path=args.config, dry_run=args.dry_run)
