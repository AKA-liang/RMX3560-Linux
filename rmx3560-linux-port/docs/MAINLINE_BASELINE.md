# MT6895 mainline 6.18 baseline — 2026-12-24

## Pinned source

- Repository: <https://github.com/MT6895-Mainline/linux>
- Branch reviewed in the earlier audit: `6.18-mt6895-oplus-qqcandy`
- Pinned commit: `3e9df2e462107fcd597f00fdbdc8d9b8f40f36b1`
- Download snapshot: `sources/mt6895-mainline-6.18-qqcandy.tar.gz`
  (267,820,331 bytes), SHA-256
  `ffd34c1ff0f64fd4476aa5b00da6bee0f45e942a24cdacbde0e838e224ea4ae0`.
- Extracted checkout: `sources/mt6895-mainline-6.18`.
- `Makefile` reports Linux 6.18.0.

The snapshot's `arch/arm64/boot/dts/mediatek/Makefile` contains
`dtb-$(CONFIG_ARCH_MEDIATEK) += mt6895-oplus-qqcandy.dtb` and marks the
`mt6895-xiaomi-xaga.dtb` target `always-y`. The reference qqcandy board is
documented there as OPPO K10 21143 / OnePlus Ace Racing Edition 22801. It is
**not** an RMX3560 board definition and some of its comments describe a
separate local reference tree that is not part of this snapshot.

## What was built

- Ran mainline `defconfig` out-of-tree into `sources/mt6895-mainline-build`
  with MSYS Clang/LLD 23.1.8. `CONFIG_ARCH_MEDIATEK=y`.
- Kbuild successfully built its own host tools `scripts/dtc/dtc` and
  `scripts/dtc/fdtoverlay`.
- Direct `mediatek/mt6895-oplus-qqcandy.dtb` make target did not resolve
  under this MSYS out-of-tree setup. Manual Kbuild-equivalent preprocessing
  (`gcc -E -nostdinc -I scripts/dtc/include-prefixes -undef -D__DTS__`) plus
  the freshly built DTC produced a valid reference DTB:
  `sources/mt6895-mainline-build/manual/qq.dtb`, 125,061 bytes, SHA-256
  `5595b560dd1dde20f14ee6bff19f5b7284d3c5bbf476a34a7f3941414c173b97`.
  DTC returned 0; warnings were the existing MT6895 interrupts-cell schema
  warnings, not compile failures.

This reference DTB is a **toolchain/reference-board build**, not an RMX3560
port. It contains qqcandy battery/reserved-memory/GPIO values and must not
be used on RMX3560.

## First RMX3560 board DTS (added after this baseline)

[`mt6895-oplus-rmx3560.dts`](../dts/mainline/mt6895-oplus-rmx3560.dts) is now
registered and compiled against this snapshot to an 82,427-byte DTB with
DTC exit 0 and no warnings. It includes three UFS supply rails and three
mainline-consumed USB2 PHY tuning properties from the actual F40 family of
DTBs, plus the USB2 candidate described below. It is still an alpha
compile-only scaffold; see
[`dts/mainline/BUILD_VALIDATION.md`](../dts/mainline/BUILD_VALIDATION.md).

## Generic mainline Image built and booted on QEMU

After resolving Windows/MSYS host-tool and out-of-tree build issues, the
pinned 6.18 tree produced a generic ARM64 `Image`: 51,825,152 bytes,
SHA-256 `254989cfe2d47ced8df1fd6738bfacafceb5bab4974a81ba39e480a27fb978e1`.
It booted on QEMU 11.2.0 `virt` to PID 1 (`kernel=6.18.0`), passed loopback
HTTP and powered off cleanly. The build artifacts and validation report are
in [`artifacts/mainline-6.18.0-qemu-baseline-20261224`](../artifacts/mainline-6.18.0-qemu-baseline-20261224/README.md).
It used generic `defconfig`, not an RMX3560 defconfig or board boot test.

### RMX-headless config fragment build

[`configs/rmx3560-mainline-6.18.fragment`](../configs/rmx3560-mainline-6.18.fragment)
then enabled built-in MTK SPMI PMIF/MFD, MT6363 regulator, MT6895 SCPSYS,
MediaTek UFS host + UFS PHY and UFS_FS. Resulting Image (51,972,608 bytes,
SHA-256 `46776f7c9a7d87f8eee01e0ccef3fb4317d5eed12a94b55d7d5fb2d1a0fb8f54`)
boots in QEMU and passes `rmx-mainline-local`; `System.map` confirms UFS and
regulator probe code is linked built-in. See
[`artifacts/mainline-6.18.0-rmx-headless-config-20261224`](../artifacts/mainline-6.18.0-rmx-headless-config-20261224/README.md).
Still offline QEMU validation; no actual MT6895 UFS/PMIC hardware was probed.

### USB candidate configuration build

The next config revision added `REGULATOR_MT6368=y`, `USB_CONFIGFS=y` and
`USB_F_ECM/NCM/RNDIS=y` (MT6375 charger MFD still off). The new Image is
52,255,232 bytes, SHA-256
`bfa215573001fa7efd9e1d70fa7f898126058ada602c8c29276a7709b089ed6b`;
System.map contains MT6368 regulator, MTU3, T-PHY and ECM/NCM/RNDIS bind
code. It passes QEMU `rmx-usb-mainline-local`. Artifacts:
[`artifacts/mainline-6.18.0-rmx-usb-config-20261225`](../artifacts/mainline-6.18.0-rmx-usb-config-20261225/README.md).
The associated RMX DTS is an **offline USB2 candidate**, not hardware proof.

## Next actual implementation

Expand that minimal DTS using the 21641 actual DTB/DTBO as ground truth.
The port must not inherit qqcandy's 8 GiB memory layout as if it were
RMX3560's 12 GB layout, BLP933 battery limits/curves, GPIO90/91 UART1 usage
or GPIO119 display usage. Only after the RMX board becomes functional should
mainline boot bring-up be attempted with a legitimate, authorized boot path.
