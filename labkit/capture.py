"""Pull `show run` from a running lab into configs/<lab>/<node>.cfg.

    python3 -m labkit.capture --lab s1 --hosts hosts.yaml
    python3 -m labkit.capture --lab s1 --hosts hosts.yaml --status

The files it writes are what `labkit.apply` pushes back, so capture once, then
rebuild the lab from git whenever you want it.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from .conn import Session, load_hosts
from .labs import CISCO, lab

CONFIGS = Path(__file__).resolve().parents[1] / "configs"

# volatile lines — they change every boot and would create diff noise forever
NOISE = re.compile(r"^(Building configuration|Current configuration|"
                   r"! Last configuration change|! NVRAM config last updated|"
                   r"! No configuration change|end$)")


def clean(text: str) -> str:
    lines = [ln.rstrip() for ln in text.replace("\r", "").split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    body = [ln for ln in lines if not NOISE.match(ln.strip())]
    return "\n".join(body).strip("\n") + "\n"


def config_path(slug: str, node: str) -> Path:
    return CONFIGS / slug / ("%s.cfg" % node)


def coverage(slug: str) -> list[tuple[str, bool]]:
    lab_data = lab(slug)
    return [(n, config_path(lab_data.slug, n).exists())
            for n, k in lab_data.nodes if k in CISCO]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Capture device configs into configs/.")
    ap.add_argument("--lab", required=True)
    ap.add_argument("--hosts", help="hosts.yaml (omit with --status)")
    ap.add_argument("--status", action="store_true", help="report coverage, capture nothing")
    ap.add_argument("--user", default=os.environ.get("LABKIT_USER", ""))
    ap.add_argument("--password", default=os.environ.get("LABKIT_PASS", ""))
    args = ap.parse_args(argv)

    lab_data = lab(args.lab)

    if args.status:
        rows = coverage(lab_data.slug)
        for node, have in rows:
            print("  %-8s %s" % (node, "config committed" if have else "no config yet"))
        print("\n  %d/%d nodes captured" % (sum(h for _, h in rows), len(rows)))
        return 0

    if not args.hosts:
        raise SystemExit("--hosts is required (or use --status)")
    hosts = load_hosts(Path(args.hosts), lab_data.kinds)
    for node, host in hosts.items():
        if lab_data.kinds[node] not in CISCO:
            continue
        with Session(host, user=args.user, password=args.password) as s:
            text = clean(s.show("show running-config"))
        path = config_path(lab_data.slug, node)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print("  %-8s -> %s (%d lines)"
              % (node, path.relative_to(CONFIGS.parent), text.count("\n")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
