# ARM64 Debian server baseline

This is the first build for the [Debian integration lab](../../arm64-lab/README.md), compiled on 2026-12-25 from the pinned [MT6895 Linux 6.18 tree](../../docs/MAINLINE_BASELINE.md). See the [later sensor build](../mainline-6.18.0-rmx-thermal-server-20261225/README.md) for the current candidate.

[SHA256SUMS](SHA256SUMS) identifies Image, kernel.config and System.map. Apply [the server configuration](../../configs/rmx3560-server-6.18.fragment) to the preceding [devinfo build](../mainline-6.18.0-rmx-devinfo-config-20261225/README.md). The new configuration enables built-in IPv6, bridge networking, veth, Netfilter and OverlayFS along with cgroup CPU limits. The earlier kernel reached SSH but had no IPv6 interface on the minimal disk and failed Nginx's default preflight. The new build passed with the same unmodified Debian Nginx configuration.

[Installation receipt](DEBIAN_INSTALL.json) covers an isolated ARM64 guest with a private 3 GiB ext4 disk. [Two boots](DEBIAN_VALIDATION.json) verified SSH, HTTP, container execution and clean shutdown in 44 and 40 seconds. The second boot read the first boot's disk marker without an injected initramfs. No service was installed on the phone.
