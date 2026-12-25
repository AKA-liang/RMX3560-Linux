# RMX3560 actual device-tree baseline

These are decompiled views of the RMX3560's actual boot-provided device-tree data, not upstream Linux bindings and not a flashable package.

## Sources of truth

| Original binary | Source | Size | SHA-256 |
|---|---|---:|---|
| `mt6895-base.dtb` | `evidence/F40/mt6895-base.dtb`, extracted from F.40 vendor_boot DT table index 0 | 307,960 | `1f851bc85a948a9d3ee4337e461c3dba3862b025a9c8e9fbc97cdd3cf4ecbd68` |
| `21641-index1.dtbo` | `evidence/F40/21641-index1.dtbo`, selected by running phone (`ro.boot.dtbo_idx=1`) | 178,134 | `b4b3c5f38c843b794560b3b1ab92e56fc3a4cdebcebdd2f3352bc7e335b820c0` |

## What was built

Using DTC 1.8.1 from MSYS2:

```sh
dtc -I dtb -O dts -o dts/extracted/mt6895-base.actual.dts ../evidence/F40/mt6895-base.dtb
dtc -I dtb -O dts -o dts/extracted/21641-index1.actual.dts ../evidence/F40/21641-index1.dtbo
make verify
```

- Base DTS: 387,255 bytes, SHA-256 `1461595c03ebe510af25bbd3cd22907b3827cb7316eaae6fed6a6147272a2d80`.
- 21641 overlay DTS: 274,714 bytes, SHA-256 `0ec83391fcf7e492c66e08d173ed8ebf0b806f5a1fbc71145da0311d4a6c8a08`.
- Recompiled base DTB and overlay are **byte-for-byte identical** to the actual binary inputs (same SHA-256 as above table). This is a strong round-trip validation of both the extracted data and local DTC.

DTC emits non-fatal warnings because the vendor trees use MediaTek conventions such as `#address-cells = <2>`, `#size-cells = <1>` with single-cell `reg` properties and custom dma-ranges. Compression into readable DTS can make these visible. They must be handled explicitly when translating bindings to mainline; do not silence them by editing the actual baseline.

## Use in porting

- Treat these files as the **actual 21641 hardware layout reference** for the Linux device tree work.
- The overlay's board nodes include the charging/fuel-gauge/charger devices, sensors, NFC, audio, haptics and other board deltas that the generic base tree does not know.
- Upstream/community DTS for other MT6895 phones is a template, not calibration data. In particular, do not copy BLP933 battery curves, another phone's reserved-memory addresses or qqcandy GPIO90/91 and GPIO119 usage onto RMX3560.
- This DTS is GPL/ODD-compatible kernel data; it is not a bootable Linux device tree for mainline 6.18 by itself. Depends on vendor bindings and headers.
