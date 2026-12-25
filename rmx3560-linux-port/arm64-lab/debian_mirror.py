"""Prepare a signed Debian trixie arm64 subset for local, networkless debootstrap."""
import argparse
import base64
import concurrent.futures
import hashlib
import json
import lzma
import re
import shutil
import subprocess
import tarfile
from pathlib import Path

from build import ROOT, digest

CACHE = ROOT / "tools/arm64-lab/debian13"
MIRROR = "https://deb.debian.org/debian/"
SUITE = "dists/trixie/"
# Primary fingerprints published at https://ftp-master.debian.org/keys.html
KEYS = {
    "archive-key-12": "B8B80B5B623EAB6AD8775C45B7C5D7D6350947F8",
    "archive-key-13": "04B54C3CDCA79751B16BC6B5225629DF75B188BD",
    "release-13": "41587F7DB8C774BCCF131416762F67A0B2C39DE4",
}
EXTRAS = ("systemd-sysv systemd udev dbus openssh-server nginx iproute2 procps ca-certificates "
          "curl kmod docker.io docker-cli busybox-static iptables nftables").split()


def fetch(url, target, sha=None):
    if target.exists() and (sha is None or digest(target) == sha):
        return target
    part = target.with_suffix(target.suffix + ".partial")
    subprocess.run(["curl.exe", "--fail", "--silent", "--show-error", "--location",
                    "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "12",
                    "--max-time", "180", "--retry", "3", "-o", str(part), url], check=True)
    if sha and digest(part) != sha:
        raise ValueError("unexpected hash for " + target.name)
    part.replace(target)
    return target


def release(download):
    CACHE.mkdir(parents=True, exist_ok=True)
    def source(url, name):
        path = CACHE / name
        return fetch(url, path) if download else path

    keyring = CACHE / "trixie.gpg"
    keys = bytearray()
    for stem in KEYS:
        f = source("https://ftp-master.debian.org/keys/" + stem + ".asc", stem + ".asc")
        data = f.read_text("ascii").split("\n\n", 1)[1].split("\n=", 1)[0]
        keys.extend(base64.b64decode(data))
    keyring.write_bytes(keys)
    sig = source(MIRROR + SUITE + "InRelease", "InRelease")
    gpgv = shutil.which("gpgv") or r"C:\Program Files\Git\usr\bin\gpgv.exe"
    result = subprocess.run([gpgv, "--keyring", "./trixie.gpg", "--status-fd", "1", sig.name],
                            cwd=CACHE, stdout=subprocess.PIPE, check=True)
    signed = {line.split()[-1] for line in result.stdout.decode().splitlines()
              if line.startswith("[GNUPG:] VALIDSIG ")}
    if not set(KEYS.values()).issubset(signed):
        raise ValueError("missing Debian release signatures")
    data = sig.read_text("utf-8")
    if "\nCodename: trixie\n" not in data:
        raise ValueError("wrong suite")
    return {name: sha for sha, name in re.findall(r"^ ([a-f0-9]{64}) +\d+ (\S+)$", data, re.M)}


def index(path):
    records = {}
    for row in lzma.open(path, "rt", encoding="utf-8").read().split("\n\n"):
        if not row:
            continue
        p = dict(line.split(": ", 1) for line in row.splitlines()
                 if line.startswith(("Package: ", "Priority: ", "Pre-Depends: ", "Depends: ",
                                     "Provides: ", "Version: ", "Filename: ", "Size: ", "SHA256: ")))
        records[p["Package"]] = p
    return records


def packages(records):
    # Cache first-choice Depends plus the explicitly selected virtual providers.
    todo = EXTRAS + [n for n, p in records.items() if p.get("Priority") == "required"]
    selected = set()
    virtual = {"awk": "mawk", "debconf-2.0": "debconf", "default-dbus-system-bus": "dbus",
               "dbus-system-bus": "dbus", "systemd-sysusers": "systemd", "default-logind": "systemd"}
    providers = {}
    for name, rec in records.items():
        for v in rec.get("Provides", "").split(","):
            if v.strip():
                providers.setdefault(v.split()[0], []).append(name)
    for v, candidates in providers.items():
        if v not in records and len(candidates) == 1:
            virtual.setdefault(v, candidates[0])
    while todo:
        name = todo.pop()
        if name in selected:
            continue
        selected.add(name)
        p = records[name]
        for field in ("Depends", "Pre-Depends"):
            for group in p.get(field, "").split(","):
                if not group:
                    continue
                names = [item.strip().split()[0].split(":")[0] for item in group.split("|")]
                choices = [virtual.get(n, n) for n in names if virtual.get(n, n) in records]
                if not choices:
                    raise ValueError(f"unresolved {name} {field}: {group}")
                todo.append(choices[0])
    return {k: records[k] for k in sorted(selected)}


def prepare(download):
    signed = release(download)
    for name, relpath in [("Packages.xz", "main/binary-arm64/Packages.xz"),
                          ("di.xz", "main/debian-installer/binary-arm64/Packages.xz"),
                          ("installer.SHA256SUMS", "main/installer-arm64/current/images/SHA256SUMS")]:
        if download:
            fetch(MIRROR + SUITE + relpath, CACHE / name, signed[relpath])
        if digest(CACHE / name) != signed[relpath]:
            raise ValueError("unverified " + name)
    checksums = (CACHE / "installer.SHA256SUMS").read_text()
    for filename, part in (("debian-initrd-alt.gz", "initrd.gz"), ("debian-linux-alt", "linux")):
        if digest(CACHE.parent / "inputs" / filename) + "  ./netboot/debian-installer/arm64/" + part not in checksums.splitlines():
            raise ValueError("installer version changed: " + filename)
    records = packages(index(CACHE / "Packages.xz"))
    di = index(CACHE / "di.xz")
    for name in ("bootstrap-base", "debootstrap-udeb"):
        records[name] = di[name]
    print(len(records), "signed packages,", sum(int(p["Size"]) for p in records.values()), "bytes", flush=True)

    def acquire(p):
        dest = CACHE / Path(p["Filename"]).name
        if download:
            fetch(MIRROR + p["Filename"], dest, p["SHA256"])
        if digest(dest) != p["SHA256"]:
            raise ValueError("unverified package " + dest.name)

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(acquire, p) for p in records.values()]
        errors = []
        for f in concurrent.futures.as_completed(futures):
            if f.exception():
                errors.append(str(f.exception()))
        if errors:
            raise RuntimeError("\n".join(errors))
    manifest = {n: {k: p[k] for k in ("Version", "Filename", "SHA256")} for n, p in records.items()}
    (CACHE / "verified.json").write_text(json.dumps(manifest, indent=2) + "\n", "utf-8")
    with tarfile.open(CACHE / "mirror.tar", "w", format=tarfile.GNU_FORMAT) as out:
        out.add(CACHE / "InRelease", SUITE + "InRelease")
        out.add(CACHE / "Packages.xz", SUITE + "main/binary-arm64/Packages.xz")
        for p in records.values():
            filename = p["Filename"]
            out.add(CACHE / Path(filename).name, filename)
    receipt = dict(sha256=digest(CACHE / "mirror.tar"), inrelease=digest(CACHE / "InRelease"),
                   packages=len(records), package_list=digest(CACHE / "verified.json"))
    (CACHE / "mirror.json").write_text(json.dumps(receipt, indent=2) + "\n", "utf-8")
    print("PASS: verified Debian InRelease, indexes, installer, packages and created local mirror")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true", help="fetch missing signed Debian packages via HTTPS")
    prepare(parser.parse_args().download)
