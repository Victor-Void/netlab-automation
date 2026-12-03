"""Rendering the switch template offline must produce the guide's config."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

ANSIBLE = Path(__file__).resolve().parents[1] / "ansible"
ENV = Environment(loader=FileSystemLoader(ANSIBLE / "templates"),
                  undefined=StrictUndefined, trim_blocks=True,
                  keep_trailing_newline=True)
HOST_VARS = sorted((ANSIBLE / "host_vars").glob("*.yml"))


@pytest.mark.parametrize("path", HOST_VARS, ids=lambda p: p.stem)
def test_renders_and_matches_its_own_vars(path):
    variables = yaml.safe_load(path.read_text())
    assert variables["hostname"] == path.stem, "hostname must match the file name"
    out = ENV.get_template("switch.j2").render(**variables)
    assert out.startswith("hostname %s\n" % path.stem)


def rendered(node: str) -> str:
    path = ANSIBLE / "host_vars" / ("%s.yml" % node)
    return ENV.get_template("switch.j2").render(**yaml.safe_load(path.read_text()))


def test_core_gets_lacp_trunks_hsrp_ospf_and_dhcp():
    out = rendered("CORE1")
    for line in ["channel-group 1 mode active",
                 "switchport trunk allowed vlan 10,20,30,99",
                 "spanning-tree vlan 10,20,30 root primary",
                 "standby 10 track 1 decrement 20",
                 "router-id 1.1.1.1",
                 "ip dhcp pool VLAN10"]:
        assert line in out


def test_standby_core_differs_only_where_intent_says_so():
    out = rendered("CORE2")
    assert "root secondary" in out
    assert "priority 100" in out
    assert "ip dhcp pool" not in out          # DHCP lives on CORE1 only


def test_access_switch_has_no_l3_or_hsrp():
    out = rendered("ACC1")
    assert "spanning-tree portfast" in out
    assert "switchport access vlan 10" in out
    assert "ip routing" not in out and "standby" not in out
