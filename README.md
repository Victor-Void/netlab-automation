# Lab automation — capture, rebuild and verify EVE-NG network labs

My [network labs](https://github.com/Victor-Void/eve-ng-networking-labs) list "desired results"
for each of 15 topologies — EtherChannel bundled, HSRP active/standby, OSPF FULL, trunks
carrying the right VLANs. Until now every one of those was checked by eye, by hand, in a
console, and the proof was a screenshot I never took.

This repo turns that into three commands: **capture** a lab into git, **apply** it back onto
blank devices, and **verify** it — plus an Ansible path that keeps the same intent converged.

## 60-second demo — no lab, no network, nothing to configure

```console
$ pip install -r requirements.txt
$ python -m labkit.check --lab s1 --replay
S1 Campus Core — 11 check(s)

  PASS  CORE1  cabling: 4 interface(s) up/up          GigabitEthernet0/0 unassigned YES unset up up
  PASS  CORE2  cabling: 4 interface(s) up/up          GigabitEthernet0/0 unassigned YES unset up up
  PASS  ACC1   cabling: 3 interface(s) up/up          GigabitEthernet0/0 unassigned YES unset up up
  PASS  ACC2   cabling: 2 interface(s) up/up          GigabitEthernet0/0 unassigned YES unset up up
  PASS  CORE1  EtherChannel bundled (SU) with LACP me Po1(SU) LACP Gi0/0(P) Gi0/1(P)
  PASS  CORE1  CORE1 is STP root for VLAN 10          This bridge is the root
  PASS  CORE1  HSRP active on VLAN 10/20/30           Vl10 10 110 P Active local 10.10.10.3 10.10.10
  PASS  CORE1  OSPF adjacency to CORE2 is FULL        2.2.2.2 1 FULL
  PASS  CORE2  HSRP standby on VLAN 10                Vl10 10 100 P Standby
  PASS  ACC1   trunks to both cores carry VLANs 10,20 Gi0/0 on 802.1q trunking 99 Gi0/1 on 802.1q tr
  PASS  ACC1   host port towards PC1 is access VLAN 1 VLAN0010 Desg FWD 4 128.3 P2p Edge

  11/11 PASS
```

That runs against recorded device output committed in `labkit/fixtures/`, so a reviewer can
exercise the whole verifier without an EVE-NG host. The rendered equivalent is
[`reports/s1-verify.md`](reports/s1-verify.md).

## The three commands

| Command | What it does | Why it exists |
|---|---|---|
| `python -m labkit.capture --lab s1 --hosts hosts.yaml` | `show run` from every Cisco node → `configs/s1/*.cfg`, volatile lines stripped | the lab is backed up in git, not in my memory |
| `python -m labkit.apply --lab s1 --hosts hosts.yaml --dry-run` | diffs git against the device | rebuild a lab, or see what drifted |
| `python -m labkit.check --lab s1 --hosts hosts.yaml` | runs the assertions, exits non-zero on failure | "desired results" become a test, not a claim |

Cisco nodes are reached over the EVE-NG console port (IOSv has no SSH server until you
configure it) or SSH, decided per host entry — see [`hosts.example.yaml`](hosts.example.yaml).

## Two kinds of check

**Cabling checks are data-driven.** The lab's node/cabling table already exists; from it the
tool generates "every cabled interface must be `up/up`" for all 14 cabled interfaces in S1. That catches
the boring 80% of breakage — a missed link, a wrong port, a port-channel member that never
bundled — with nobody writing a test per interface.

**Intent checks are one line of YAML**, kept next to the lab they describe
([`labkit/checks/s1.yaml`](labkit/checks/s1.yaml)):

```yaml
- node: CORE1
  why: EtherChannel bundled (SU) with LACP members in use (P)
  command: show etherchannel summary
  expect: "Po1\\(SU\\)\\s+LACP\\s+Gi0/0\\(P\\)\\s+Gi0/1\\(P\\)"
```

Run it and you get PASS/FAIL per line item with the matched evidence — the table above.

## The Ansible path

Same intent, declarative: [`ansible/host_vars/`](ansible/host_vars) holds the facts per switch,
[`ansible/templates/switch.j2`](ansible/templates/switch.j2) renders the whole config for both
roles, and `cisco.ios.ios_config` sends only what's missing.

```console
$ cd ansible
$ ansible-playbook playbooks/configure.yml --check --diff   # what would change
$ ansible-playbook playbooks/configure.yml                  # converge
CORE1: already converged
CORE2: already converged
ACC1: already converged
ACC2: already converged
```

Running it twice reporting `changed=0` **is** the idempotency proof, and `--check --diff` is the
drift detector: one template, four devices, intents differing only where the design differs
(`primary` vs `secondary`, `priority 110` vs `100`, DHCP on CORE1 only):

```
spanning-tree vlan 10,20,30 root primary
standby 10 ip 10.10.10.1
standby 10 priority 110
standby 10 preempt
standby 10 track 1 decrement 20
```

`playbooks/verify.yml` runs the same `labkit` assertions, so the CLI and the playbook can't
disagree.

## Why it is built this way

- **One source of truth.** Node names, kinds and cabling live in [`labkit/labs.py`](labkit/labs.py)
  and mirror the lab guide's tables; the check set and the template read from it, so adding a
  lab is one entry + one YAML file, not a new script.
- **A replay backend, not mocks.** `Session` has two implementations — netmiko and "read a file"
  — so the exact code path a reviewer runs in CI is the one that talks to hardware. No lab
  fixture is fake *code*, only fake *output*.
- **Assertions never duplicated.** The Ansible playbook calls the verifier instead of
  re-expressing the same expectations in a second language.
- **Evidence is generated.** `--report` writes the junction table into `reports/`, so a lab's
  proof is a file in git that CI regenerates, not a screenshot in a chat window.

## Honest scope

- The fixtures are **sample output shaped like the documented results, not captures from my
  EVE-NG box** — see [`labkit/fixtures/README.md`](labkit/fixtures/README.md). `labkit.capture`
  replaces them with real ones. One fixture line is deliberately `down`, and a test asserts a
  broken lab fails, because a verifier that can only pass proves nothing.
- **One lab (S1) is wired end-to-end** here. The other 14 follow the same three files; the labs
  repo remains the source for the topologies themselves.
- The live netmiko/Ansible paths are exercised in my lab; CI covers the replay path, the tests
  and the Ansible syntax check. Nothing here asserts packet-level behaviour — this checks
  *state*, not traffic.

## Repo map

```
labkit/            capture / apply / check, one Session per device (live or replayed)
  labs.py          node + cabling facts mirrored from the lab guide
  checks/s1.yaml   the desired results, as regex assertions
  fixtures/s1/     recorded sample output for the replay path
ansible/           inventory, host_vars per switch, one Jinja2 template, two playbooks
tests/             16 tests: replay pass/fail, missing recording, report shape, template render
reports/           generated verification report
.github/workflows  ruff + pytest + replay verification + Ansible syntax check
```

Related: [EVE-NG network & security labs](https://github.com/Victor-Void/eve-ng-networking-labs)
(15 labs, generated topologies) · [victor.incuforge.com](https://victor.incuforge.com/)

MIT licensed.
