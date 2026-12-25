# RMX3560 mainline DTS build validation

Date: 2026-12-25 (Asia/Shanghai). Toolchain: MSYS2 GCC preprocessing +
mainline 6.18 `scripts/dtc/dtc` built in `sources/mt6895-mainline-build`.

The canonical board source is `mt6895-oplus-rmx3560.dts`.
[SHA256SUMS](SHA256SUMS) also covers its generated thermal include and both
compiled outputs. The build script copies both input files into the pinned
source directory. The board is listed in
`arch/arm64/boot/dts/mediatek/Makefile` next to the qqcandy reference.

Actual command is in `../../scripts/build-mainline-rmx-dtb.sh`. It performs
the same preprocessing as Kbuild's DTB recipe:

```text
gcc -E -nostdinc -I scripts/dtc/include-prefixes -undef -D__DTS__ -x assembler-with-cpp \
    -o rmx3560.pre.dts arch/arm64/boot/dts/mediatek/mt6895-oplus-rmx3560.dts
dtc -I dts -O dtb -o rmx3560.dtb -b 0 -i arch/arm64/boot/dts/mediatek \
    -i scripts/dtc/include-prefixes ... rmx3560.pre.dts
```

Observed result:

- preprocessing exit 0, empty stderr
- DTC compilation with the project's warning flags exited 0 with empty stderr.
  Unfiltered decompilation gave 25 warnings. All occurred in the previous
  set of 27. The two retired warnings concerned the PMIC calibration nodes.
- output `build/mt6895-oplus-rmx3560.dtb`, **91,461 bytes**, SHA-256
  `e0e016e7f82cd807ecd5ef2192a6f7e154aa0660079037c3daad9b3896b6c66a`
- decompiled output contains root
  `compatible = "realme,rmx3560", "mediatek,mt6895"` and model
  `"realme GT Neo 3 80W (RMX3560 / 21641)"`;
- memory property observed: `reg = <0x00 0x40000000 0x00 0x3e605000>`;
- no lowercase `qqcandy` and no `battery` or `BLP933` strings occur in the
  built DTB. It does not include qqcandy battery, mblock, display or pinmux.

The first compile correctly failed because mt6895.dtsi's Type-C connector
has a remote-endpoint to board label `mtu3_hs_role_sw`. The first scaffold
added the missing USB graph endpoint with `ssusb` left disabled. The USB
candidate revision described below later enables only the USB2 controller
path after real supply and tuning facts were translated.

### First actual peripheral data: UFS power rails

The actual F.40 base FDT contains both the regulator properties and the phandle
links to `/soc@0/ufshci@112b0000` (`vcc-supply`/`vccq-supply`/`vccq2-supply`,
decompiled lines 6627-6629). The RMX mainline DTS now translates those exact
values into `&mt6363` child regulators and sets the three supply properties on
`&ufshci`:

| Mainline label | Actual regulator | Actual min / max µV | ramp delay / modes |
|---|---|---|---|
| `mt6363_vemc` | `VEMC` | 0x124f80 / 0x3567e0 | 0x2a8 / `<0 2>` |
| `mt6363_vufs18` | `VUFS18` | 0x1b7740 / 0x1b7740 | 0x2a8 / `<0 2>` |
| `mt6363_vufs12` | `VUFS12` | 0x86470 / 0x1c3a90 | 0x118 / `<0 2>` |

The decompiled output of the rebuilt DTB verifies those three nodes and
properties, and confirms the UFS node's supply phandles resolve to the three
rail phandles (`0x4b`, `0x4c`, `0x4d`). `ufshci` is already `status = "okay"`
in the pinned mt6895.dtsi; no boot-time probe or actual UFS read has been
tested on RMX3560.

### USB2 PHY analog tuning

The merged actual F40 view was generated from the verified base DTB plus
dtbo index 1 with fdtoverlay; its decompiled copy is
`../extracted/rmx3560-f40.merged.actual.dts` (SHA-256
`95edb1cd66478c2d77e3241f030cb95329cc1ed377d2c936f5204dc0c019161d`).
The overlay changes the PHY values from the base's pre-overlay defaults.
Final values for `usb2-phy0@11e40000` are:

| Actual merged FDT property | Value | Mainline driver support |
|---|---:|---|
| `mediatek,eye-vrt` | `0x7` | consumed by `phy-mtk-tphy.c` |
| `mediatek,eye-term` | `0x7` | consumed by `phy-mtk-tphy.c` |
| `mediatek,discth` | `0xf` | consumed by `phy-mtk-tphy.c` |
| `mediatek,rev6`, `mediatek,rev6-host` | `0x3` | not consumed by this 6.18 driver; not encoded |
| `mediatek,eye-vrt-host`, `mediatek,eye-term-host` | `0x7` | not consumed by this 6.18 driver; not encoded |

The three supported properties are on `&u2port`. Recompiled DTB decompilation
confirms them inside `usb-phy@0`. They were first kept disabled; the USB
candidate below now enables this PHY. No USB hardware was probed on RMX3560.

### USB bring-up candidate (offline, untested on RMX3560)

The merged actual FDT gives `usb0@11201000` as `dr_mode="otg"`,
`maximum-speed="high-speed"`, with `vusb33-supply` pointing to MT6368 `VUSB`,
and `usb2-phy0@11e40000` enabled. Mainline has the same MT6368 `VUSB`
properties but its SoC dtsi omitted a label. The RMX DTS extends the existing
`&mt6368/regulators/VUSB` node with label `rmx_vusb33` (no properties changed).
The DTB decompiler confirms `usb0@11201000.vusb33-supply` and
`xhci0@11200000.vusb33-supply` resolve to that regulator's phandle.

This revision sets `ssusb`, `usb_host`, `usbphy` and `u2port` enabled, with
`dr_mode="otg"`, `maximum-speed="high-speed"`, `usb-role-switch`, and
`role-switch-default-mode="peripheral"` for a first headless gadget attempt.
Only USB2 is modeled, not both actual U3 PHYs. The mainline MT6375 charger /
Type-C MFD remains disabled, so actual hardware charging/thermal behavior is
not claimed safe. This is a compile-validated candidate only; it has not run
on RMX3560. QEMU lab still uses its separate dummy DT, so QEMU boot does not
count as USB hardware validation.

### Actual thermal critical trip override

The merged F.40 base DTB plus overlay 1 has 40 thermal zones. The candidate
inherits 26 LVTS zones with matching sensor providers and channel indices.
One safety value differed before the board override:
mainline `soc_max_crit` used `116852` mC while actual RMX merged FDT has
`0x1c714` = `116500` mC with hysteresis `0x7d0` = `2000` mC, type critical.
`&soc_max_crit` now overrides both values with the actual RMX numbers; rebuilt
DTB decompilation verifies `<0x1c714>` and `<0x7d0>`, and the invariant checker
asserts them.

The [generated include](mt6895-oplus-rmx3560-thermal.dtsi) adds `ap_ntc`,
`ltepa_ntc`, `nrpa_ntc`, `chargeric_temp_ntc`, `flashlight_ntc`, four
MT6363 and four MT6368 zones. To reproduce it run
`python.exe -E -s -B arm64-lab/thermal_board.py --write` from the port root
after generating the checked F.40 merged tree. The compiled candidate now
matches 39 of 40 zone names and bindings. No extra trip policies are inferred.
Battery or charging safety remains unverified.

The three board thermistors use 4-byte TIA resources at 0x1c8050d4,
0x1c8050d8 and 0x1c8050dc. The two accessory channels use 25 and 23 with
the 100 kΩ setting on MT6363. The separate open state uses selector 3.
The 166-point resistance curve is identical in all four original providers.
The two PMICs each expose ADC inputs 5–8. Their calibration ranges are
0x5e + 8 and 0x52 + 10. The kernel uses an NVMEM fixed layout. No calibration
contents were copied. [Tests](../../arm64-lab/test_thermal.py) check the C
conversion routines and reject incorrect channel, address, table and trip data.

Run [verify_thermal.py](../../arm64-lab/verify_thermal.py) after board.py.
The three calibration cells resolve to `mediatek,devinfo` on both trees.
The driver needs bootloader data in `/chosen/atag,devinfo`. The static trees
contain no such data. The RMX board now overrides the reference board's
fixed 26 MHz LVTS clock with F.40's `syscon@10001000` clock index 0.
The MT6895 clock header maps 0 to `CLK_IFRAO_THERM` and the bus clock
driver registers `ifrao_therm`. Clock control, calibration and trip behavior
remain unverified on hardware.

### Connectivity remains disabled

The [connectivity check](../../arm64-lab/verify_connectivity.py) compares
the 24 original register ranges, domain 1 on the MT6895 power controller,
GPIO108 modes 0 and 3, five regulator names and limits, Wi-Fi IRQs 522 and
537 and firmware family b. The first register gives the unit address
`10001000`, matching Android's `10001000.consys` binding.

F.40 reports sizes 0x7e0000 and 0x1400000 for the connectivity and Wi-Fi
regions. Their static base fields are zero. Android lists reserved blocks
46 and 47 as no-map and adds a Wi-Fi memory reference. The live base and
range properties could not be read through the shell. Neither device has
an assigned memory region here. The connectivity temperature callback
in `conninfra/src/conninfra_dev.c` depends on an initialized controller.
The candidate omits that thermal zone until those requirements are met.

## Validation boundaries

It proves a separate RMX3560 mainline board DTS exists, is registered, and
produces a structurally valid Arm64 DTB linked against the pinned MT6895
mainline tree, contains the three UFS supply rails and phandle links
translated from the actual F40 base FDT, the USB2 PHY tuning properties, and
a compile-validated USB2 candidate node using the actual VUSB supply. It is
still an **alpha compile-only scaffold**, not a bootable board support package: most peripheral nodes,
the complete PMIC regulator set, runtime reserved memory, proper pin mux,
physical driver probing and a custom-kernel phone boot are still missing.
No device partition was written. The separate Android reboot observation
is recorded in the [boot audit](../../../docs/F40_BOOTLOADER_AUDIT.md).
