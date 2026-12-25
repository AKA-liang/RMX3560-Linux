"""Test ARM64 guests with optional temporary virtio storage and local port forwarding."""
import argparse
import http.client
import json
import socket
import subprocess
import time

from build import ROOT, OUT, KERNEL, digest

QEMU = ROOT / "tools/arm64-lab/qemu-system-aarch64.exe"


def check(mode, *, server_image=None, disk=None):
    if server_image is not None:
        expected = "6.18.0"
        kernel, ram = server_image, OUT / ("initramfs-" + mode + ".cpio.gz")
        net = "server"
    elif mode.startswith("rmx-usb-mainline"):
        kind, expected = "mainline-rmx-usb", "6.18.0"
    elif mode.startswith("rmx-mainline"):
        kind, expected = "mainline-rmx", "6.18.0"
    elif mode.startswith("mainline"):
        kind, expected = "mainline", "6.18.0"
    elif mode.startswith("built"):
        kind, expected = "built", "5.10.168"
    elif mode.startswith("f40"):
        kind, expected = "f40", KERNEL
    else:
        kind, expected = "debian", "6.12.117+deb13-arm64"
    if server_image is None:
        net = {"f40-local": None, "f40-usb": "usb", "debian-virtio": "virtio",
               "built-local": None, "built-usb": "usb", "mainline-local": None,
               "rmx-mainline-local": None, "rmx-usb-mainline-local": None}[mode]
        kernel, ram = OUT / ("Image-" + kind), OUT / ("initramfs-" + kind + ".cpio.gz")
    serial = OUT / (mode + ".log")
    report = OUT / (mode + ".json")
    args = [str(QEMU), "-machine", "virt,gic-version=3", "-cpu", "cortex-a76",
            "-smp", "2", "-m", "1024", "-display", "none", "-nodefaults", "-no-reboot",
            "-monitor", "none", "-serial", "file:" + serial.name,
            "-kernel", str(kernel), "-initrd", ram.name, "-append",
            "console=ttyAMA0 earlycon=pl011,mmio,0x9000000 rdinit=/init panic=2 loglevel=7 lab.nic=" + (net or "none")]
    if disk is not None:
        access = "on" if mode == "server-restore" else "off"
        args += ["-drive", f"if=none,id=data,format=raw,file={disk.relative_to(OUT).as_posix()},readonly={access}",
                 "-device", "virtio-blk-device,drive=data"]
    if net:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        args += ["-netdev", f"user,id=lan,restrict=on,hostfwd=tcp:127.0.0.1:{port}-10.0.2.15:8080"]
        if net == "usb":
            args += ["-device", "qemu-xhci,id=xhci", "-device", "usb-net,bus=xhci.0,netdev=lan"]
        else:
            args += ["-device", "virtio-net-device,netdev=lan"]
    else:
        args += ["-nic", "none"]
    serial.write_bytes(b"")
    results = dict(mode=mode, passed=False, kernel_sha256=digest(kernel), ramdisk_sha256=digest(ram),
                   board_served=None,
                   host_http=None, emulator=subprocess.check_output([QEMU, "--version"], text=True).splitlines()[0])
    report.write_text(json.dumps(results, indent=2), "utf-8")
    with subprocess.Popen(args, cwd=OUT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as proc:
        try:
            start = time.monotonic()
            while proc.poll() is None:
                if time.monotonic() - start > 65:
                    raise TimeoutError("guest did not shut down")
                if net and not results["board_served"] and b"LAB_HTTP_OK" in serial.read_bytes():
                    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
                    try:
                        board_request = bool(results["host_http"])
                        conn.request("GET", "/board.json" if board_request else "/health.json")
                        response = conn.getresponse()
                        if response.status == 200:
                            body = response.read()
                            if board_request:
                                results["board_served"] = body == (OUT / "board.json").read_bytes()
                            else:
                                results["host_http"] = json.loads(body)
                    except (OSError, http.client.HTTPException):
                        pass
                    finally:
                        conn.close()
                time.sleep(0.15)
        finally:
            if proc.poll() is None:
                proc.kill()
            err = proc.communicate()[1].decode(errors="replace")
    lines = serial.read_text("utf-8", errors="replace")
    expected_health = dict(target="RMX3560", board=21641, platform="qemu-virt", kernel=expected, pid=1, status="ok")
    results.update(returncode=proc.returncode, stderr=err, log_sha256=digest(serial))
    results["checks"] = {
        "pid1": f"LAB_INIT pid=1 arch=aarch64 kernel={expected}" in lines,
        "guest_http": any(json.loads(s.split("LAB_HTTP_OK ", 1)[1]) == expected_health
                          for s in lines.splitlines() if "LAB_HTTP_OK " in s),
        "shutdown": "LAB_DONE" in lines and "Power down" in lines and proc.returncode == 0,
        "no_panic": "Kernel panic" not in lines and "LAB_FAIL" not in lines,
    }
    if net:
        results["checks"]["host_http"] = results["host_http"] == expected_health
        results["checks"]["host_board_matches"] = results["board_served"] is True
    if disk is not None:
        marker = "LAB_RESTORED" if mode == "server-restore" else "LAB_SAVED"
        results["checks"]["ext4"] = marker in lines and "LAB_UNMOUNTED" in lines
        results["checks"]["cgroup2_pids"] = "LAB_CGROUP2_OK" in lines
        results["checks"]["namespaces"] = "LAB_NAMESPACES_OK" in lines
        results["board_sha256"] = digest(OUT / "board.json")
        results["disk_sha256"] = digest(disk)
    results["passed"] = all(results["checks"].values())
    report.write_text(json.dumps(results, indent=2) + "\n", "utf-8")
    print(mode, results["checks"], results["host_http"])
    if not results["passed"]:
        print(err, "\n".join(lines.splitlines()[-16:]))
        return False
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("modes", nargs="*", default=["f40-local", "f40-usb", "debian-virtio", "built-local", "built-usb", "mainline-local", "rmx-mainline-local", "rmx-usb-mainline-local"])
    args = parser.parse_args()
    raise SystemExit(0 if all([check(mode) for mode in args.modes]) else 1)
