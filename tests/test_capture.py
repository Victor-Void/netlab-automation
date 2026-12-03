from labkit.capture import clean


def test_capture_strips_boot_varying_lines():
    raw = ("Building configuration...\r\n\r\nCurrent configuration : 1543 bytes\r\n"
           "!\r\n! Last configuration change at 10:22:31 UTC Tue Dec 2 2026\r\n"
           "hostname CORE1\r\n!\r\nend\r\n")
    assert clean(raw) == "!\nhostname CORE1\n!\n"
