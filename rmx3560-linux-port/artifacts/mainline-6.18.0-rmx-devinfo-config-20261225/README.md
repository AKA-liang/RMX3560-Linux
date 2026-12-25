# 6.18.0 RMX3560 LVTS calibration dependency

Built on 2026-12-25 with the [pinned MT6895 fork](../../docs/MAINLINE_BASELINE.md),
MSYS Clang and LLD 23.1.8. This is an ARM64 kernel for offline testing.
It has no phone boot packaging or authorization.

The 52,263,424-byte Image and the [previous build](../mainline-6.18.0-rmx-thermal-config-20261225/README.md)
have equal lengths but different hashes. Only CONFIG_NVMEM_MTK_DEVINFO
changed between the two configurations. [SHA256SUMS](SHA256SUMS) covers
the new Image, configuration and System.map.

## Reproduce the incremental change

Use the existing MSYS shell with /usr/bin on PATH, from the extracted
mt6895-mainline-6.18 directory and a populated sibling build directory
using the previous thermal configuration. Build timestamps can change
the Image hash.

```sh
export KBUILD_BUILD_USER=rmx3560-port KBUILD_BUILD_HOST=offline
ob="$(cd ../mt6895-mainline-build && pwd)"
scripts/config --file "$ob/.config" -e NVMEM_MTK_DEVINFO
make ARCH=arm64 LLVM=1 LD="ld.lld -m aarch64linux" O="$ob" olddefconfig
make -j8 ARCH=arm64 LLVM=1 LD="ld.lld -m aarch64linux" O="$ob" Image
```

The first attempt without the explicit linker emulation failed while linking
the ARM64 vDSO. The command above completed successfully. The checker
compares the configuration embedded in Image against kernel.config and
checks for the LVTS, devinfo, bus clock and reset symbols in System.map.

## Validation boundary

[Board checks](../../dts/mainline/BUILD_VALIDATION.md) compare the
candidate DTB and F.40 hardware description. The three calibration regions
span 28 words in total. The highest end offset is 840 bytes, requiring at
least 210 words in the bootloader devinfo payload. Its availability and
contents on this board are unknown.

[QEMU checks](QEMU_VALIDATION.json) run on virtual hardware using a virtual
device tree. See the [reproduction steps](../../arm64-lab/README.md).
The guest uses BusyBox and virtio. The virtual machine cannot validate
MT6895 thermals, physical storage, charging, USB or Wi-Fi. Logs include
connectivity initialization failures, missing regulatory data and flash
suspend warnings. Do not install these files on a handset.
