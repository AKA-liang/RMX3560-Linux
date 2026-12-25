// SPDX-License-Identifier: GPL-2.0-only
/*
 * RMX3560 board and PMIC telemetry, based on MediaTek board_temp.c and
 * pmic_temp.c, Copyright (c) 2020-2021 MediaTek Inc., and realme_temp.c.
 */
#include <linux/device.h>
#include <linux/iio/consumer.h>
#include <linux/io.h>
#include <linux/module.h>
#include <linux/nvmem-consumer.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/slab.h>
#include <linux/thermal.h>
#include <linux/unaligned.h>

#include "rmx3560_temp_math.h"

struct rmx_provider {
	void __iomem *tia;
	struct iio_channel *channels;
	struct rmx_calibration cal;
	int *table;
	int count;
};

struct rmx_sensor {
	struct rmx_provider *provider;
	int index;
};

static int rmx_get_temp(struct thermal_zone_device *tz, int *temp)
{
	struct rmx_sensor *sensor = thermal_zone_device_priv(tz);
	struct rmx_provider *p = sensor->provider;
	int mv, ret;

	if (p->tia)
		return rmx_board_temp(readl(p->tia), p->table, p->count, temp);
	ret = iio_read_channel_processed(&p->channels[sensor->index], &mv);
	if (ret < 0)
		return ret;
	if (p->table)
		return rmx_accessory_temp(mv, p->table, p->count, temp);
	return rmx_pmic_temp(mv, &p->cal, sensor->index, temp);
}

static const struct thermal_zone_device_ops rmx_ops = {
	.get_temp = rmx_get_temp,
};

static int rmx_read_table(struct device *dev, struct rmx_provider *p)
{
	const char *prop = "temperature-lookup-table";
	int n, ret;

	n = of_property_count_u32_elems(dev->of_node, prop);
	if (n <= 0 || n % 2)
		return -EINVAL;
	p->table = devm_kcalloc(dev, n, sizeof(*p->table), GFP_KERNEL);
	if (!p->table)
		return -ENOMEM;
	ret = of_property_read_u32_array(dev->of_node, prop, (u32 *)p->table, n);
	if (ret)
		return ret;
	p->count = n / 2;
	return rmx_check_table(p->table, p->count);
}

static int rmx_read_cal(struct device *dev, struct rmx_provider *p)
{
	bool second = of_device_is_compatible(dev->of_node, "mediatek,mt6368-pmic-temp");
	struct nvmem_cell *cell;
	u16 words[5] = {};
	u8 *data;
	size_t len;
	int i;

	cell = devm_nvmem_cell_get(dev, second ? "mt6368_e_data" : "mt6363_e_data");
	if (IS_ERR(cell))
		return PTR_ERR(cell);
	data = nvmem_cell_read(cell, &len);
	if (IS_ERR(data))
		return PTR_ERR(data);
	if (len != (second ? 10 : 8)) {
		kfree(data);
		return -EINVAL;
	}
	for (i = 0; i < len / 2; i++)
		words[i] = get_unaligned_le16(data + 2 * i);
	kfree(data);
	return rmx_decode(words, second, &p->cal);
}

static int rmx_thermal_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct thermal_zone_device *tz;
	struct rmx_sensor *s;
	struct rmx_provider *p;
	int n, i, ret;

	p = devm_kzalloc(dev, sizeof(*p), GFP_KERNEL);
	if (!p)
		return -ENOMEM;

	if (of_device_is_compatible(dev->of_node, "mediatek,mt6895-board-ntc")) {
		n = 1;
		p->tia = devm_platform_ioremap_resource(pdev, 0);
		if (IS_ERR(p->tia))
			return PTR_ERR(p->tia);
	} else {
		n = of_device_is_compatible(dev->of_node, "mediatek,realme-temp-21641") ? 2 : 4;
		/* Use DT order, including the original 21641 channel name spelling. */
		p->channels = devm_iio_channel_get_all(dev);
		if (IS_ERR(p->channels))
			return dev_err_probe(dev, PTR_ERR(p->channels), "missing ADC channels\n");
		for (i = 0; p->channels[i].indio_dev; i++)
			;
		if (i != n)
			return dev_err_probe(dev, -EINVAL, "wrong ADC channel count\n");
	}

	ret = n == 4 ? rmx_read_cal(dev, p) : rmx_read_table(dev, p);
	if (ret)
		return dev_err_probe(dev, ret, "unavailable calibration or NTC table\n");

	s = devm_kcalloc(dev, n, sizeof(*s), GFP_KERNEL);
	if (!s)
		return -ENOMEM;
	for (i = 0; i < n; i++) {
		s[i].provider = p;
		s[i].index = i;
		tz = devm_thermal_of_zone_register(dev, i, &s[i], &rmx_ops);
		if (IS_ERR(tz))
			return dev_err_probe(dev, PTR_ERR(tz), "cannot register zone %d\n", i);
	}

	return 0;
}

static const struct of_device_id rmx_thermal_of_match[] = {
	{ .compatible = "mediatek,mt6895-board-ntc" },
	{ .compatible = "mediatek,realme-temp-21641" },
	{ .compatible = "mediatek,mt6363-pmic-temp" },
	{ .compatible = "mediatek,mt6368-pmic-temp" },
	{}
};
MODULE_DEVICE_TABLE(of, rmx_thermal_of_match);

static struct platform_driver rmx_thermal_driver = {
	.probe = rmx_thermal_probe,
	.driver = {
		.name = "rmx3560-thermal",
		.of_match_table = rmx_thermal_of_match,
	},
};
module_platform_driver(rmx_thermal_driver);

MODULE_DESCRIPTION("RMX3560 board and PMIC temperature sensors");
MODULE_LICENSE("GPL");
