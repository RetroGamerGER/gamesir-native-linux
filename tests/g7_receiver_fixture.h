/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef G7_RECEIVER_FIXTURE_H
#define G7_RECEIVER_FIXTURE_H

/* Independent expected set, not expanded from the kernel allowlist. */
#define TEST_NEW_PIDS 0x1004, 0x10bb, 0x10a8, 0x0926, 0x0931, 0x092f, 0x10e3, 0x1021, \
		      0x090c, 0x10f7, 0x10fa, 0x10c1, 0x10c3, 0x0920, 0x10df, 0x10cc
#define TEST_SAME_PIDS 0x105e, 0x0924, TEST_NEW_PIDS
#define TEST_NATIVE_PIDS 0x109c, 0x106b, TEST_SAME_PIDS

static inline int test_expected_native(unsigned int pid)
{
	const unsigned int pids[] = {TEST_NATIVE_PIDS};

	_Static_assert(sizeof(pids) / sizeof(*pids) == 20, "receiver count");
	for (unsigned int i = 0; i < sizeof(pids) / sizeof(*pids); i++)
		if (pids[i] == pid)
			return 1;
	return 0;
}
#endif
