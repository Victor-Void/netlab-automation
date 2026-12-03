"""Lab facts: nodes, kinds and cabling for the labs this repo drives.

Mirrors the node/cabling tables in the lab guides (github.com/Victor-Void/
eve-ng-networking-labs). One lab is wired up here end-to-end — adding another is
a `LABS` entry, a `checks/<slug>.yaml` and a directory under `fixtures/`.
"""

from __future__ import annotations

from dataclasses import dataclass

CISCO = {"vios", "viosl2"}


@dataclass(frozen=True)
class Lab:
    slug: str
    name: str
    nodes: tuple          # (name, kind) pairs
    links: tuple          # ((node, ifindex), (node, ifindex))

    @property
    def kinds(self) -> dict[str, str]:
        return {n: k for n, k in self.nodes}

    def interfaces(self) -> dict[str, list[int]]:
        """node -> cabled interface indices, in cabling order."""
        out: dict[str, list[int]] = {}
        for a, b in self.links:
            for node, idx in (a, b):
                out.setdefault(node, [])
                if idx not in out[node]:
                    out[node].append(idx)
        return out


S1 = Lab(
    slug="s1",
    name="S1 Campus Core",
    nodes=(("CORE1", "viosl2"), ("CORE2", "viosl2"), ("ACC1", "viosl2"),
           ("ACC2", "viosl2"), ("PC1", "deb")),
    links=((("CORE1", 0), ("CORE2", 0)),
           (("CORE1", 1), ("CORE2", 1)),
           (("CORE1", 2), ("ACC1", 0)),
           (("CORE1", 3), ("ACC2", 0)),
           (("CORE2", 2), ("ACC1", 1)),
           (("CORE2", 3), ("ACC2", 1)),
           (("ACC1", 2), ("PC1", 0))),
)

LABS = {lab.slug: lab for lab in (S1,)}


def lab(name_or_slug: str) -> Lab:
    key = name_or_slug.strip().lower()
    if key in LABS:
        return LABS[key]
    for candidate in LABS.values():
        if candidate.name.lower() == key:
            return candidate
    raise SystemExit("unknown lab %r — this repo wires up: %s"
                     % (name_or_slug, ", ".join(LABS)))


def ifname(kind: str, idx: int) -> str:
    """Cabled interface index -> the name the device shows. Mirrors EVE-NG."""
    if kind in CISCO:
        return "Gi0/%d" % idx if idx < 4 or kind == "vios" else "Gi1/%d" % (idx - 4)
    return "ens%d" % (3 + idx)


def ioname(kind: str, idx: int) -> str:
    """Same interface, spelled the way `show` prints it (IOS never abbreviates)."""
    return "GigabitEthernet" + ifname(kind, idx)[2:] if kind in CISCO else ifname(kind, idx)
