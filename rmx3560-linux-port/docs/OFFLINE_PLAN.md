# Offline work queue

The 2026-12-25 [project state](../../docs/PROJECT_STATE.md) supersedes the
original queue below. Network downloads and necessary phone checks were
authorized. The kernel builds, virtual Debian server, 39 thermal definitions,
USB simulation and post-reset boot observations are complete. Remaining
hardware work depends on accepted boot permission, real memory reservations,
PMIC calibration, charging policy and measured UFS, USB and network behavior.
The computer runs these builds under MSYS2 and the server under ARM64 QEMU.

## Historical plan

This plan separates work that can be done now from work that requires authorized execution on the phone. It does not authorize any bootloader bypass, signing change, unlock or write.

## Now — no phone state change required

1. **Source baseline (M1)**
   - Finish fetching official `master` commit `84cca…` into `sources/realme-AndroidU-kernel-source`; verify blob integrity.
   - Record whether `oplus6895_21641/cust.dtsi` is generated or sourced elsewhere.
   - Audit the community `v4lkyr/kernel_rmx3560` branches only as a lead; keep official and community files separately labeled.
2. **Build prerequisites**
   - Choose a reproducible Linux-capable build environment (native Linux/VM/container is preferable; current Windows has no gcc/make/docker/WSL installed).
   - Pin compiler/binutils and build command; first target is a DTB/DTBO compile check, then kernel build.
   - Preserve running config, vendor DTB/DTBO, module list/dependency as golden references.
3. **RMX3560 board description**
   - Extract the 21641-specific nodes from official DTS into a concise hardware map (no calibration values copied to unrelated targets).
   - Compare with the qqcandy 6.18 device tree by subsystem. Initial priority: UFS at `112b0000`, USB MTU3 `11201000`, memory reservation (12 GB SKU, 47 mblocks), PMIC/charger/fuel gauge, LVTS/realme temp, Wi-Fi/conn.
   - Do not copy qqcandy battery curve (BLP933 reference), UART GPIO90/91 or display GPIO119.
4. **Kernel feature delta**
   - Current 5.10.209 config: present `CGROUPS`, `OVERLAY_FS`, `VETH`, `NET_NS`; disabled `PID_NS`, `USER_NS`, `CGROUP_PIDS`, `CGROUP_DEVICE`, `BRIDGE_NETFILTER`, `DEVTMPFS`, `FHANDLE`.
   - Separate minimal-headless bring-up requirements from final Docker requirements. Do not promise systemd/Docker on the stock kernel.

## Gated — only after legitimate boot path and recovery validation

- Verify hardware still locked/green and obtain a supported unlock or authorized temporary boot path. No method is currently verified for RMX3560 F.40.
- Keep a short, attended test window; prefer temporary boot over flashing; do not switch to B slot (reported unbootable).
- First headless exit criteria: readable boot log, USB gadget/network response, correct RAM, read-only UFS enumeration, battery/charger temperature protection and clean poweroff.
- After that: Debian ARM64 userspace, SSH, then persistent network, reboot tests, charging safety, sustained thermal testing, then optional Docker kernel work. Never unattended charging before protection is validated.

## Open evidence gates

| Gate | Status |
|---|---|
| Unlock ability from bootloader | unknown; bootloader fastboot not enumerated; fastbootd says query unsupported |
| Official unlock channel | Deep Testing rejects this model; no verified alternative |
| Verified restore path after custom boot | not tested; B slot reported unbootable |
| RMX3560-specific mainline DTS | not present upstream; must be authored/adapted |
| Exact 5.10.209 vendor source | not confirmed; public snapshot is 5.10.168 for RMX3562 14.0.0.100 |
