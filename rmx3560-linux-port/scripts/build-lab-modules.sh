#!/usr/bin/env bash
# Build laboratory modules only. Never install them into the host or the phone.
set -euo pipefail
port="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
src="$port/../sources/mt6895-mainline-6.18"
ob="$(cd "$port/../sources/mt6895-mainline-build" && pwd)"
artifact="$port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225"
lab="$port/arm64-lab/out/lab-modules"
mkdir -p "$lab"
cmp "$artifact/Image" "$ob/arch/arm64/boot/Image"
cmp "$artifact/kernel.config" "$ob/.config"
test -s "$ob/vmlinux.symvers"

# Compile the matching kernel sources and one memory-only test provider.
# None of these modules is installed into the persistent Debian disk.
cp "$src/drivers/nvmem/rmem.c" "$port/arm64-lab/lab_adc.c" "$lab/"
cp "$src/drivers/usb/gadget/udc/dummy_hcd.c" "$lab/"
for module in usbnet cdc_ether cdc_ncm; do
    cp "$src/drivers/net/usb/$module.c" "$lab/"
done
echo 'obj-m := dummy_hcd.o usbnet.o cdc_ether.o cdc_ncm.o rmem.o lab_adc.o' > "$lab/Kbuild"
args=(-C "$src" -j6 O="$ob" ARCH=arm64 LLVM=1 LD="ld.lld -m aarch64linux")
make "${args[@]}" modules_prepare
extra=()
if [[ ! -s "$ob/Module.symvers" ]]; then
    # An Image-only build exports its in-tree symbols as vmlinux.symvers.
    extra+=("KBUILD_EXTRA_SYMBOLS=$ob/vmlinux.symvers")
fi
make "${args[@]}" M="$lab" "${extra[@]}" modules
cd "$lab"
sha256sum dummy_hcd.ko usbnet.ko cdc_ether.ko cdc_ncm.ko rmem.ko lab_adc.ko | tr '*' ' ' > SHA256SUMS
sha256sum "$artifact/Image" | cut -d' ' -f1 > kernel.sha256
cat SHA256SUMS
