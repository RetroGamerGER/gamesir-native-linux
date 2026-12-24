# SPDX-License-Identifier: GPL-2.0-only
"""Known native G7 Pro identities and their USB startup routes."""

# Only these products can follow the stock 100a bootstrap.
RECEIVER_PIDS = frozenset(('109c', '106b'))
# ZZZ and Sunset BLVD start and return on their own USB identity.
# They are never a replacement target for another product's lease.
SAME_INSTANCE_PIDS = frozenset(('105e', '0924'))
NATIVE_PIDS = RECEIVER_PIDS | SAME_INSTANCE_PIDS
NATIVE_PRODUCTS = frozenset(int(pid, 16) for pid in NATIVE_PIDS)
START_PIDS = NATIVE_PIDS | {'100a'}
