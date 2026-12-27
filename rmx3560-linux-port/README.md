# Native Linux on the realme GT Neo 3 80W

[中文首页](../README.md) · [Board DTS](dts/mainline/mt6895-oplus-rmx3560.dts) · [Thermal driver](drivers/thermal/mediatek/rmx3560_temp.c) · [Debian test results](artifacts/mainline-6.18.0-rmx-thermal-server-20261225/DEBIAN_VALIDATION.json)

This independent project targets the Chinese RMX3560 (RE5489, board 21641, MediaTek MT6895). The goal is to run a headless Debian ARM64 server on the phone.

**Hardware status.** The phone still boots stock Android 14 F.40 with a locked bootloader. Linux 6.18 builds and the Debian server tests ran on a PC with QEMU virt. The board-specific device tree has passed static checks. No custom kernel has booted on this phone. Do not flash these files.

## Where work stopped

The Deep Testing app reported that the model was unsupported. Android's OEM setting was enabled, but the bootloader stayed locked. Userspace fastbootd could answer some queries. The bootloader interface did not remain available, so eligibility is unknown. The stock system reset after a failed check. The exact meaning of the serial in the log is unconfirmed. The saved partition table and partial backups have not been tested as a recovery procedure.

Start with [reproduction steps](../docs/REPRODUCE.md), [research milestones](../ROADMAP.md) and [how to contribute](../CONTRIBUTING.md). A PC is enough to check the board, thermal mappings and disabled network nodes.

## Check the archive

From the repository root, run the following with Python 3.10 or later. No phone, root access, network or external packages are needed.

```sh
python -I -B tools/verify_research.py
```

This recomputes the board inventory, compares 39 of 40 thermal zones, checks disabled wireless nodes and validates build manifests, source diffs and saved test results. A final `skipped` is expected on main. To check the kernel images and symbol maps as well, use the [build branch](https://github.com/AKA-liang/RMX3560-Linux/tree/builds-20261225/builds) and run `python -I -B tools/verify_research.py --archives builds` from its root. Neither command boots a guest.

## Verified baseline (2026-12-25)

| Item | Baseline |
|---|---|
| Device | RMX3560, RE5489, board `21641`, `MT6895Z_A/TCZA` |
| Firmware | Android 14, `RMX3560_14.0.0.932(CN01)`, OTA ID `RMX3560_11.F.40_2400_202503241033` |
| Kernel | `5.10.209-android12-9-o-g2a9a714f7ee6` |
| Boot | A slot, `locked / green`, AVB 1.2, verity enforcing |
| Boot modes | ADB restored. Earlier user-space fastbootd was seen. The post-reset direct bootloader request returned to Android. OEM option enabled, bootloader eligibility unknown |
| Recheck | The phone still reported locked / green after reset. |
| Backup | Done: raw primary+backup GPT, 18 recovery-relevant small partitions (276.97 MiB), F.40 OTA verified locally; private backups excluded |

Research summary: [docs/PROJECT_STATE.md](../docs/PROJECT_STATE.md). Structured target: [target/rmx3560-f40.json](target/rmx3560-f40.json).

## What is and is not reusable

- `oplus6895_21641.dts`, `oplus_charge_21641.dtsi`, thermal and sensor overlays exist in the official Realme AndroidU kernel source at `84cca309d8e695cbe9eebc2bc9c0fcf5d851e57e`. They are the main board-specific source references.
- The official snapshot is **5.10.168**, has one master commit with subject `Sync … RMX3562_14.0.0.100`, while the phone runs **5.10.209 / RMX3560 F.40**. It is a reference, not proven exact source for the running kernel.
- MT6895 mainline 6.18 has a reference board (OPPO qqcandy), but no RMX3560 configuration. Battery curves, reserved-memory layout and some pin assignments cannot be copied.
- The original vendor 5.10 configuration lacks `CONFIG_PID_NS`, `CONFIG_USER_NS`, `CONFIG_CGROUP_PIDS`, `CONFIG_CGROUP_DEVICE`, `CONFIG_BRIDGE_NETFILTER`, `CONFIG_DEVTMPFS`, `CONFIG_FHANDLE`. A minimal Linux init and a Docker-capable kernel are different milestones.

## Milestones

| Milestone | Exit criterion | Status |
|---|---|---|
| M0 Evidence baseline | Device identity, firmware, boot state and source hashes recorded | established |
| M1 Reproducible source baseline | Official kernel+vendor archives extracted; kernel Image builds with normalized F40 config | **built offline 2026-12-24**; exact 5.10.209 source parity not achieved |
| M2 Board DTS/overlay | RMX3560-specific hardware description builds offline | actual DTB/DTBO bit-exact round-trip achieved; first RMX3560 mainline DTS compiles to DTB; board support not yet functional |
| M3 Minimal headless Linux | With an authorized boot path: USB serial/network, read-only UFS enumeration, thermal safety | blocked by boot authorization and recovery validation |
| M4 Server ready | Debian userspace, networking across reboots, power and charging safety, SSH, containers | Debian services and virtual USB networking passed in QEMU. No service is installed on the phone |

## Latest actual results

The [lab notes](arm64-lab/README.md) describe the original Windows setup. The launcher needs QEMU, a prepared Debian disk and external inputs that are absent from a fresh checkout.

The [thermal server kernel](artifacts/mainline-6.18.0-rmx-thermal-server-20261225/README.md) passed two direct Debian server tests, including Docker, SSH, Nginx, virtual ECM and NCM. The [phone observations](../docs/F40_BOOTLOADER_AUDIT.md) still show verified Android F.40 on slot A. There is no confirmed way to start this kernel on the handset.

## Build history

- **Built a real ARM64 kernel Image**: 48,205,788 bytes, SHA-256 `0afce7e3a49fb608d690aa10562fe4c3886871a80cbaa846531b7c58329f025c`, from official Realme AndroidU kernel + vendor source with the normalized RMX3560 F40 config. See [BUILD_VENDOR_KERNEL.md](docs/BUILD_VENDOR_KERNEL.md), [build journal](docs/BUILD_JOURNAL.md), and [archived artifacts](artifacts/vendor-5.10.168-f40cfg-20261224/README.md). Not booted, not flashed.
- **Recovered actual device-tree source**: decompiled both F40 base DTB and board index-1 DTBO; recompiling them with DTC 1.8.1 is byte-for-byte identical to the original binaries. See [dts/README.md](dts/README.md); run `make verify` in MSYS2.
- **Booted our own built kernel on QEMU**: the project-built 5.10.168 Image (hash verified) booted the BusyBox initramfs as PID 1 in QEMU `virt`; loopback HTTP, clean shutdown, and a QEMU USB-network host↔guest HTTP check passed with guest-reported kernel `5.10.168`. Original F40 5.10.209 and a Debian 6.12.117 ARM64 `virtio` control also passed. This proves the build and prepared userspace/initramfs path work on virtual hardware only, not on RMX3560 hardware. See [arm64-lab/README.md](arm64-lab/README.md); `run.ps1` was rerun and exited 0.
- **Started mainline baseline**: pinned MT6895 6.18 qqcandy source snapshot downloaded and its host DTC/fdtoverlay built; reference qqcandy DTB compiled manually (125,061 bytes). This is still a reference-board build, not an RMX3560 DTS. See [docs/MAINLINE_BASELINE.md](docs/MAINLINE_BASELINE.md).
- **RMX3560 mainline DTS now compiles with actual UFS power rails and USB2 PHY tuning**: [mt6895-oplus-rmx3560.dts](dts/mainline/mt6895-oplus-rmx3560.dts) is registered as its own board target and produced an 82,194-byte DTB (`a088df94…f745`) with no DTC warnings, no qqcandy battery/mblock/display nodes and no qqcandy identity. It includes the actual VEMC/VUFS18/VUFS12 properties linked as `vcc/vccq/vccq2-supply` of `ufshci@112b0000`, plus actual merged-FDT `eye-vrt=7`, `eye-term=7`, `discth=15` on `&u2port` (still disabled). Still an alpha compile-only scaffold, not yet a bootable port. See [BUILD_VALIDATION.md](dts/mainline/BUILD_VALIDATION.md).
- **Built and booted mainline 6.18.0 ARM64 Image**: generic MT6895-fork `defconfig` Image is 51,825,152 bytes, SHA-256 `254989cf…78e1`; QEMU 11.2.0 `virt` boots it to PID 1 with our initramfs, loopback HTTP and clean shutdown. Kernel hash and embedded `Linux version 6.18.0 (rmx3560-port@offline)` were rechecked by the lab. This is a generic mainline baseline, not an RMX3560 hardware image. See [mainline artifact](artifacts/mainline-6.18.0-qemu-baseline-20261224/README.md).
- **RMX-headless mainline config built and booted in QEMU**: [rmx3560-mainline-6.18.fragment](configs/rmx3560-mainline-6.18.fragment) enables MediaTek SPMI PMIF, MTK SPMI PMIC MFD, MT6363 regulator, MT6895 SCPSYS, MediaTek UFS host/PHY and UFS_FS built-in. New Image is 51,972,608 bytes, SHA-256 `46776f7c…fb8f54`; `System.map` contains `ufs_mtk_probe`, `ufs_mtk_phy_power_on`, `mt6363_regulator_probe`, `mtk_spmi_probe`, `ufs_fs_type`. QEMU `rmx-mainline-local` boot passed all checks. Still QEMU-only, no RMX hardware probe. See [artifact](artifacts/mainline-6.18.0-rmx-headless-config-20261224/README.md).

- **USB2 bring-up candidate added (offline only)**: RMX DTS now enables `usb0@11201000`, `xhci0@11200000`, USB T-PHY and u2port using actual `vusb33-supply` = MT6368 VUSB, actual merged-FDT tuning 7/7/15, OTG high-speed and peripheral-default software role-switch. New DTB is 82,427 bytes (`51931c6e…fa0c6`), DTC exit 0/no warnings, and invariant checker passes. New RMX-config Image adds built-in MT6368 regulator + USB ConfigFS/ECM/NCM/RNDIS (52,255,232 bytes, SHA-256 `bfa21557…ed6b`), passes QEMU boot, and `System.map` confirms `mt6368_regulator_probe`, `mtu3_probe`, `mtk_tphy_probe`, and ECM/NCM/RNDIS bind symbols. This is compile/QEMU only; USB hardware and charging are not validated on RMX3560. See [artifact](artifacts/mainline-6.18.0-rmx-usb-config-20261225/README.md).

- **RMX thermal zones**. The candidate uses the F.40 critical trip of 116500 mC and hysteresis of 2000 mC. The [binary comparison](arm64-lab/verify_thermal.py) matches 26 LVTS channels, three LVTS calibration cell ranges and 13 auxiliary zones against the merged 40-zone tree. The wireless sensor and physical calibration remain unresolved. See [BUILD_VALIDATION.md](dts/mainline/BUILD_VALIDATION.md).

- [LVTS calibration build](artifacts/mainline-6.18.0-rmx-devinfo-config-20261225/README.md) includes the devinfo provider. The board file now selects F.40's infracfg thermal clock. Two QEMU boots verified HTTP and ext4 persistence with the new kernel. The [original lab setup](arm64-lab/README.md) needs additional inputs for a new VM run.

## Next milestones

1. Verify an authorized boot path, recovery options and runtime memory reservations on RMX3560.
2. Check storage, USB, charging and thermal protection on real hardware before attempting sustained loads.
3. Repeat persistence, SSH, HTTP and container tests on the device. Document the board revision and distinguish hardware observations from simulation.

## Boundaries

- No bootloader bypass, exploit, signature replacement or forbidden partition write is part of this project.
- Do not flash any artifact from this directory to a phone.
- Keep the device locked/green until a legitimate supported boot path is available.
- UART pins GPIO90/91 and display/control GPIO119 from the qqcandy reference must not be copied blindly; they conflict with RMX3560 charging-related usage recorded in the evidence.

See [docs/SOURCE_BASELINE.md](docs/SOURCE_BASELINE.md) for the current source audit and [docs/OFFLINE_PLAN.md](docs/OFFLINE_PLAN.md) for the historical work queue.
