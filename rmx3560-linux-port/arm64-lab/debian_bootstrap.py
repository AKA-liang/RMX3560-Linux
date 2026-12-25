"""Create a fresh, private QEMU-only Debian root disk using the signed installer."""
import base64
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import time

from build import HERE, OUT, archive, checked, digest
from debian_mirror import CACHE, EXTRAS
from test_boot import QEMU
from verify_thermal import ARTIFACT

ROOT_DISK = CACHE / "server.ext4"
RECEIPT = CACHE / "server-install.json"
CONSOLE = OUT / "debian-install.log"
ACCESS = Path(os.environ["LOCALAPPDATA"]) / "RMX3560-Linux" / "debian-lab"
PRIVATE = ACCESS / "lab_ed25519"
HOSTS = ACCESS / "known_hosts"


def public_key():
    ACCESS.mkdir(parents=True, exist_ok=True)
    if not PRIVATE.exists():
        subprocess.run(["ssh-keygen.exe", "-q", "-t", "ed25519", "-N", "", "-C", "qemu-lab",
                        "-f", PRIVATE], stdin=subprocess.DEVNULL, check=True)
    return subprocess.check_output(["ssh-keygen.exe", "-y", "-f", PRIVATE], stdin=subprocess.DEVNULL)


def make_initrd(target):
    source = checked(CACHE.parent / "inputs/debian-initrd-alt.gz",
                     "f4a107c98f557563d7129926a2c5314889cc5f1a2561d9a0b4eb916d749e6a1c")
    overlay = {"lab-init": (stat.S_IFREG | 0o755, (HERE / "debian-init").read_text("utf-8").encode(), 0, 0),
               "lab-key": (stat.S_IFREG | 0o644, public_key(), 0, 0),
               "lab-packages": (stat.S_IFREG | 0o644, ",".join(EXTRAS).encode(), 0, 0)}
    with target.open("xb") as f:
        f.write(source.read_bytes())
        f.write(bytes(-f.tell() % 4))
        f.write(archive(overlay))


def main():
    if ROOT_DISK.exists():
        raise FileExistsError("Lab already installed. Keep existing disk and use the service test.")
    OUT.mkdir(exist_ok=True)
    mirror = CACHE / "mirror.tar"
    receipt = json.loads((CACHE / "mirror.json").read_text())
    checked(mirror, receipt["sha256"])
    mke2fs = Path(shutil.which("mke2fs.exe") or "mke2fs.exe").resolve(strict=True)
    kernel = checked(ARTIFACT / "Image", "94195872de6b4291a6a0bc72ef02b9dc7c19129bd902f579408813d65ed70890")
    with tempfile.TemporaryDirectory(dir=CACHE) as work:
        target = Path(work) / "root.ext4"
        with target.open("xb") as f:
            f.truncate(3 * 1024**3)
        subprocess.run([mke2fs, "-q", "-t", "ext4", "-b", "4096", "-I", "256", "-L", "LABROOT", target.name],
                       env=dict(os.environ, MKE2FS_CONFIG=str(mke2fs.with_suffix(".conf"))), cwd=work, check=True)
        initrd = Path(work) / "install.gz"
        make_initrd(initrd)
        args = [QEMU, "-machine", "virt,gic-version=3", "-cpu", "cortex-a76", "-smp", "3",
                "-m", "2048", "-display", "none", "-nodefaults", "-no-reboot", "-nic", "none",
                "-serial", "file:" + CONSOLE.as_posix(), "-monitor", "none", "-kernel", kernel,
                "-initrd", initrd.name, "-append", "console=ttyAMA0 rdinit=/lab-init panic=2 loglevel=4",
                "-drive", "if=none,id=root,format=raw,file=root.ext4",
                "-device", "virtio-blk-device,drive=root,serial=labroot",
                "-drive", "if=none,id=cache,format=raw,file=../mirror.tar,readonly=on",
                "-device", "virtio-blk-device,drive=cache,serial=labmirror",
                "-device", "virtio-rng-device"]
        CONSOLE.write_bytes(b"")
        start = time.monotonic()
        print("QEMU: Debian installation started", CONSOLE, flush=True)
        subprocess.run(args, cwd=work, timeout=3600, check=True)
        text = CONSOLE.read_text("utf-8", errors="replace")
        if ("DEBIAN_INSTALLED" not in text or "Power down" not in text or
                "INSTALL_FAIL" in text or "Kernel panic" in text):
            if "LAB_HOST_KEY" in text and "Power down" in text:
                recovery = CACHE / ("staged-" + Path(work).name + ".ext4")
                target.rename(recovery)
                print("Retained incomplete guest volume for diagnosis:", recovery)
            raise RuntimeError("\n".join(s for s in text.splitlines()[-20:] if not s.startswith("LAB_HOST_KEY")))
        key = re.search(r"^LAB_HOST_KEY (ssh-ed25519 [a-zA-Z0-9+/=]+)", text, re.M)
        if not key or len(base64.b64decode(key[1].split()[1])) != 51:
            raise ValueError("missing verified guest host key")
        HOSTS.write_text("rmx-virt " + key[1] + "\n", encoding="ascii")
        target.rename(ROOT_DISK)
        report = dict(installer_image=digest(kernel), console_sha256=digest(CONSOLE),
                      seconds=round(time.monotonic()-start), mirror=receipt, first_disk_sha256=digest(ROOT_DISK))
        RECEIPT.write_text(json.dumps(report, indent=2) + "\n", "utf-8")
        print("PASS: ARM64 Debian installed on private virtio disk", ROOT_DISK)


if __name__ == "__main__":
    main()
