# Recorded sample output

These files are the *shape* of what each command returns on a correctly built S1
lab — VLAN 0010 rooted at CORE1, Po1(SU) with both LACP members bundled, HSRP
active/standby, full OSPF adjacency, trunks carrying 10,20,30,99.

They exist so `python3 -m labkit.check --lab s1 --replay` and CI can prove the
verifier works **without an EVE-NG host**. They are samples, not captures from my
lab — run `python3 -m labkit.capture --lab s1 --hosts hosts.yaml` against your own
build to replace them with real output.

One line of the ACC2 brief is deliberately `down`: the tool should report what it
sees, so a fixture set that can only ever pass proves nothing.
