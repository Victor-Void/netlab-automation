"""Push configs/<lab>/<node>.cfg into a running (blank) lab.

    python3 -m labkit.apply --lab s1 --hosts hosts.yaml --dry-run   # diff only
    python3 -m labkit.apply --lab s1 --hosts hosts.yaml             # apply + save

Typical loop: import the .unl topology from the labs repo (nodes wired, nothing
configured), start it, then run this. The lab is configured in one command
instead of 12 steps of copy-paste per device.
"""

from __future__ import annotations

import argparse
import difflib
import os
import sys
from pathlib import Path

from .capture import clean, config_path
from .conn import Session, load_hosts
from .labs import CISCO, lab


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Apply configs/ to a running lab.")
    ap.add_argument("--lab", required=True)
    ap.add_argument("--hosts", required=True, help="hosts.yaml: node -> address")
    ap.add_argument("--dry-run", action="store_true",
                    help="show the diff against the device, change nothing")
    ap.add_argument("--only", default="", help="comma-separated node names")
    ap.add_argument("--user", default=os.environ.get("LABKIT_USER", ""))
    ap.add_argument("--password", default=os.environ.get("LABKIT_PASS", ""))
    args = ap.parse_args(argv)

    lab_data = lab(args.lab)
    only = [s.strip().upper() for s in args.only.split(",") if s.strip()]
    hosts = load_hosts(Path(args.hosts), lab_data.kinds)

    rc = 0
    for node, host in hosts.items():
        if lab_data.kinds[node] not in CISCO or (only and node.upper() not in only):
            continue
        path = config_path(lab_data.slug, node)
        if not path.exists():
            print("  %-8s SKIP — no %s (run labkit.capture first)" % (node, path.name))
            rc = 1
            continue
        wanted = path.read_text(encoding="utf-8")
        with Session(host, user=args.user, password=args.password) as s:
            if args.dry_run:
                current = clean(s.show("show running-config")).splitlines()
                diff = list(difflib.unified_diff(
                    current, wanted.splitlines(), "on-device", path.name, n=1, lineterm=""))
                print("  %-8s %d diff line(s)%s"
                      % (node, len(diff), "" if diff else " — already in sync"))
                for line in diff[:40]:
                    print("      " + line)
                continue
            out = s.config(wanted)
            failed = [ln for ln in out.splitlines()
                      if ln.startswith("% ") or "Invalid input" in ln]
            s.conn.save_config()
        print("  %-8s applied %d lines%s" % (node, wanted.count("\n"),
                                            " — %d error(s)" % len(failed) if failed else ""))
        for ln in failed:
            print("      " + ln)
        rc = rc or (1 if failed else 0)
    return rc


if __name__ == "__main__":
    sys.exit(main())
