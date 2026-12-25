"""Two independent QEMU boots. Only the private ext4 image carries board.json across boots."""
import json
import os
import shutil
import stat
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from build import ROOT, OUT, archive, digest, guest_files
from test_boot import check
from verify_thermal import ARTIFACT, check_kernel


def main():
    check_kernel(ARTIFACT)
    kernel = ARTIFACT / "Image"
    formatter = Path(shutil.which("mke2fs.exe") or "mke2fs.exe").resolve(strict=True)
    files = guest_files(ROOT / "tools/arm64-lab/inputs")
    checks = Path(__file__).with_name("server-checks").read_text("utf-8").encode()
    files["server-checks"] = (stat.S_IFREG | 0o444, checks, 0, 0)
    files["seed.json"] = files.pop("www/board.json")
    files["disk"] = (stat.S_IFDIR | 0o755, b"", 0, 0)
    files["www/board.json"] = (stat.S_IFLNK | 0o777, b"/disk/board.json", 0, 0)
    with TemporaryDirectory(dir=OUT) as temp:
        disk = Path(temp) / "data.img"
        with disk.open("xb") as f:
            f.truncate(32 * 1024 * 1024)
        env = dict(os.environ, MKE2FS_CONFIG=str(formatter.with_suffix(".conf")))
        subprocess.run([formatter, "-q", "-t", "ext4", "-b", "4096", "-I", "256", disk.name],
                       cwd=temp, env=env, check=True)
        reports = []
        for mode in ("server-save", "server-restore"):
            before = digest(disk)
            (OUT / ("initramfs-" + mode + ".cpio.gz")).write_bytes(archive(files))
            if not check(mode, server_image=kernel, disk=disk):
                raise SystemExit(1)
            report = json.loads((OUT / (mode + ".json")).read_text("utf-8"))
            report["disk_before_sha256"] = before
            if (report["disk_sha256"] == before) != (mode == "server-restore"):
                raise RuntimeError("unexpected virtual disk change")
            reports.append(report)
            files.pop("seed.json", None)
    if reports[0]["disk_sha256"] != reports[1]["disk_before_sha256"]:
        raise RuntimeError("virtual disk changed between boots")
    (OUT / "server.json").write_text(json.dumps(reports, indent=2) + "\n", "utf-8")
    print("PASS: two boots, ext4 persisted, read-only second boot, guest and host HTTP")


if __name__ == "__main__":
    main()
