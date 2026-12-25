import ctypes as c
import json
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "out"


def merge(base, overlay):
    lib = c.CDLL(str(ROOT / "tools/arm64-lab/libfdt-1.dll"))
    lib.fdt_strerror.restype = c.c_char_p

    def run(fn, *args):
        rc = fn(*args)
        if rc:
            raise RuntimeError(lib.fdt_strerror(rc).decode())

    buf = c.create_string_buffer(4 * (len(base) + len(overlay)))
    run(lib.fdt_open_into, base, buf, len(buf))
    run(lib.fdt_overlay_apply, buf, c.create_string_buffer(overlay))
    run(lib.fdt_pack, buf)
    n = struct.unpack_from(">I", buf, 4)[0]
    run(lib.fdt_check_full, buf, c.c_size_t(n))
    return buf.raw[:n]


def nodes(blob):
    _, _, pos, strings = struct.unpack_from(">4I", blob)
    stack, result = [], {}
    while True:
        tag, = struct.unpack_from(">I", blob, pos)
        pos += 4
        if tag == 1:
            end = blob.index(0, pos)
            stack.append(blob[pos:end].decode())
            pos = (end + 4) & ~3
            result["/".join(stack) or "/"] = {}
        elif tag == 2:
            stack.pop()
        elif tag == 3:
            size, off = struct.unpack_from(">II", blob, pos)
            pos += 8
            key = strings + off
            name = blob[key:blob.index(0, key)].decode()
            result["/".join(stack) or "/"][name] = blob[pos:pos+size]
            pos = (pos + size + 3) & ~3
        elif tag == 9:
            return result
        elif tag != 4:
            raise ValueError("bad FDT token")


def board_inventory():
    from hashlib import sha256
    evidence = ROOT / "evidence/F40"
    manifest = json.loads((evidence / "manifest.json").read_text("utf-8"))
    target = json.loads((HERE.parent / "target/rmx3560-f40.json").read_text("utf-8"))["identity"]
    for key, prop in [("board_project", "prjname"), ("dtb_index", "dtb_idx"), ("dtbo_index", "dtbo_idx")]:
        if str(target[key]) != manifest["android"]["ro.boot." + prop]:
            raise ValueError("target and observed Android identity disagree")

    def read(name):
        data = (evidence / name).read_bytes()
        if sha256(data).hexdigest() != manifest["evidence_sha256"][name]:
            raise ValueError("evidence mismatch: " + name)
        return data

    overlay = read(f"{target['board_project']}-index{target['dtbo_index']}.dtbo")
    blob = merge(read("mt6895-base.dtb"), overlay)
    tree = nodes(blob)
    expected = {
        "ufs": "/soc/ufshci@112b0000",
        "usb": "/soc/usb0@11201000",
        "thermal": "/lvts@10315000",
        "wifi": "/wifi@18000000",
    }
    for observed in manifest["i2cDrivers"]:
        device, driver, name = observed.split()
        matches = [p for p in tree if p.endswith("/" + name)]
        if len(matches) != 1:
            raise ValueError(f"Cannot resolve {name} uniquely: {matches}")
        path = matches[0]
        # The vendor I2C nodes encode the address in the first 32-bit cell.
        # Four of these nodes include one additional zero cell.
        reg = tree[path]["reg"]
        if len(reg) not in (4, 8) or any(reg[4:]) or struct.unpack_from(">I", reg)[0] != int(device.split("-")[1], 16):
            raise ValueError(f"Unexpected I2C address for {name}")
        expected[driver] = path

    hardware = {}
    for key, path in expected.items():
        desc = tree[path]
        parts = path.strip("/").split("/")
        for i in range(0, len(parts)+1):
            parent = "/" + "/".join(parts[:i])
            if tree[parent].get("status", b"okay").rstrip(b"\0") not in (b"okay", b"ok"):
                raise ValueError("inactive device tree node: " + parent)
        hardware[key] = dict(path=path, compatible=desc["compatible"].rstrip(b"\0").decode().split("\0"))

    dep = {}
    for line in read("modules.dep").decode().splitlines():
        name, deps = line.split(":", 1)
        dep[Path(name).name] = [Path(d).name for d in deps.split()]
    order = [Path(s).name for s in read("modules.load").decode().splitlines() if s.strip()]
    roots = ["mtu3.ko", "phy-mtk-ufs.ko", "ufs-mediatek-mod.ko", "mt6375-charger.ko", "oplus_chg.ko"]
    required = set()
    pending = roots.copy()
    while pending:
        module = pending.pop()
        if module not in required:
            required.add(module)
            pending.extend(dep[module])
    result = dict(source="F.40 vendor DTB plus DTBO 1, static evidence only", board=target,
                  merged_sha256=sha256(blob).hexdigest(), node_count=len(tree),
                  thermal_zones=sum(p.startswith("/thermal-zones/") and p.count("/") == 2 for p in tree),
                  i2c_matches=len(manifest["i2cDrivers"]), hardware=hardware,
                  module_roots=roots, module_closure_count=len(required),
                  referenced_in_stock_order=[m for m in order if m in required],
                  outside_stock_order=sorted(required - set(order)))
    OUT.mkdir(exist_ok=True)
    (OUT / "rmx3560-f40-merged.dtb").write_bytes(blob)
    (OUT / "board.json").write_text(json.dumps(result, indent=2) + "\n", "utf-8")
    print("Board 21641:", len(tree), "nodes,", result["i2c_matches"], "I2C matches,",
          result["thermal_zones"], "thermal zones,", len(required), "module references")


if __name__ == "__main__":
    board_inventory()
