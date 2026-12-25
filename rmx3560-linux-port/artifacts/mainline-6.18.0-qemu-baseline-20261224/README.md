# MT6895 mainline 6.18 generic ARM64 Image — QEMU baseline

This is a **generic** ARM64 kernel built from the pinned MT6895 mainline fork
using its `defconfig`; it is not an RMX3560 hardware boot image and was not
flashed.

## Files

| File | Bytes | SHA-256 |
|---|---:|---|
| `Image` | 51,825,152 | `254989cfe2d47ced8df1fd6738bfacafceb5bab4974a81ba39e480a27fb978e1` |
| `System.map` | 8,140,489 | `38f4e8dbcfc8a736aee50586cb161e0e2a2357bc77bfca04a0e211a3670107ee` |
| `kernel.config` | 317,737 | `011b7a9372cb05839d10a5d49bbbcd006f118b365b571b8ec574bbd5ea772b5e` |

- Source: MT6895-Mainline/linux commit `3e9df2e462107fcd597f00fdbdc8d9b8f40f36b1`.
- `file Image`: Linux kernel ARM64 boot executable Image, little-endian, 4K pages.
- Embedded banner: `Linux version 6.18.0 (rmx3560-port@offline)` with
  MSYS Clang/LLD 23.1.8.
- Local-only `vmlinux`: 476,244,880 bytes, SHA-256
  `3d9f584e15229db1a18ced9f40cdf12c72685dc8fa115c8c52d0355bea2bfe44`,
  ELF64 AArch64, build ID `0746552f4648b11e2e323d11342cfa835f2573ea`.

## What was actually verified

The QEMU lab's `mainline-local` mode rechecked the kernel hash, booted this
Image on QEMU 11.2.0 `virt,gic-version=3`, `cortex-a76`, 2 vCPU, 1024 MiB
with our BusyBox initramfs, and recorded:

```text
LAB_INIT pid=1 arch=aarch64 kernel=6.18.0
LAB_MACHINE linux,dummy-virt
LAB_HTTP_OK ... "kernel":"6.18.0" ... "status":"ok"
LAB_DONE
reboot: Power down
```

All four checks `pid1`, `guest_http`, `shutdown`, `no_panic` are true in
[QEMU_VALIDATION.json](QEMU_VALIDATION.json). During this boot the fork's
XAGA-CONSYS driver repeatedly reported `g_hw_init_done = 0` and eventually
failed init, and cfg80211 could not load `regulatory.db`; neither prevented
the custom init from reaching PID 1. Those are QEMU limitations/vendor fork
dependencies, not RMX3560 validation.

## Build provenance / limits

Built from `defconfig` out-of-tree at `sources/mt6895-mainline-build` with
Clang/LLD 23.1.8 and ARM64 cross target. This was a generic baseline build;
the RMX3560 DTS was compiled separately by `scripts/build-mainline-rmx-dtb.sh`
and is **not** this Image's board description. This Image is not suitable
for booting on the phone; no bootloader bypass, signing, flashing, or other
authentication circumvention was attempted.

Windows host compatibility changes are recorded in
[`patches/`](../../patches/) (`0005`–`0008`): `gen_init_cpio` fallback on
non-Linux hosts, `O_LARGEFILE` default, exclusion of an unconditional vendor
LCD backlight object whose providers were modules, and guarding Kbuild's
out-of-tree `source` symlink creation when an NTFS junction already exists.
