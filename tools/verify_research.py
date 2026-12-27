"""Offline check of RMX3560 files and saved lab evidence. Python 3.10+."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PORT = ROOT / "rmx3560-linux-port"
RESULT = PORT / "artifacts/mainline-6.18.0-rmx-thermal-server-20261225"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def stream_hash(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()


def digest(path):
    with path.open("rb") as stream:
        return stream_hash(stream)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def verify_manifest(folder, base, with_images):
    entries = {}
    for row in (folder / "SHA256SUMS").read_text(encoding="utf-8-sig").splitlines():
        sha, name = row.split(maxsplit=1)
        path = (base / name).resolve()
        require(path.is_relative_to(ROOT) and name not in entries, name)
        entries[name] = sha
        if not with_images and name in ("Image", "System.map"):
            continue
        require(digest(path) == sha, f"Hash mismatch: {path}")
    return entries


def verify_lab(kernel_hash):
    runs = read(RESULT / "DEBIAN_VALIDATION.json")
    require([(r["stage"], r["persistence"]) for r in runs] ==
            [("first", "wrote"), ("second", "read")], "Persistence evidence")
    for r in runs:
        require(r["kernel_sha256"] == kernel_hash and r["clean_shutdown"], r["stage"])
        require(r["http"]["platform"] == "qemu-virt" and r["http"]["service"] == "nginx", "HTTP")
        require(r["ssh"][1:4] == ["aarch64", "6.18.0", "13.8"], "SSH identity")
        require("RMX_CONTAINER_OK" in r["container"], "Container")
        for mode in ("ecm", "ncm"):
            require(f"{mode} HTTP_OK SSH_HOST_KEY_OK" in r["simulated_usb"], mode)
    valid, fault = [read(RESULT / f"THERMAL_{name}.json") for name in ("PMIC", "TIMEOUT")]
    for r in (valid, fault):
        require(r["kernel_sha256"] == kernel_hash, "Thermal kernel")
    normal = valid["observed_millidegrees"]
    require(len(normal) == 14 and normal["ntc_invalid"] == "unavailable", "Invalid sample")
    require(sum(v != "unavailable" for v in normal.values()) == 13, "Thermal channels")
    require(fault["observed_millidegrees"] == dict(normal, chargeric_temp_ntc="unavailable"),
            "Timeout isolation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--with-images", action="store_true", help="also require all Image and System.map files")
    modes.add_argument("--archives", type=Path, help="directory of eight build ZIPs to check without extracting")
    args = parser.parse_args()
    subprocess.run([sys.executable, "-I", "-B", str(PORT / "scripts/verify_mainline_dtb.py")],
                   check=True)
    verify_manifest(PORT / "dts", PORT, True)
    builds = sorted((PORT / "artifacts").glob("*/SHA256SUMS"))
    require(len(builds) == 8, "Expected eight build manifests")
    hashes = {}
    for manifest in builds:
        folder = manifest.parent
        hashes[folder] = verify_manifest(folder, folder, args.with_images)
        require({"Image", "kernel.config", "System.map"} <= hashes[folder].keys(), folder)
        if args.archives:
            with zipfile.ZipFile(args.archives / (folder.name + ".zip")) as archive:
                require(sorted(archive.namelist()) == ["Image", "System.map"], folder)
                for name in archive.namelist():
                    with archive.open(name) as stream:
                        require(stream_hash(stream) == hashes[folder][name], f"{folder.name}/{name}")
    changes = ROOT / "docs/archive/source-deltas"
    for delta in read(changes / "verified.json"):
        require(digest(changes / delta["diff"]) == delta["diff_sha256"], delta["tree"])
    lab = PORT / "arm64-lab"
    kernel_args = ["--archives", str(args.archives.resolve())] if args.archives else []
    if args.with_images:
        kernel_args = ["--with-images"]
    for script, options in (("board.py", ["--check"]), ("thermal_board.py", []),
                            ("verify_connectivity.py", []), ("verify_thermal.py", kernel_args)):
        subprocess.run([sys.executable, "-E", "-s", "-B", str(lab / script), *options], check=True)
    verify_lab(hashes[RESULT]["Image"])
    print("PASS: device trees, 8 build manifests, source diffs, 2 saved Debian runs and thermal evidence")
    print("Image and System.map:", "verified" if args.with_images or args.archives else "skipped")


if __name__ == "__main__":
    main()
