# SPDX-License-Identifier: GPL-2.0-only
"""G7 Pro 2.4 GHz receiver identities. See docs/G7_PRO_VARIANTS.md.

The names are labels for PIDs, not proof of colour, silicon or firmware.
Only an exact, verified USB instance can be acquired. Neither generic HID
identities nor cable/8K products are part of the native receiver family.
"""
G7_NAMES = ('GameSir-G7 Pro', 'GameSir G7 Pro')
EDITIONS = {
    '109c': 'Standard',
    '105e': 'Zenless Zone Zero',
    '106b': 'Dragon’s Dogma 2',
    '0924': 'Sunset BLVD',
    '1004': 'White',
    '10bb': 'Amazon',
    '10a8': 'Wuchang Fallen Feathers',
    '0926': 'Ocean Breeze',
    '0931': 'BlackRed',
    '092f': 'BlackPink',
    '10e3': 'Gradient Silver',
    '1021': 'Gradient Pink',
    '090c': 'Gradient Gray',
    '10f7': 'Silver',
    '10fa': 'Blue',
    '10c1': 'Purple',
    '10c3': 'Orange',
    '0920': 'RuLong',
    '10df': 'Aimlabs',
    '10cc': 'MechaBreak',
}

# Only these products can follow the stock 100a bootstrap. A new receiver
# must start and return on its own identity, never inherit an existing lease.
RECEIVER_PIDS = frozenset(('109c', '106b'))
NATIVE_PIDS = frozenset(EDITIONS)
SAME_INSTANCE_PIDS = NATIVE_PIDS - RECEIVER_PIDS
EXPERIMENTAL_PIDS = SAME_INSTANCE_PIDS - {'105e', '0924'}
NATIVE_PRODUCTS = frozenset(int(pid, 16) for pid in NATIVE_PIDS)
START_PIDS = NATIVE_PIDS | {'100a'}


def matches_experimental_receiver(path, pid):
    """Read sysfs metadata only. Never infer a native USB route from VID alone.

    Return False for missing or changing metadata too. The manager separately
    verifies ownership/instance and the kernel rechecks before detaching xpad.
    """
    if pid not in EXPERIMENTAL_PIDS:
        return False

    def value(node, name):
        return int((node / name).read_text(encoding='ascii').strip(), 16)

    try:
        stamp = path.stat()
        if (value(path, 'idVendor') != 0x3537 or value(path, 'idProduct') != int(pid, 16)
                or value(path, 'bConfigurationValue') != 1
                or pid == '1004' and (path / 'product').read_text().rstrip('\n') not in G7_NAMES):
            return False
        interfaces = [path / f'{path.name}:1.{i}' for i in (0, 1)]
        if sorted(path.glob(path.name + ':*')) != interfaces:
            return False
        for index, interface in enumerate(interfaces):
            fields = ('bInterfaceNumber', 'bAlternateSetting', 'bInterfaceClass',
                      'bInterfaceSubClass', 'bInterfaceProtocol')
            if tuple(value(interface, name) for name in fields) != (index, 0, 0xff, 0x47, 0xd0):
                return False
            endpoints = sorted((value(ep, 'bEndpointAddress'), value(ep, 'bmAttributes'),
                                value(ep, 'wMaxPacketSize')) for ep in interface.glob('ep_*'))
            if endpoints != ([(2, 3, 64), (0x82, 3, 64)] if index == 0 else []):
                return False
        after = path.stat()
        return (stamp.st_dev, stamp.st_ino) == (after.st_dev, after.st_ino)
    except (OSError, ValueError):
        return False
