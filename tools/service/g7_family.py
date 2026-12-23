# SPDX-License-Identifier: GPL-2.0-only
"""Known native G7 Pro identities and their USB startup routes."""

# Only these products can follow the stock 100a bootstrap. ZZZ stays
# on the same USB instance. All three expose the same native features.
RECEIVER_PIDS = frozenset(('109c', '106b'))
NATIVE_PIDS = RECEIVER_PIDS | {'105e'}
NATIVE_PRODUCTS = frozenset(int(pid, 16) for pid in NATIVE_PIDS)
START_PIDS = NATIVE_PIDS | {'100a'}
