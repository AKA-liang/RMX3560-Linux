# RMX3560 mainline 6.18.0 USB-candidate config build — QEMU only

This is the RMX headless config Image rebuilt after adding the MT6368 VUSB
regulator and built-in USB gadget networking functions. It is an offline
candidate only, **not tested on RMX3560 hardware and not a flashable package**.

## Artifacts

| File | Bytes | SHA-256 |
|---|---:|---|
| `Image` | 52,255,232 | `bfa215573001fa7efd9e1d70fa7f898126058ada602c8c29276a7709b089ed6b` |
| `System.map` | 8,197,809 | `0e5504ba75388dce8ae626274664899b90b94485349af061d83d288465634d45` |
| `kernel.config` | 317,797 | `a2576a6676c4c32c1e8ff6600b093c48c9fca299c483f3e7947a5d54d1f77b72` |

Local-only `vmlinux`: 480,606,672 bytes, SHA-256
`7c70abc636698b61a600a869b55dc9375749fb762ffa08708a975f076f8b73b8`.
Embedded banner: `Linux version 6.18.0 (rmx3560-port@offline)`.

## Added settings over the previous RMX headless config

```text
CONFIG_REGULATOR_MT6368=y
CONFIG_USB_CONFIGFS=y
CONFIG_USB_F_ECM=y
CONFIG_USB_F_NCM=y
CONFIG_USB_F_RNDIS=y
```

Already enabled or selected in the previous image included `USB_MTU3=y`,
`USB_MTU3_DUAL_ROLE=y`, `USB_ROLE_SWITCH=y`, `PHY_MTK_TPHY=y` and
`USB_GADGET=y`. The charger MFD stays off (`CONFIG_MFD_MT6375 is not set`).
`System.map` confirms linked-in code for `mt6368_regulator_probe`,
`mtk_tphy_probe`, `mtu3_probe`, `configfs_composite_bind`, `ecm_bind`,
`ncm_bind` and `rndis_bind`.

## DTS candidate associated with this build

The updated RMX mainline DTS is 82,427 bytes DTB:
SHA-256 `51931c6ef7541ab8b02f3dbe9298e5538c5de3674d8a925f1cfc2a98491fa0c6`.
It enables `usb0@11201000`, `xhci0@11200000`, `usbphy` and `u2port`, with
OTG/high-speed, peripheral-default software role switch, USB2 PHY tuning
7/7/15, and vusb33-supply pointing to actual MT6368 VUSB (verified via
phandle equality). DTC exit 0, no warnings. See
[DTS validation](../../dts/mainline/BUILD_VALIDATION.md).

This is a compile-only USB2 bring-up candidate. The actual board has two U3
PHYs and a Type-C/extcon charging topology that mainline does not yet model
fully. MT6375 charger/thermal values have not been translated, and no real
USB/charging behavior is claimed.

## QEMU result / boundary

`rmx-usb-mainline-local` rechecked Image SHA-256 and booted it in QEMU on
`virt/dummy-virt`, PID 1, loopback HTTP, clean shutdown, no panic. See
[QEMU_VALIDATION.json](QEMU_VALIDATION.json). This does not exercise the RMX
DTS or MT6895 USB peripherals: QEMU uses its own virtual device tree and has
no RMX3560 hardware. No phone flash, unlock or authentication bypass occurred.
