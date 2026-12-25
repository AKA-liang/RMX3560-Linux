// SPDX-License-Identifier: GPL-2.0-only
/* QEMU-only analogue inputs for the unmodified IIO interface. No MMIO or SPMI. */
#include <linux/mfd/mt6363/registers.h>
#include <linux/mfd/mt6368/registers.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/slab.h>
#include <linux/unaligned.h>

struct lab_adc {
	u8 bytes[0x1200];
};

static bool no_ready;
module_param(no_ready, bool, 0444);

static int lab_read(void *cookie, unsigned int reg, unsigned int *value)
{
	struct lab_adc *adc = cookie;

	*value = adc->bytes[reg];
	return 0;
}

static int lab_write(void *cookie, unsigned int reg, unsigned int value)
{
	struct lab_adc *adc = cookie;
	u16 sample = 0;

	adc->bytes[reg] = value;
	if (reg == MT6363_SDMADC_CON0) {
		/* A channel with the wrong pull-up never asserts the ready bit. */
		if ((value & 31) == 7)
			sample = BIT(15) | 16030;
		if ((value & 31) == 5 && !no_ready)
			sample = BIT(15) | 14250;
		put_unaligned_le16(sample, adc->bytes + MT6363_AUXADC_ADC_CH12_L);
	}
	return 0;
}

static const struct regmap_config lab_map = {
	.reg_bits = 16,
	.val_bits = 8,
	.reg_read = lab_read,
	.reg_write = lab_write,
	.use_single_read = true,
	.use_single_write = true,
	.max_register = 0x11ff,
};

static int lab_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct lab_adc *adc;
	struct regmap *map;

	if (!of_machine_is_compatible("linux,dummy-virt"))
		return -ENODEV;
	adc = devm_kzalloc(dev, sizeof(*adc), GFP_KERNEL);
	if (!adc)
		return -ENOMEM;
	if (of_device_is_compatible(dev->of_node, "lab,adc63")) {
		put_unaligned_le16(BIT(15) | 1600, adc->bytes + MT6363_AUXADC_ADC4_L);
		put_unaligned_le16(BIT(15) | 2921, adc->bytes + MT6363_AUXADC_ADC38_L);
		put_unaligned_le16(BIT(15) | 1506, adc->bytes + MT6363_AUXADC_ADC39_L);
		put_unaligned_le16(BIT(15) | 1623, adc->bytes + MT6363_AUXADC_ADC40_L);
	} else {
		put_unaligned_le16(BIT(15) | 1613, adc->bytes + MT6368_AUXADC_ADC4_L);
		put_unaligned_le16(BIT(15) | 3374, adc->bytes + MT6368_AUXADC_ADC38_L);
		put_unaligned_le16(BIT(15) | 1500, adc->bytes + MT6368_AUXADC_ADC39_L);
		put_unaligned_le16(BIT(15) | 1913, adc->bytes + MT6368_AUXADC_ADC40_L);
	}

	map = devm_regmap_init(dev, NULL, adc, &lab_map);
	if (IS_ERR(map))
		return PTR_ERR(map);
	return devm_of_platform_populate(dev);
}

static const struct of_device_id lab_match[] = {
	{ .compatible = "lab,adc63" },
	{ .compatible = "lab,adc68" },
	{}
};

static struct platform_driver lab_driver = {
	.probe = lab_probe,
	.driver = {
		.name = "qemu-rmx-adc",
		.of_match_table = lab_match,
	},
};
module_platform_driver(lab_driver);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("QEMU-only in-memory PMIC sample source");
