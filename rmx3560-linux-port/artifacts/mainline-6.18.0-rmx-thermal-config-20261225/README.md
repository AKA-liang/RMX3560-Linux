# 6.18.0 RMX thermal baseline

This preserves the local 10:05 Image before enabling NVMEM_MTK_DEVINFO.
Its embedded configuration enables MTK_SOC_THERMAL_LVTS but omits the
provider needed for all three LVTS calibration cells. Use this build
only as a comparison for the [thermal checks](../../arm64-lab/verify_thermal.py).

The [two-boot validation](QEMU_VALIDATION.json) used QEMU virt, temporary
virtio storage, a restricted virtual NIC and a BusyBox initramfs. Both
HTTP responses matched. The second boot used a read-only disk without a
copy of the seed file in its initramfs. These tests exercise generic Linux
functions. The virtual machine does not expose the actual sensor hardware
or use the RMX3560 device tree.
