"""Construct a deterministic in-memory AArch64 test environment from verified inputs."""
import argparse
import gzip
import hashlib
import io
import json
import lzma
import stat
import struct
import subprocess
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "out"
PROFILE = json.loads((HERE.parent / "target/rmx3560-f40.json").read_text("utf-8"))
KERNEL = PROFILE["firmware"]["running_kernel"]


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def checked(path, expected):
    if digest(path) != expected:
        raise ValueError(f"Unexpected input SHA256 for {path.name}")
    return path


def add_lab_modules(files, kernel, modules):
    directory = OUT / "lab-modules"
    checked(kernel, (directory / "kernel.sha256").read_text().strip())
    hashes = dict(row.split()[::-1] for row in (directory / "SHA256SUMS").read_text().splitlines())
    for name in modules:
        payload = checked(directory / name, hashes[name]).read_bytes()
        files[name] = (stat.S_IFREG | 0o644, payload, 0, 0)


def archive(files):
    """Pack a Linux newc archive including explicit nodes for kernels without devtmpfs."""
    buf = bytearray()
    for ino, (name, (mode, data, major, minor)) in enumerate(
        [*files.items(), ("TRAILER!!!", (0, b"", 0, 0))], 1
    ):
        key = name.encode() + b"\0"
        fields = (ino, mode, 0, 0, 2 if stat.S_ISDIR(mode) else 1, 0, len(data),
                  0, 0, major, minor, len(key), 0)
        buf += b"070701" + b"".join(b"%08x" % i for i in fields) + key
        buf += bytes(-len(buf) % 4)
        buf += data
        buf += bytes(-len(buf) % 4)
    buf += bytes(-len(buf) % 512)
    return gzip.compress(bytes(buf), compresslevel=6, mtime=0)


def extract(path, entry):
    return subprocess.check_output(["tar", "-xOf", str(path), entry])


def guest_files(packages):
    bb = checked(packages / "busy9.deb", "c833be48abfa16bc19c4966ec93e289ff1ce5d2f1476cad3a57bd105378cd15c")
    with tarfile.open(fileobj=io.BytesIO(extract(bb, "data.tar.xz")), mode="r:xz") as tf:
        busybox = tf.extractfile("./usr/bin/busybox").read()
    if busybox[:4] != b"\x7fELF" or struct.unpack_from("<H", busybox, 18)[0] != 183:
        raise ValueError("Expected AArch64 userspace")
    files = {d: (stat.S_IFDIR | 0o755, b"", 0, 0)
             for d in "bin dev proc sys tmp lib www".split()}
    for name, dev in {"console": (5, 1), "null": (1, 3), "zero": (1, 5),
                      "random": (1, 8), "urandom": (1, 9), "ttyAMA0": (204, 64)}.items():
        files["dev/" + name] = (stat.S_IFCHR | 0o600, b"", *dev)
    files["bin/busybox"] = (stat.S_IFREG | 0o755, busybox, 0, 0)
    for cmd in "sh mount cat cmp uname tr insmod ip httpd wget sleep poweroff".split():
        files["bin/" + cmd] = (stat.S_IFLNK | 0o777, b"busybox", 0, 0)
    files["init"] = (stat.S_IFREG | 0o755, (HERE / "init").read_text("utf-8").encode(), 0, 0)
    files["www/board.json"] = (stat.S_IFREG | 0o444, (OUT / "board.json").read_bytes(), 0, 0)
    return files


def build(boot, packages, built_image=None, mainline_image=None, rmx_mainline_image=None, rmx_usb_image=None):
    baseline = json.loads((ROOT / "evidence/F40/manifest.json").read_text("utf-8"))
    raw = checked(boot, baseline["ota_partition_sha256"]["boot.img"]).read_bytes()
    if raw[:8] != b"ANDROID!" or struct.unpack_from("<I", raw, 40)[0] != 4:
        raise ValueError("Expected F.40 boot v4")
    size = struct.unpack_from("<I", raw, 8)[0]
    kernel = gzip.decompress(raw[4096:4096 + size])
    if kernel[56:60] != b"ARMd" or KERNEL.encode() not in kernel:
        raise ValueError("Unexpected ARM64 Image or kernel release")
    files = guest_files(packages)
    OUT.mkdir(exist_ok=True)
    (OUT / "Image-f40").write_bytes(kernel)
    (OUT / "initramfs-f40.cpio.gz").write_bytes(archive(files))
    if built_image is not None:
        built = checked(built_image, "0afce7e3a49fb608d690aa10562fe4c3886871a80cbaa846531b7c58329f025c").read_bytes()
        if built[56:60] != b"ARMd" or b"Linux version 5.10.168 (rmx3560-port@offline)" not in built:
            raise ValueError("Unexpected self-built ARM64 Image")
        (OUT / "Image-built").write_bytes(built)
    (OUT / "initramfs-built.cpio.gz").write_bytes((OUT / "initramfs-f40.cpio.gz").read_bytes())
    if mainline_image is not None:
        ml = checked(mainline_image, "254989cfe2d47ced8df1fd6738bfacafceb5bab4974a81ba39e480a27fb978e1").read_bytes()
        if ml[56:60] != b"ARMd" or b"Linux version 6.18.0 (rmx3560-port@offline)" not in ml:
            raise ValueError("Unexpected self-built mainline ARM64 Image")
        (OUT / "Image-mainline").write_bytes(ml)
    (OUT / "initramfs-mainline.cpio.gz").write_bytes((OUT / "initramfs-f40.cpio.gz").read_bytes())
    if rmx_mainline_image is not None:
        rmx_ml = checked(rmx_mainline_image, "46776f7c9a7d87f8eee01e0ccef3fb4317d5eed12a94b55d7d5fb2d1a0fb8f54").read_bytes()
        if rmx_ml[56:60] != b"ARMd" or b"Linux version 6.18.0 (rmx3560-port@offline)" not in rmx_ml:
            raise ValueError("Unexpected RMX-config mainline ARM64 Image")
        (OUT / "Image-mainline-rmx").write_bytes(rmx_ml)
    (OUT / "initramfs-mainline-rmx.cpio.gz").write_bytes((OUT / "initramfs-f40.cpio.gz").read_bytes())
    if rmx_usb_image is not None:
        usb_ml = checked(rmx_usb_image, "bfa215573001fa7efd9e1d70fa7f898126058ada602c8c29276a7709b089ed6b").read_bytes()
        if usb_ml[56:60] != b"ARMd" or b"Linux version 6.18.0 (rmx3560-port@offline)" not in usb_ml:
            raise ValueError("Unexpected RMX USB-config mainline ARM64 Image")
        (OUT / "Image-mainline-rmx-usb").write_bytes(usb_ml)
    (OUT / "initramfs-mainline-rmx-usb.cpio.gz").write_bytes((OUT / "initramfs-f40.cpio.gz").read_bytes())
    deb = checked(packages / "debian-linux-alt", "0c57da85c644612106cba32d3528151c73b752ad72eb0f20b898f677406e5e65")
    ram = checked(packages / "debian-initrd-alt.gz", "f4a107c98f557563d7129926a2c5314889cc5f1a2561d9a0b4eb916d749e6a1c")
    (OUT / "Image-debian").write_bytes(deb.read_bytes())
    for name in ["failover", "net_failover", "virtio_mmio", "virtio_net"]:
        module = lzma.decompress(extract(ram, "*/" + name + ".ko.xz"))
        files["lib/" + name + ".ko"] = (stat.S_IFREG | 0o644, module, 0, 0)
    (OUT / "initramfs-debian.cpio.gz").write_bytes(archive(files))
    for path in sorted(OUT.iterdir()):
        if path.name.startswith(("Image-", "initramfs-")):
            print(digest(path), path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("boot", type=Path)
    parser.add_argument("packages", type=Path)
    parser.add_argument("--built-image", type=Path)
    parser.add_argument("--mainline-image", type=Path)
    parser.add_argument("--rmx-mainline-image", type=Path)
    parser.add_argument("--rmx-usb-image", type=Path)
    args = parser.parse_args()
    build(args.boot, args.packages, args.built_image, args.mainline_image, args.rmx_mainline_image, args.rmx_usb_image)
