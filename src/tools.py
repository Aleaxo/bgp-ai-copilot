import time
import paramiko
import yaml


def load_config(path: str = "config.yaml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


class SSHRunner:
    def __init__(self, host: str, port: int, username: str, password: str = None, key_path: str = None):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.key_path = key_path

    def run(self, command: str, timeout: int = 15) -> dict:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            connect_kwargs = {
                "hostname": self.host,
                "port": self.port,
                "username": self.username,
                "timeout": timeout,
            }
            if self.key_path:
                connect_kwargs["key_filename"] = self.key_path
            elif self.password:
                connect_kwargs["password"] = self.password

            client.connect(**connect_kwargs)
            _, stdout, stderr = client.exec_command(command, timeout=timeout)
            out = stdout.read().decode("utf-8", errors="replace").strip()
            err = stderr.read().decode("utf-8", errors="replace").strip()
            exit_code = stdout.channel.recv_exit_status()
            return {"exit_code": exit_code, "stdout": out, "stderr": err}
        except Exception as e:
            return {"exit_code": -1, "stdout": "", "stderr": str(e)}
        finally:
            client.close()


class BGPAgentTools:
    def __init__(self, config_path: str = "config.yaml"):
        cfg = load_config(config_path)
        mt = cfg["mikrotik"]
        lx = cfg["linux_vps"]

        # +cet512w disables colors and line wrapping in RouterOS CLI
        self.mt_ssh = SSHRunner(
            host=mt["host"],
            port=mt.get("port", 22),
            username=f"{mt['username']}+cet512w",
            password=mt.get("password"),
            key_path=mt.get("key_path"),
        )
        self.lx_ssh = SSHRunner(
            host=lx["host"],
            port=lx.get("port", 22),
            username=lx["username"],
            password=lx.get("password"),
            key_path=lx.get("key_path"),
        )

    def routeros_exec(self, mode: str, commands: list[str], create_backup: bool = True) -> dict:
        if mode not in ("read", "write"):
            return {"error": "mode must be 'read' or 'write'"}

        results = []
        if mode == "write" and create_backup:
            ts = int(time.time())
            bk = self.mt_ssh.run(f"/system/backup/save name=agent-pre-{ts}")
            results.append({"step": "backup", "result": bk})

        for cmd in commands:
            res = self.mt_ssh.run(cmd)
            results.append({"command": cmd, "result": res})
            if "failure:" in res["stdout"].lower() or "bad command" in res["stdout"].lower():
                break

        return {"node": "mikrotik", "mode": mode, "results": results}

    def frr_vtysh(self, mode: str, commands: list[str]) -> dict:
        if mode == "show":
            cmd_str = " ".join([f'-c "{c}"' for c in commands])
            return self.lx_ssh.run(f"vtysh {cmd_str}")

        if mode == "configure":
            full_cmds = ["configure terminal"] + commands + ["end", "write memory"]
            cmd_str = " ".join([f'-c "{c}"' for c in full_cmds])
            return self.lx_ssh.run(f"vtysh {cmd_str}")

        return {"error": "mode must be 'show' or 'configure'"}

    def linux_exec(self, mode: str, command: str, timeout: int = 15) -> dict:
        if mode not in ("read", "write"):
            return {"error": "mode must be 'read' or 'write'"}
        return self.lx_ssh.run(command, timeout=timeout)

    def net_probe(
        self,
        node: str,
        probe_type: str,
        target: str = "",
        src_address: str = "",
        vrf: str = "",
        interface: str = "",
        bpf_filter: str = "",
        count: int = 4,
    ) -> dict:
        if node == "mikrotik":
            if probe_type == "ping":
                cmd = f"/ping {target} count={count}"
                if vrf:
                    cmd += f" vrf={vrf}"
                if src_address:
                    cmd += f" src-address={src_address}"
                return self.mt_ssh.run(cmd)
            if probe_type == "route_check":
                cmd = f"/routing/route/print detail where dst-address={target}"
                if vrf:
                    cmd += f" and routing-table={vrf}"
                return self.mt_ssh.run(cmd)

        if node == "linux":
            if probe_type == "ping":
                cmd = f"ping -c {count} {target}"
                if interface:
                    cmd += f" -I {interface}"
                return self.lx_ssh.run(cmd)
            if probe_type == "route_check":
                return self.lx_ssh.run(f"ip -6 route get {target}")
            if probe_type == "tcpdump":
                iface = interface or "any"
                flt = bpf_filter or "port 179"
                cmd = f"timeout 8 tcpdump -i {iface} -c {count} -n {flt}"
                return self.lx_ssh.run(cmd, timeout=12)

        return {"error": f"Unsupported probe {probe_type} on {node}"}
