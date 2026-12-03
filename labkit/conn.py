"""Device sessions for the labs — live (telnet console / SSH) or replayed.

Two backends behind one tiny interface so the same verify code runs in three
places: against your EVE-NG box, against recorded output in CI, and in the
5-minute demo a reviewer runs without any lab at all.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"

DEVICE_TYPE = {"vios": "cisco_ios", "viosl2": "cisco_ios",
               "deb": "linux", "kal": "linux", "pa": "paloalto"}


class FixtureMissing(RuntimeError):
    """--replay asked for a command with no recorded output."""


@dataclass(frozen=True)
class Host:
    node: str
    address: str
    port: int | None
    device_type: str


def parse_host(node: str, kind: str, spec) -> Host:
    """hosts.yaml entry -> Host. A bare 'ip:port' is enough for an IOSv console."""
    dt = DEVICE_TYPE.get(kind, "cisco_ios")
    if isinstance(spec, dict):
        port = spec.get("port")
        return Host(node, spec["host"], int(port) if port else None,
                    spec.get("device_type") or dt)
    address, _, port = str(spec).partition(":")
    if port:
        # EVE-NG console ports have no SSH server behind them — telnet it is.
        dt = "cisco_ios_telnet" if dt == "cisco_ios" else dt
        return Host(node, address, int(port), dt)
    return Host(node, address, None, dt)


def load_hosts(path: Path, lab_nodes: dict[str, str]) -> dict[str, Host]:
    try:
        import yaml
    except ImportError:  # pragma: no cover - pyyaml is in requirements.txt
        raise SystemExit("pyyaml missing: pip install -r requirements.txt") from None
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    hosts = {}
    for node, spec in raw.items():
        if node not in lab_nodes:
            raise SystemExit("hosts file names %r, which is not in this lab (%s)"
                             % (node, ", ".join(lab_nodes)))
        hosts[node] = parse_host(node, lab_nodes[node], spec)
    return hosts


def _strip_command_echo(cmd: str, out: str) -> str:
    """Replayed files store `show` output only; live consoles echo the command."""
    lines = out.replace("\r", "").split("\n")
    while lines and (not lines[0].strip() or lines[0].strip() == cmd.strip()):
        lines.pop(0)
    return "\n".join(lines)


class Session:
    """A device you can send `show` and config to, live or replayed."""

    def __init__(self, host: Host, replay: Path | None = None,
                 user: str = "", password: str = ""):
        self.host = host
        self.replay = replay
        self.user = user
        self.password = password
        self._conn = None

    # ---- lifecycle
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        if self._conn is not None:
            self._conn.disconnect()
            self._conn = None

    @property
    def conn(self):
        if self._conn is None:
            if self.replay is not None:
                raise RuntimeError("replay session has no connection")
            try:
                from netmiko import ConnectHandler
            except ImportError:  # pragma: no cover
                raise SystemExit("netmiko missing: pip install -r requirements.txt") from None
            params = dict(device_type=self.host.device_type, host=self.host.address,
                          port=self.host.port or 22, fast_cli=False,
                          global_delay_factor=0.2)
            if self.user:
                params["username"] = self.user
            if self.password:
                params["password"] = self.password
            self._conn = ConnectHandler(**params)
            if self.host.device_type.startswith("cisco"):
                self._conn.send_command("terminal length 0")
        return self._conn

    # ---- I/O
    def show(self, cmd: str) -> str:
        if self.replay is not None:
            name = re.sub(r"[^a-z0-9]+", "-", cmd.strip().lower()).strip("-") + ".txt"
            path = Path(self.replay) / self.host.node / name
            if not path.exists():
                raise FixtureMissing("%s: no recorded output for %r (expected %s)"
                                     % (self.host.node, cmd, path.name))
            return path.read_text(encoding="utf-8")
        return _strip_command_echo(cmd, self.conn.send_command(cmd, read_timeout=60))

    def config(self, text: str) -> str:
        lines = [ln.rstrip() for ln in text.splitlines()]
        if self.replay is not None:
            return "(replay: %d lines not applied)" % len(lines)
        return self.conn.send_config_set(lines, cmd_verify=False)
