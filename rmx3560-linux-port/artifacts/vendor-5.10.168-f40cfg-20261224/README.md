# Offline build artifact — not a flashable phone package

This directory contains the result of building the public Realme AndroidU
kernel source with the RMX3560 F.40 runtime config normalized for the older
5.10.168 source. The build succeeded on 2026-12-24 on the Windows development
host using MSYS2 Clang/LLD 23.1.8.

**Not tested on a phone. Not flashed. Not a boot.img/vendor_boot.img/dtbo.img.**
The raw `Image` has no boot header or ramdisk. The phone was not connected or
modified during this build.

## Files

| File | Bytes | SHA-256 |
|---|---:|---|
| `Image` | 48,205,788 | `0afce7e3a49fb608d690aa10562fe4c3886871a80cbaa846531b7c58329f025c` |
| `System.map` | 8,105,324 | `bde79aa00961d2aa4cec59dea15b2b0a59eaad041d5f9cccb14dd9c71f221d55` |
| `kernel.config` | 231,159 | `925f52a06650775d305246a5cd05727850cd1c668bed634246a7f1bbe91f8888` |

`file Image` reports `Linux kernel ARM64 boot executable Image, little-endian,
4K pages`; bytes 56–59 are the ARM64 Linux Image magic `41 52 4d 64` (`ARMd`).
`vmlinux` is ELF64 little-endian AArch64, build ID
`88aebdbc35fd1665b20f5899b3f8373f05b4209f`.

The kernel banner embedded in both Image and vmlinux is:

```text
Linux version 5.10.168 (rmx3560-port@offline) (clang version 23.1.8 ..., LLD 23.1.8 ...)
```

`make kernelrelease` = `5.10.168`; the generated build timestamp is
`#3 SMP PREEMPT Thu Dec 24 22:29:01 CST 2026`.

## Scope and limitations

- This is **not** the phone's exact running kernel. The phone runs
  `5.10.209-android12-9-o-g2a9a714f7ee6`; official public master is based on
  5.10.168 with a commit subject naming RMX3562_14.0.0.100.
- `kernel.config` is the actual phone config passed through `olddefconfig`
  against the 5.10.168 Kconfig and built with Clang 23 rather than Android
  Clang 12. Do not expect bit-for-bit equivalence to the original F40 boot
  image or ABI compatibility with original 5.10.209 vendor modules.
- This artifact validates that source, board config, host tools and link
  pipeline can produce a real AArch64 kernel. It does not prove boot,
  display, touch, modem, charging, thermal safety, UFS access, Wi-Fi or USB
  gadget operation on RMX3560.
- Building loadable kernel modules was not part of this delivered artifact.
  `vmlinux`/`vmlinux.o` remain in `sources/realme-kernel-full` for inspection.
- Bootloader is still locked/green and no boot attempt is authorized by this
  build result. Do not flash this raw Image to any partition.

Detailed build notes, source modifications and toolchain flags are in
[`docs/BUILD_VENDOR_KERNEL.md`](../../docs/BUILD_VENDOR_KERNEL.md).

## Actual boot validation in QEMU

This exact `Image` (SHA-256 rechecked during the test) booted on QEMU 11.2.0
`virt,cortex-a76`, 2 CPUs, 1 GiB RAM with our BusyBox initramfs; Linux reached
PID 1, served loopback HTTP, and powered down cleanly. A second run with
QEMU xHCI + USB network device exposed `usb0` via `cdc_ether`, returned
`health.json` with `kernel:"5.10.168"` to the Windows host, and served a
byte-identical `board.json`. Checks in `QEMU_VALIDATION.json` are all true.

This validates the compiled kernel binary and initramfs on virtual hardware.
It does **not** prove any MT6895/RMX3560 peripheral works or that the locked
phone can load it.
