# RMX3560-targeted mainline 6.18.0 config build — QEMU validation

This is a second mainline ARM64 Image built after applying the RMX3560
headless bring-up config fragment on top of the generic arm64 defconfig.
It is **offline/QEMU-only** and is not an RMX3560 hardware boot package.

## Artifacts

| File | Bytes | SHA-256 |
|---|---:|---|
| `Image` | 51,972,608 | `46776f7c9a7d87f8eee01e0ccef3fb4317d5eed12a94b55d7d5fb2d1a0fb8f54` |
| `System.map` | 8,154,086 | `067ed004feb4b0ea744186d2e2627ab78c124fb9e50c2cfba6b0818d90f23f87` |
| `kernel.config` | 317,808 | `27a3b6f163151203f6beb6b8cc78d6e9140be2a83c6c7784c4824981faf501ea` |

Local-only `vmlinux`: 478,044,448 bytes, SHA-256
`fcbd07f4bb1961b0277b1b0524a7dfd105b185267cf5bde8331cdff1c2f8586e`.
The embedded banner is `Linux version 6.18.0 (rmx3560-port@offline)`.

## RMX config fragment applied

`configs/rmx3560-mainline-6.18.fragment` enables the drivers directly needed by
the hardware already translated into the RMX mainline DTS:

```text
CONFIG_MTK_SCPSYS_MT6895=y
CONFIG_SPMI_MTK_PMIF=y
CONFIG_MFD_MTK_SPMI_PMIC=y
CONFIG_REGULATOR_MT6363=y
CONFIG_SCSI_UFS_MEDIATEK=y
CONFIG_PHY_MTK_UFS=y
CONFIG_UFS_FS=y
```

After noninteractive olddefconfig, 12 config lines differ from the archived
generic defconfig baseline (derived selections such as `RESET_TI_SYSCON=y`
and `PHY_MTK_UFS=y` included). The generic defconfig had `SPMI_MTK_PMIF=m`
and disabled the other MediaTek PMIC/UFS drivers.

The resulting `System.map` confirms these are actually linked built-ins in
this Image: `ufs_mtk_probe`, `ufs_mtk_phy_power_on`, `mt6363_regulator_probe`,
`mtk_spmi_probe`, `ufs_fs_type`, plus MT6895 pinctrl/clock/TPHY have built-in
configuration. This is build evidence; no RMX3560 hardware probe occurred.

## QEMU validation

The lab's `rmx-mainline-local` mode rechecked Image SHA-256 and booted it on
QEMU 11.2.0 virt/cortex-a76 with the BusyBox initramfs. It emitted
`LAB_INIT pid=1 arch=aarch64 kernel=6.18.0`, served loopback HTTP and powered
off cleanly. `pid1`, `guest_http`, `shutdown`, `no_panic` are all true in
[QEMU_VALIDATION.json](QEMU_VALIDATION.json). This proves the new config does
not break the generic QEMU userspace path; it does not exercise MT6895 UFS/PMIC
devices.

## Boundary

This is not a full RMX3560 defconfig: generic arm64 platform drivers are
still present, and many board drivers/peripherals (display, touch, charger,
fuel gauge, Wi-Fi, modem, camera) are not configured or validated. No flash,
hardware boot, unlock or authentication bypass was attempted.
