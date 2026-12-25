/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * MT6895 TIA and MT6363/MT6368 calibration, adapted from MediaTek's
 * board_temp.c and pmic_temp.c, Copyright (c) 2020-2021 MediaTek Inc.
 * The 21641 accessory divider uses the realme_temp.c 1.8 V reference.
 */
#ifndef _RMX3560_TEMP_MATH_H
#define _RMX3560_TEMP_MATH_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdint.h>
typedef uint16_t u16;
typedef uint32_t u32;
typedef uint64_t u64;
typedef int64_t s64;
#endif

struct rmx_calibration {
	int half_degrees;
	u16 vts[4];
};

/* Descending ohms, temperature in millidegrees. Validate once at probe. */
static int rmx_check_table(const int *table, int count)
{
	int i;

	if (count != 166 || table[0] != -40000)
		return -EINVAL;
	for (i = 0; i < count; i++) {
		if (table[i * 2] != i * 1000 - 40000 || table[i * 2 + 1] <= 0)
			return -EINVAL;
		if (i && table[i * 2 - 1] <= table[i * 2 + 1])
			return -EINVAL;
	}
	return 0;
}

static int rmx_lookup(const int *table, int count, u64 ohms, int accessory)
{
	int i, cold, hot, hi, lo;
	s64 weighted;

	for (i = 0; i < count; i++)
		if (ohms >= (u64)table[2 * i + 1])
			break;
	if (!i)
		return table[0];
	if (i == count)
		return table[2 * (count - 1)];

	cold = table[2 * i - 2];
	hi = table[2 * i - 1];
	hot = table[2 * i];
	lo = table[2 * i + 1];
	if (!accessory)
		return cold + (s64)(hot - cold) * (hi - (int)ohms) / (hi - lo);

	/* The accessory driver truncates towards zero in tenths of a degree. */
	weighted = (s64)cold * ((int)ohms - lo) + (s64)hot * (hi - (int)ohms);
	return (weighted / ((s64)(hi - lo) * 100)) * 100;
}

static int rmx_board_temp(u32 sample, const int *table, int count, int *temp)
{
	static const int pullup[] = { 100000, 30000, 400000 };
	unsigned int sel = (sample >> 16) & 3;
	u64 vin, ohms;

	if (!(sample & (1U << 15)))
		return -EAGAIN;
	if (sel == 3 || !(sample & 0x7fff))
		return -ERANGE;

	vin = ((sample & 0x7fff) * 184000ULL) >> 15;
	ohms = vin * pullup[sel] / (184000 - vin);
	*temp = rmx_lookup(table, count, ohms, 0);
	return 0;
}

static int rmx_accessory_temp(int mv, const int *table, int count, int *temp)
{
	if (mv <= 0 || mv >= 1800)
		return -ERANGE;
	*temp = rmx_lookup(table, count, 100000ULL * mv / (1800 - mv), 1);
	return 0;
}

/* Little-endian words from the two distinct factory layouts. */
static int rmx_decode(const u16 *w, int is_6368, struct rmx_calibration *cal)
{
	if (is_6368) {
		if (!(w[0] & (1U << 14)))
			return -ENODATA;
		cal->half_degrees = (w[0] >> 8) & 63;
		cal->vts[0] = w[1] & 8191;
		cal->vts[1] = (w[2] & 255) | ((w[1] >> 13) << 8) |
			      (((w[3] >> 5) & 3) << 11);
		cal->vts[2] = (w[2] >> 8) | ((w[3] & 31) << 8);
		cal->vts[3] = (w[3] >> 8) | ((w[4] & 31) << 8);
	} else {
		if (!(w[0] & (1U << 6)))
			return -ENODATA;
		cal->half_degrees = w[0] & 63;
		cal->vts[0] = (w[0] >> 8) | ((w[1] & 31) << 8);
		cal->vts[1] = (w[1] >> 8) | (((w[1] >> 5) & 7) << 8) |
			      (((w[2] >> 13) & 3) << 11);
		cal->vts[2] = w[2] & 8191;
		cal->vts[3] = w[3] & 8191;
	}
	if (cal->half_degrees < 38 || cal->half_degrees > 60)
		return -ERANGE;
	return 0;
}

static int rmx_pmic_temp(int mv, const struct rmx_calibration *cal, int id, int *temp)
{
	int ref;

	if (mv <= 0 || mv >= 1840 || id < 0 || id >= 4)
		return -ERANGE;
	ref = cal->vts[id] * 1840 / 4096;
	if (ref <= 0 || ref >= 1840)
		return -ERANGE;
	/* Keep the vendor's two independent integer divisions. */
	*temp = ref * 1000000LL / 1863 + cal->half_degrees * 500 -
		mv * 1000000LL / 1863;
	return 0;
}
#endif
