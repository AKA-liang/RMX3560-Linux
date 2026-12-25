"""Isolated ARM64 Debian, SSH, Nginx and Docker integration on a disposable disk."""
import argparse
import http.client
import json
from pathlib import Path
import secrets
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time

from build import HERE, OUT, add_lab_modules, archive, checked, digest, guest_files
from debian_bootstrap import CACHE, HOSTS, PRIVATE, RECEIPT, ROOT_DISK
from test_boot import QEMU
from verify_thermal import THERMAL_SERVER, check_kernel, require


def server_image(folder):
    config, symbols = check_kernel(folder)
    required = (HERE.parent / "configs/rmx3560-server-6.18.fragment").read_text().splitlines()
    for line in required:
        if line.startswith("CONFIG_"):
            require(line in config, "missing server option " + line)
    for name in ("USER_NS", "PID_NS", "MEMCG", "CGROUP_PIDS", "CGROUP_BPF", "SECCOMP",
                 "DEVTMPFS_MOUNT", "EXT4_FS", "VIRTIO_NET", "VIRTIO_BLK"):
        require("CONFIG_" + name + "=y" in config, "missing built-in " + name)
    require({"ovl_init", "veth_init", "nft_nat_module_init", "br_init"} <= symbols,
            "missing container driver")
    return folder / "Image"


def fixture(usb=False, kernel=None):
    # The first boot alone installs the root-owned Docker check in a temporary copy.
    files = guest_files(CACHE.parent / "inputs")
    files.pop("www/board.json")
    files["new"] = (stat.S_IFDIR | 0o755, b"", 0, 0)
    for cmd in ("ln", "cp", "mkdir", "switch_root"):
        files["bin/" + cmd] = (stat.S_IFLNK | 0o777, b"busybox", 0, 0)
    for name, source in (("init", "debian-test-init"), ("container-check", "container-check"),
                         ("container-check.service", "container-check.service")):
        mode = 0o644 if name.endswith(".service") else 0o755
        files[name] = (stat.S_IFREG | mode, (HERE / source).read_text("utf-8").encode(), 0, 0)
    if usb:
        add_lab_modules(files, kernel, ("usbnet.ko", "cdc_ether.ko", "cdc_ncm.ko", "dummy_hcd.ko"))
        for name, mode in (("usb-check", 0o755), ("usb-check.service", 0o644)):
            files[name] = (stat.S_IFREG | mode, (HERE / name).read_text("utf-8").encode(), 0, 0)
    return archive(files)


def ssh_args(port):
    return ["ssh.exe", "-F", "NUL", "-i", str(PRIVATE), "-p", str(port),
            "-o", "HostKeyAlias=rmx-virt", "-o", "StrictHostKeyChecking=yes",
            "-o", 'UserKnownHostsFile="' + HOSTS.as_posix() + '"', "-o", "GlobalKnownHostsFile=none",
            "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none", "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=6", "-o", "LogLevel=ERROR", "lab@127.0.0.1"]


def ssh(port, command, timeout=24):
    result = subprocess.run(ssh_args(port) + [command], capture_output=True, text=True,
                            timeout=timeout, stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace")
    if result.returncode:
        raise RuntimeError("guest SSH " + str(result.returncode) + ": " + result.stderr.strip()[:300])
    return result.stdout.strip()


def health(port):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        connection.request("GET", "/health.json")
        reply = connection.getresponse()
        if reply.status != 200 or not reply.getheader("Server", "").startswith("nginx"):
            raise ValueError("Nginx did not serve health.json")
        return json.loads(reply.read())
    finally:
        connection.close()


def boot(work, kernel, stage, token, smoke, usb=False):
    label = "debian-" + stage
    serial = OUT / (label + ".log")
    serial.write_bytes(b"")
    with socket.socket() as s1, socket.socket() as s2:
        for sock in (s1, s2):
            sock.bind(("127.0.0.1", 0))
        sp, hp = s1.getsockname()[1], s2.getsockname()[1]
    ports = f"hostfwd=tcp:127.0.0.1:{sp}-10.0.2.15:22,hostfwd=tcp:127.0.0.1:{hp}-10.0.2.15:80"
    cmdline = "root=/dev/vda rw rootwait console=ttyAMA0 systemd.show_status=yes panic=3 loglevel=5"
    if smoke:
        cmdline += " systemd.mask=docker.service systemd.mask=docker.socket"
    args = [QEMU, "-machine", "virt,gic-version=3", "-cpu", "cortex-a76", "-smp", "3", "-m", "2048",
            "-nodefaults", "-no-reboot", "-display", "none", "-monitor", "none",
            "-serial", "file:" + serial.as_posix(), "-kernel", kernel, "-append", cmdline,
            "-netdev", "user,id=lan,restrict=on," + ports, "-device", "virtio-net-device,netdev=lan",
            "-drive", "if=none,id=root,format=raw,file=work.ext4",
            "-device", "virtio-blk-device,drive=root,serial=rmxcheck", "-device", "virtio-rng-device"]
    if stage == "first":
        (work / "fixture.gz").write_bytes(fixture(usb, kernel))
        args += ["-initrd", "fixture.gz"]
    start = time.monotonic()
    report = {"stage": stage, "kernel_sha256": digest(kernel), "fixture": stage == "first"}
    last_error = ""
    print("Starting", label, "SSH", sp, "HTTP", hp, flush=True)
    with subprocess.Popen(args, cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.PIPE) as vm:
        try:
            while vm.poll() is None and time.monotonic() - start < 320:
                if "ssh" not in report:
                    try:
                        data = ssh(sp, "id -un; uname -m; uname -r; cat /etc/debian_version; cat /proc/1/comm; "
                                  "findmnt -n -o FSTYPE /; systemctl is-active ssh || :; "
                                  "dpkg-query -W -f='${Package}=${Version}\\n' openssh-server nginx docker.io")
                        report["ssh"] = data.splitlines()
                        print("SSH", report["ssh"], flush=True)
                    except (RuntimeError, subprocess.TimeoutExpired) as error:
                        last_error = str(error)[:240]
                if "http" not in report:
                    try:
                        report["http"] = health(hp)
                        print("Nginx", report["http"], flush=True)
                    except (OSError, http.client.HTTPException, ValueError) as error:
                        if "ssh" in report:
                            last_error = str(error)
                if "ssh" in report and "http" in report:
                    break
                time.sleep(2)
            if "ssh" not in report or "http" not in report:
                raise RuntimeError("missing services, last failure: " + last_error)
            if report["ssh"][:7] != ["lab", "aarch64", "6.18.0", "13.8", "systemd", "ext4", "active"]:
                raise ValueError("unexpected guest")
            if report["http"] != dict(target="RMX3560", platform="qemu-virt", service="nginx"):
                raise ValueError("wrong HTTP content")
            if stage == "shell":
                services = ssh(sp, "for n in $(seq 1 45); do systemctl -q is-active docker && break; "
                               "systemctl -q is-failed docker && break; sleep 1; done; "
                               "systemctl is-active ssh nginx docker", timeout=60).splitlines()
                require(services == ["active"] * 3, "Debian services unavailable")
                report["interactive_services"] = services
                print(f"Local Nginx: http://127.0.0.1:{hp}/health.json", flush=True)
                print("Private Debian lab. Type exit to shut down and keep the disk.", flush=True)
                if sys.stdin.isatty():
                    session = subprocess.run(ssh_args(sp))
                else:
                    commands = sys.stdin.buffer.read().replace(b"\r\n", b"\n")
                    session = subprocess.run(ssh_args(sp) + ["bash -s"], input=commands)
                if session.returncode == 255 or (session.returncode and not sys.stdin.isatty()):
                    raise RuntimeError(f"lab shell exited with status {session.returncode}")
            elif not smoke:
                probe = ssh(sp, "for n in $(seq 1 90); do test -f /run/lab-container.ok && break; "
                            "systemctl -q is-failed rmx-container-check && break; sleep 2; done; "
                            "systemctl is-active ssh nginx docker rmx-container-check; "
                            "cat /run/lab-engine /run/lab-container.ok 2>/dev/null || :",
                            timeout=240).splitlines()
                print("Docker", probe, flush=True)
                if probe != ["active"] * 4 + ["overlay2 2", "RMX_CONTAINER_OK"]:
                    raise ValueError("container probe failed")
                report["container"] = probe
                if usb:
                    cable = ssh(sp, "for n in $(seq 1 90); do test -f /run/lab-usb.ok && break; "
                                "systemctl -q is-failed rmx-usb-check && break; sleep 2; done; "
                                "systemctl is-active rmx-usb-check; "
                                "cat /run/lab-usb.ok 2>/dev/null || :", timeout=210).splitlines()
                    print("Virtual USB", cable, flush=True)
                    require(cable == ["active", "ecm HTTP_OK SSH_HOST_KEY_OK", "ncm HTTP_OK SSH_HOST_KEY_OK"],
                            "guest USB test failed")
                    report["simulated_usb"] = cable
            if stage == "second":
                if ssh(sp, "cat ~/lab-marker") != token:
                    raise ValueError("lost disk marker")
                report["persistence"] = "read"
            elif stage != "shell":
                ssh(sp, "printf '%s\\n' " + token + " >~/lab-marker && sync")
                report["persistence"] = "wrote"
        finally:
            # Shut down the guest even when an integration assertion fails.
            if vm.poll() is None and "ssh" in report:
                try:
                    ssh(sp, "sync && touch ~/stop-qemu")
                    vm.wait(timeout=130)
                except (RuntimeError, subprocess.TimeoutExpired) as error:
                    print("Guest shutdown request failed:", error)
            if vm.poll() is None:
                vm.kill()
            err = vm.communicate()[1].decode(errors="replace")
            if err:
                print("QEMU stderr", err[-400:])
    log = serial.read_text("utf-8", errors="replace")
    if vm.returncode or "Power down" not in log or "Kernel panic" in log:
        raise RuntimeError("guest did not power down cleanly")
    report.update(seconds=round(time.monotonic()-start), console_sha256=digest(serial), clean_shutdown=True)
    return report


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--smoke", action="store_true", help="single boot with SSH and Nginx, no Docker")
    mode.add_argument("--shell", action="store_true", help="SSH into a persistent private copy, exit to stop")
    mode.add_argument("--usb", action="store_true", help="also test simulated ECM and NCM on the private copy")
    parser.add_argument("--kernel-dir", type=Path, default=THERMAL_SERVER)
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    folder = args.kernel_dir.resolve()
    kernel = server_image(folder)
    base = json.loads(RECEIPT.read_text("utf-8"))
    checked(ROOT_DISK, base["first_disk_sha256"])
    if args.shell:
        work = CACHE / "interactive"
        work.mkdir(exist_ok=True)
        disk = work / "work.ext4"
        if not disk.exists():
            with tempfile.TemporaryDirectory(dir=work) as tmp:
                first = Path(tmp) / "copy.ext4"
                shutil.copyfile(ROOT_DISK, first)
                checked(first, base["first_disk_sha256"]).rename(disk)
        if disk.is_symlink() or disk.samefile(ROOT_DISK):
            raise ValueError("interactive mode needs a separate disk")
        result = boot(work, kernel, "shell", None, False)
        (OUT / "debian-shell.json").write_text(json.dumps(result, indent=2) + "\n", "utf-8")
        print("Guest shut down. Local disk:", disk)
        return
    stages = ["smoke"] if args.smoke else ["first", "second"]
    with tempfile.TemporaryDirectory(dir=CACHE) as temp:
        work = Path(temp)
        shutil.copyfile(ROOT_DISK, work / "work.ext4")
        token = secrets.token_hex(12)
        reports = [boot(work, kernel, stage, token, args.smoke, args.usb) for stage in stages]
    name = "debian-smoke.json" if args.smoke else "debian-server.json"
    (OUT / name).write_text(json.dumps(reports, indent=2) + "\n", "utf-8")
    print("PASS:", stages)


if __name__ == "__main__":
    main()
