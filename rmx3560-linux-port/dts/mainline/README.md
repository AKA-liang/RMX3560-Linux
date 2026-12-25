# RMX3560 mainline device-tree scaffold

`mt6895-oplus-rmx3560.dts` is the first RMX3560-specific mainline board file.
It compiles against the pinned MT6895 mainline 6.18 tree
(`3e9df2e462107fcd597f00fdbdc8d9b8f40f36b1`).

**Status: alpha compile-only scaffold. Not boot-tested and not suitable for
boot or flash.** Identity, the static memory range from the extracted
vendor_boot base tree, vendor baseline bootargs, the three UFS supply rails
translated from the actual base FDT, actual VUSB supply, USB2 PHY tuning
properties, and an **offline USB2 bring-up candidate** enabled with
peripheral-default manual role switch. The candidate includes 26 LVTS zones
and 13 additional measurement channels. The two wireless nodes describe
the translated wiring and remain disabled pending verified memory ranges.
USB3 PHYs, MT6375 charger/Type-C MFD,
display/touch, Wi-Fi/modem and runtime reserved-memory integration remain
absent or disabled until translated and validated.

Why it does not inherit qqcandy:

- RMX3560 is a different board (21641 vs 21143/22801); the qqcandy memory
  node is 8 GiB while RMX3560 has a 12 GB SKU and a different runtime
  reserved-memory layout.
- qqcandy's battery DTSI contains BLP933 curves/limits, not RMX3560 data.
- qqcandy UART1 uses GPIO90/91, which RMX3560 uses for charging data/clock.
- qqcandy displays use GPIO119, which RMX3560 uses for battery shipping-mode
  control.

The memory range `0x40000000 + 0x3e605000` is a literal from the extracted
static vendor_boot DTB. The bootloader-supplied runtime FDT memory layout has
not been read under current permissions. Do not treat this as complete RAM
description.

Build verification is recorded in [BUILD_VALIDATION.md](BUILD_VALIDATION.md).
