// SPDX-License-Identifier: GPL-2.0-only
#include <assert.h>
#include <stdio.h>
#include "../drivers/thermal/mediatek/rmx3560_temp_math.h"

int main(void)
{
	int table[332], temp, old, i, sel;
	struct rmx_calibration cal;
	/* Synthetic bit patterns exercise the split fields, never phone fuses. */
	u16 mt63[] = {0x4072, 0x7366, 0x25ce, 0x067f};
	u16 mt68[] = {0x7400, 0xa641, 0xdc42, 0x6f25, 0x0007};

	for (i = 0; i < 332; i++)
		assert(scanf("%d", &table[i]) == 1);
	assert(!rmx_check_table(table, 166));
	for (i = 0; i < 166; i++) {
		assert(rmx_lookup(table, 166, table[2*i+1], 0) == table[2*i]);
		assert(rmx_lookup(table, 166, table[2*i+1], 1) == table[2*i]);
	}
	assert(rmx_lookup(table, 166, 102426, 0) == 24500);
	assert(rmx_lookup(table, 166, 357013, 1) == 0);
	/* Halfway between 0 and -1 C is 367102.5 ohms. */
	assert(rmx_lookup(table, 166, 367102, 1) == -400);
	assert(rmx_lookup(table, 166, 367103, 1) == -500);
	assert(!rmx_board_temp(0xc000, table, 166, &temp) && temp == 25000);
	assert(rmx_board_temp(0x4000, table, 166, &temp) == -EAGAIN);
	assert(rmx_board_temp(0x8000, table, 166, &temp) == -ERANGE);
	assert(rmx_board_temp(0x3c000, table, 166, &temp) == -ERANGE);
	for (sel = 0; sel < 3; sel++) {
		old = 125000;
		for (i = 1; i < 32768; i++) {
			assert(!rmx_board_temp((sel << 16) | 0x8000 | i, table, 166, &temp));
			assert(temp <= old && temp >= -40000);
			old = temp;
		}
		assert(old == -40000);
	}
	assert(!rmx_accessory_temp(900, table, 166, &temp) && temp == 25000);
	assert(rmx_accessory_temp(0, table, 166, &temp) == -ERANGE);
	assert(rmx_accessory_temp(1800, table, 166, &temp) == -ERANGE);
	old = 125000;
	for (i = 1; i < 1800; i++) {
		assert(!rmx_accessory_temp(i, table, 166, &temp));
		assert(temp <= old && temp >= -40000 && !(temp % 100));
		old = temp;
	}
	assert(old == -40000);
	assert(rmx_check_table(table, 165) == -EINVAL);
	table[3] = table[1];
	assert(rmx_check_table(table, 166) == -EINVAL);

	assert(!rmx_decode(mt63, 0, &cal));
	assert(cal.half_degrees == 50 && cal.vts[0] == 1600 && cal.vts[1] == 0x0b73);
	assert(cal.vts[2] == 1486 && cal.vts[3] == 1663);
	assert(!rmx_pmic_temp(718, &cal, 0, &temp) && temp == 25000);
	assert(!rmx_pmic_temp(720, &cal, 0, &temp) && temp == 23926);
	assert(!rmx_decode(mt68, 1, &cal));
	assert(cal.half_degrees == 52 && cal.vts[0] == 1601 && cal.vts[1] == 0x0d42);
	assert(cal.vts[2] == 1500 && cal.vts[3] == 1903);
	assert(!rmx_pmic_temp(719, &cal, 0, &temp) && temp == 26000);
	assert(rmx_pmic_temp(0, &cal, 0, &temp) == -ERANGE);
	assert(rmx_pmic_temp(719, &cal, 4, &temp) == -ERANGE);
	mt63[0] = 0;
	mt68[0] = 0;
	assert(rmx_decode(mt63, 0, &cal) == -ENODATA);
	assert(rmx_decode(mt68, 1, &cal) == -ENODATA);
	mt63[0] = 0x007f;
	mt68[0] = 0x4000;
	assert(rmx_decode(mt63, 0, &cal) == -ERANGE);
	assert(rmx_decode(mt68, 1, &cal) == -ERANGE);
	puts("PASS: 166 knots, 98301 TIA inputs, 1799 accessory mV inputs, both PMIC layouts");
	return 0;
}
