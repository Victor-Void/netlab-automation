from labkit.labs import S1, ifname, ioname, lab


def test_interface_names_follow_the_device_not_the_cabling_order():
    assert ifname("viosl2", 0) == "Gi0/0"
    assert ifname("viosl2", 4) == "Gi1/0"      # IOSvL2 runs out of Gi0/x at four
    assert ioname("viosl2", 2) == "GigabitEthernet0/2"
    assert ifname("deb", 0) == "ens3"


def test_cabled_interfaces_are_collected_once_per_node():
    ifaces = S1.interfaces()
    assert ifaces["CORE1"] == [0, 1, 2, 3]
    assert ifaces["ACC1"] == [0, 1, 2]
    assert "PC1" in ifaces


def test_lab_lookup_accepts_slug_and_full_name():
    assert lab("s1") is lab("S1 Campus Core")
