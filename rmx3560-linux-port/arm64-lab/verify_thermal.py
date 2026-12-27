"""Compare F.40 and the compiled board candidate, resolving references in each FDT."""
import argparse
import gzip
import hashlib
import zipfile
from pathlib import Path
import struct

from board import ROOT, nodes, stock_blob

PORT = Path(__file__).resolve().parents[1]
ARTIFACT = PORT / "artifacts/mainline-6.18.0-rmx-devinfo-config-20261225"
THERMAL_SERVER = PORT / "artifacts/mainline-6.18.0-rmx-thermal-server-20261225"
LVTS = b"mediatek,mt6895-lvts\0"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def inventory(tree):
    handles = {v["phandle"]: p for p, v in tree.items() if "phandle" in v}
    zones, common = set(), {}
    controller = None
    for path, zone in tree.items():
        parent, _, name = path.rpartition("/")
        if not parent.endswith("/thermal-zones"):
            continue
        require(name not in zones, "ambiguous zone " + name)
        zones.add(name)
        ref = zone["thermal-sensors"]
        sensor = handles[ref[:4]]
        if tree[sensor].get("compatible") != LVTS:
            continue
        require(controller in (None, sensor), "multiple LVTS controllers")
        controller = sensor
        require(tree[sensor]["#thermal-sensor-cells"] == struct.pack(">I", 1) and
                len(ref) == 8, "invalid LVTS channel " + name)
        for item in (zone, tree[sensor]):
            require(item.get("status", b"okay\0") in (b"okay\0", b"ok\0"), "disabled " + name)
        common[name] = int.from_bytes(ref[4:], "big")
        if name == "soc_max":
            trip = tree[path + "/trips/soc_max_crit@0"]
            require(trip["type"] == b"critical\0" and
                    trip["temperature"] == struct.pack(">I", 116500) and
                    trip["hysteresis"] == struct.pack(">I", 2000), "unexpected critical trip")
    require(len(common) == 26 and "soc_max" in common, "expected 26 LVTS zones")
    lvts = tree[controller]
    clock = lvts["clocks"]
    bus = handles[clock[:4]]
    require(bus.endswith("/syscon@10001000") and
            b"mediatek,mt6895-infracfg_ao" in tree[bus]["compatible"].split(b"\0") and
            clock[4:] == bytes(4) and lvts["clock-names"] == b"lvts_clk\0",
            "unexpected LVTS clock provider or index")
    cells = lvts["nvmem-cells"]
    names = lvts["nvmem-cell-names"].rstrip(b"\0").split(b"\0")
    require(len(cells) == 12 and names == [b"e_data1", b"e_data2", b"e_data3"], "LVTS cell names")
    calibration = []
    for offset in range(0, len(cells), 4):
        path = handles[cells[offset:offset + 4]]
        provider = tree[path.rsplit("/", 1)[0]]
        require(provider["compatible"] == b"mediatek,devinfo\0", "wrong calibration provider")
        calibration.append(struct.unpack(">II", tree[path]["reg"]))
    return zones, common, calibration


def auxiliary(tree, candidate):
    """Resolve physical providers, per-PMIC channels and calibration references."""
    handles = {v["phandle"]: p for p, v in tree.items() if "phandle" in v}
    result = {}

    def enabled(path):
        while path:
            require(tree[path].get("status", b"okay\0") in (b"okay\0", b"ok\0"),
                    "disabled path " + path)
            path = path.rpartition("/")[0]

    def u32(value):
        return struct.unpack(">I", value)[0]

    def bus_name(path):
        # Only the container changed. The bus address and PMIC address must match.
        return path.removeprefix("/soc@0")

    for path, zone in tree.items():
        parent, _, name = path.rpartition("/")
        if not parent.endswith("/thermal-zones") or name == "consys":
            continue
        raw = zone["thermal-sensors"]
        provider = handles[raw[:4]]
        s = tree[provider]
        if s["compatible"] == LVTS:
            continue
        enabled(path)
        enabled(provider)
        count = u32(s["#thermal-sensor-cells"])
        require(count <= 1 and len(raw) == 4 * (count + 1), "invalid thermal cells " + name)
        require(zone["polling-delay"] == zone["polling-delay-passive"] == bytes(4)
                and path + "/trips" not in tree, "review policy for " + name)
        data = {"driver": s["compatible"], "index": raw[4:],
                "curve": s.get("temperature-lookup-table")}
        if not count:
            addr, size = struct.unpack(">II" if candidate else ">QQ", s["reg"])
            require(size == 4 and (not candidate or provider.startswith("/soc@0/")),
                    "invalid TIA resource")
            data["mmio"] = (addr, size)
        else:
            raw_io = s["io-channels"]
            names = s["io-channel-names"].rstrip(b"\0").split(b"\0")
            require(len(raw_io) == 8 * len(names) and u32(raw[4:]) < len(names),
                    "invalid IIO binding " + name)
            channels = []
            for i, label in enumerate(names):
                pair = raw_io[8*i:8*i+8]
                adc = handles[pair[:4]]
                enabled(adc)
                require(u32(tree[adc]["#io-channel-cells"]) == 1, "ADC cells " + adc)
                selector = u32(pair[4:])
                matches = [(p, v) for p, v in tree.items() if p.rpartition("/")[0] == adc
                           and u32(v["channel"]) == (selector & 255)
                           and u32(v.get("pures", bytes(4))) == (selector >> 8)]
                require(len(matches) == 1, "missing or ambiguous channel on " + adc)
                subnode, channel = matches[0]
                enabled(subnode)
                channels.append((label, bus_name(adc), tree[adc]["compatible"], selector,
                                 channel.get("resistance-ratio"), channel.get("avg-num")))
            data["channels"] = channels
            if "nvmem-cells" in s:
                cell = handles[s["nvmem-cells"]]
                enabled(cell)
                nvmem = cell.rpartition("/")[0]
                if candidate:
                    require(tree[nvmem]["compatible"] == b"fixed-layout\0" and
                            nvmem.endswith("/nvmem-layout"), "missing fixed NVMEM layout")
                    nvmem = nvmem.rpartition("/")[0]
                data["cal"] = (bus_name(nvmem), tree[nvmem]["compatible"], tree[cell]["reg"],
                               s["nvmem-cell-names"])
        result[name] = data
    return result


def compare(stock, candidate):
    zones, channels, calib = inventory(stock)
    main, actual, locations = inventory(candidate)
    require(len(zones) == 40 and main == zones - {"consys"}, "review thermal coverage")
    require(actual == channels, "LVTS sensor channel mismatch")
    require(locations == calib, "LVTS calibration cell range mismatch")
    reference = auxiliary(stock, False)
    observed = auxiliary(candidate, True)
    require(len(reference) == 13 and observed.keys() == reference.keys(), "auxiliary zone set")
    for zone, data in reference.items():
        require(data == observed[zone], "incorrect binding for " + zone)
    print("Board NTC, accessory NTC and PMIC mappings matched:", len(observed))
    print("LVTS channels matched:", len(channels), "of", len(zones), "stock zones")
    print("Remaining:", ", ".join(sorted(zones - main)))
    print("Calibration byte ranges (offset, size):", locations)
    print("Bootloader calibration values unverified")


def check_kernel(folder, archives=None):
    hashes = dict(line.split()[::-1] for line in (folder / "SHA256SUMS").read_text().splitlines())
    if archives:
        with zipfile.ZipFile(archives / (folder.name + ".zip")) as pack:
            require(sorted(pack.namelist()) == ["Image", "System.map"], "unexpected kernel archive")
            raw, symbol_map = pack.read("Image"), pack.read("System.map")
    else:
        raw = (folder / "Image").read_bytes()
        symbol_map = (folder / "System.map").read_bytes()
    config_bytes = (folder / "kernel.config").read_bytes()
    for name, data in (("Image", raw), ("kernel.config", config_bytes), ("System.map", symbol_map)):
        require(hashlib.sha256(data).hexdigest() == hashes[name], f"{folder.name}/{name}: hash mismatch")
    embedded = raw.split(b"IKCFG_ST", 1)[1].split(b"IKCFG_ED", 1)[0]
    config_text = config_bytes.decode()
    require(gzip.decompress(embedded) == config_bytes, "Image/config mismatch")
    config = set(config_text.splitlines())
    for key in ("MTK_THERMAL", "MTK_SOC_THERMAL_LVTS", "NVMEM_MTK_DEVINFO",
                "RESET_TI_SYSCON", "COMMON_CLK_MT6895"):
        require("CONFIG_" + key + "=y" in config, "missing built-in " + key)
    symbols = {line.split()[-1] for line in symbol_map.decode().splitlines() if line}
    for sym in ("mt6895_lvts_data", "lvts_probe", "mtk_devinfo_probe", "ti_syscon_reset_probe",
                "clk_mt6895_bus_init", "ifrao_mcd"):
        require(sym in symbols, "missing symbol " + sym)
    if folder.resolve() == THERMAL_SERVER.resolve() or "CONFIG_MTK_RMX3560_THERMAL=y" in config:
        fragment = (PORT / "configs/rmx3560-thermal-6.18.fragment").read_text()
        for line in fragment.splitlines():
            if line.startswith(("CONFIG_", "# CONFIG_")):
                require(line in config, "missing option " + line)
        for sym in ("rmx_get_temp", "rmx_thermal_probe", "pmic_adc_probe", "pmic_adc_read_raw",
                    "mt635x_efuse_probe", "mt635x_efuse_read", "mtk_spmi_probe", "mtk_spmi_pmic_probe",
                    "mt6363_regulator_probe", "mt6368_regulator_probe", "ufs_mtk_probe",
                    "ufs_mtk_phy_probe", "mtu3_probe", "mtk_tphy_probe"):
            require(sym in symbols, "missing symbol " + sym)
        print("PASS: RMX3560 thermal, ADC, PMIC, USB and UFS symbols present.")
    print("PASS: compiled LVTS, devinfo, clock and reset drivers. Static checks only.")
    return config, symbols


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--archives", type=Path, help="read Image and System.map from the build ZIPs")
    mode.add_argument("--with-images", action="store_true", help="require unpacked kernel files")
    args = parser.parse_args()
    dtb = PORT / "dts/mainline/build/mt6895-oplus-rmx3560.dtb"
    compare(nodes(stock_blob()), nodes(dtb.read_bytes()))
    archives = args.archives
    if not args.with_images and not archives and (ROOT / "builds").is_dir():
        archives = ROOT / "builds"
    if archives or args.with_images or any((p / "Image").exists() for p in (ARTIFACT, THERMAL_SERVER)):
        for folder in (ARTIFACT, THERMAL_SERVER):
            check_kernel(folder, archives)
    else:
        print("Tree comparison passed. Kernel checks skipped (use the builds branch).")
