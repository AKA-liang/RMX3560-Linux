# Source baseline audit

2026-12-24 20:41 (Asia/Shanghai), offline only. No phone commands for this audit.

## Official Realme AndroidU kernel snapshot

- URL: <https://github.com/realme-kernel-opensource/realme_gt-neo3-AndroidU-kernel-source>
- Only advertised branch: `master`.
- Commit: `84cca309d8e695cbe9eebc2bc9c0fcf5d851e57e`.
- Commit date: 2024-02-20 10:04:44 +08:00.
- Commit subject: `Synchronize code for realme RMX3562_14.0.0.100(CN01) Based on MTK release TAG:t-alps-release-s0.mp1.rc-V14.75`.
- `Makefile`: `VERSION=5 PATCHLEVEL=10 SUBLEVEL=168`.
- Local metadata lists **79,617 paths**; the tree includes RMX3560/21641-specific files such as `arch/arm64/boot/dts/mediatek/oplus6895_21641.dts`, `oplus_charge_21641.dtsi`, `oplus_sensor_21641.dtsi`, `cust_mt6895_lisa_thermal_21641.dtsi`, and `kernel/configs/oplus6895.config`.

**Conclusion:** the repository is a real, board-ID-specific source reference, but it is not proven to be the source of the installed `5.10.209-android12-9-o-g2a9a714f7ee6` F.40 kernel. Its commit message names RMX3562 Android 14.0.0.100, a different model/build. Do not label built output as the exact factory kernel or assume ABI/module compatibility.

## Local checkout status

The normal shallow clone stalled with no pack progress. A filtered metadata clone succeeded:

```text
git clone --depth 1 --branch master --filter=blob:none --no-checkout <official repo> sources/realme-AndroidU-kernel-source
```

Only selected blobs were fetched successfully due to later GitHub object-fetch timeouts:

| File | SHA-256 |
|---|---|
| `Makefile` | `39bdc4889a403171b918dc39057971aff237850d28d43c02177ccb73a8d8a56a` |
| `arch/arm64/boot/dts/mediatek/oplus6895_21641.dts` | `9577c11ff11db232098c973ff8e8f21e92586834762d3bab7fe31c8283060c14` |
| `arch/arm64/boot/dts/mediatek/oplus_charge_21641.dtsi` | `9ac00d22e9de7e25ba1ce0629d7442645a25ba303ca73d0c31f458d2e108dbb8` |
| `arch/arm64/boot/dts/mediatek/cust_mt6895_lisa_thermal_21641.dtsi` | `a6a9559a46e44bcb43c1ab8c5c3f31c26e5dafd4e2e90adde9a4210dc810ed10` |
| `arch/arm64/boot/dts/mediatek/oplus_sensor_21641.dtsi` | `f480d462f2d80c09b48ff9a5a5873ed5a6d4e06465a2a13b957e143fce779432` |
| `arch/arm64/boot/dts/mediatek/Makefile` | `2cc9a98457d06f7f62a86f046d3514af917bdfefa5584ae5e4f54a6a7f0db97a` |
| `kernel/configs/oplus6895.config` | `c552ef35e39ea7378ea447c26f2ef61222199bcd1930141d1669ce41bba02d4f` |

This is not a complete source tree. Before any build, the blob fetch must be completed from another connection/mirror and object hashes checked against the commit.

One concrete completeness question: `oplus6895_21641.dts` includes `<oplus6895_21641/cust.dtsi>`, but no `cust.dtsi` path was found in the 79,617-name tree. It may be generated/staged by Realme's build process; its origin must be resolved before claiming a clean reproducible build.

## Candidate community mirror (not official, not audited)

While searching for a fuller RMX3560 tree, `v4lkyr/kernel_rmx3560` was found with 25 branches. GitHub refs show these candidates:

| Branch | Head | Makefile | Note |
|---|---|---|---|
| `gtneo3-5.10-a14` | `e6ad368d9faf` | 5.10.168 | commit subject mentions adding vendor modules |
| `gtneo3-5.10-a14-2` | `b611ee6af4df` | 5.10.168 | commit subject mentions building missing modules |
| `android12-5.10.226` | `015e0af0b667` | 5.10.226 | separate newer branch |
| `android12-5.10.240` | `b4e19e9baf0a` | 5.10.240 | separate newer branch |
| `gtneo3-5.10-upstream` | `faa8a85621b6` | 5.10.156 | merges upstream 5.10.y |

This mirror may help locate missing modules or build recipes, but it is third-party, its modifications are not reviewed, and it is not evidence that its kernels boot. Do not run, flash or represent it as official; first compare its history/trees against the official commit and audit any non-upstream changes.

## Consequence for the board port

1. Use official 21641 DTS/charging/thermal/sensor fragments as **reference knowledge**.
2. Keep a separate mainline-based board tree; do not copy vendor calibration tables, reserved-memory addresses or conflicting pin muxes from qqcandy.
3. Before building, obtain full source and verify version/ABI expectations. The 43-sublevel gap (168→209) is a warning sign, not a measured diff; changelog/vendor patches are not present in the snapshot.
