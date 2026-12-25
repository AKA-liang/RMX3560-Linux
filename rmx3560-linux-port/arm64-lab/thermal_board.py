"""Extract the 21641 thermal wiring from the checked stock DTB, without phandle reuse."""
import argparse
import struct

from board import nodes
from build import OUT, checked
from verify_thermal import PORT, require

SOURCE = "e2fc2f02bcf5bd8a8ed4ad960b9f952af926e27bfe9d0a483c0a6a5a742d0f04"
INCLUDE = PORT / "dts/mainline/mt6895-oplus-rmx3560-thermal.dtsi"
BOARD = ["/thermal-ntc1", "/thermal-ntc2", "/thermal-ntc3"]
ACCESSORY = "/soc/realme_temp"
PMICS = ["/mt6363_temp", "/mt6368_temp"]
LABELS = dict(zip(BOARD + [ACCESSORY] + PMICS,
                  ("rmx_ap", "rmx_ltepa", "rmx_nrpa", "rmx_accessory", "rmx_6363", "rmx_6368")))


def stock_tree():
    return nodes(checked(OUT / "rmx3560-f40-merged.dtb", SOURCE).read_bytes())


def cells(raw):
    return struct.unpack(">" + "I" * (len(raw) // 4), raw)


def names(raw):
    return raw.rstrip(b"\0").decode("ascii").split("\0")


def render(tree):
    handles = {v["phandle"]: path for path, v in tree.items() if "phandle" in v}
    out = ["// SPDX-License-Identifier: GPL-2.0-only",
           "/* From the F.40 21641 DTB. Regenerate with arm64-lab/thermal_board.py --write. */",
           "", "#define RMX_NTC_CURVE < \\"]
    table = tree[ACCESSORY]["temperature-lookup-table"]
    require(all(tree[p]["temperature-lookup-table"] == table for p in BOARD), "mixed NTC curves")
    entries = list(struct.iter_unpack(">ii", table))
    require(len(entries) == 166, "NTC curve size")
    for i in range(0, len(entries), 4):
        row = " ".join(f"({t}) {r}" for t, r in entries[i:i + 4])
        out.append("\t" + row + " \\")
    out.extend([">", "", "&{/soc@0} {"])
    for path in BOARD:
        sensor = tree[path]
        addr, length = struct.unpack(">QQ", sensor["reg"])
        out.extend([f"\t{LABELS[path]}: thermal-sensor@{addr:x} {{",
                    f'\t\tcompatible = "{names(sensor["compatible"])[0]}";',
                    f"\t\treg = <0x{addr:x} {length}>;", "\t\t#thermal-sensor-cells = <0>;",
                    "\t\ttemperature-lookup-table = RMX_NTC_CURVE;", "\t};", ""])
    out.extend(["};", "", "&mt6363_auxadc {",
                "\tvin5_open { pures = <3>; };",
                "\tvin5_100k { channel = <23>; pures = <0>; };",
                "\tvin7_100k { channel = <25>; pures = <0>; };", "};", ""])
    for path in PMICS:
        cell = handles[tree[path]["nvmem-cells"]]
        parent, _, old = cell.rpartition("/")
        offset, length = cells(tree[cell]["reg"])
        out.extend(["&{/soc@0" + parent + "} {", "\t/delete-property/ #address-cells;",
                    "\t/delete-property/ #size-cells;", f"\t/delete-node/ {old};",
                    "\tnvmem-layout {", '\t\tcompatible = "fixed-layout";',
                    "\t\t#address-cells = <1>;", "\t\t#size-cells = <1>;",
                    f"\t\trmx_{old}: calibration@{offset:x} {{",
                    f"\t\t\treg = <0x{offset:x} {length}>;",
                    "\t\t};", "\t};", "};", ""])
    out.append("/ {")
    for path in [ACCESSORY] + PMICS:
        s = tree[path]
        chans = []
        raw = s["io-channels"]
        for i in range(0, len(raw), 8):
            adc = handles[raw[i:i+4]].rsplit("/", 1)[-1].replace("-", "_")
            chans.append(f"<&{adc} {cells(raw[i + 4:i + 8])[0]}>")
        chan_names = ", ".join(f'"{n}"' for n in names(s["io-channel-names"]))
        out.extend([f"\t{LABELS[path]}: {path.rsplit('/', 1)[1].replace('_', '-')} {{",
                    f'\t\tcompatible = "{names(s["compatible"])[0]}";',
                    "\t\t#thermal-sensor-cells = <1>;",
                    "\t\tio-channels = " + ", ".join(chans) + ";",
                    f"\t\tio-channel-names = {chan_names};"])
        if path == ACCESSORY:
            out.append("\t\ttemperature-lookup-table = RMX_NTC_CURVE;")
        else:
            nvmem = names(s["nvmem-cell-names"])[0]
            out.extend([f"\t\tnvmem-cells = <&rmx_{nvmem}>;",
                        f'\t\tnvmem-cell-names = "{nvmem}";'])
        out.extend(["\t};", ""])
    out.extend(["};", "", "#undef RMX_NTC_CURVE", "", "&thermal_zones {"])
    for path, zone in sorted(tree.items()):
        if path.rpartition("/")[0] != "/thermal-zones":
            continue
        ref = zone["thermal-sensors"]
        sensor = handles[ref[:4]]
        if sensor not in LABELS:
            continue
        index = "".join(" " + str(arg) for arg in cells(ref[4:]))
        out.extend(["\t" + path.split("/")[-1] + " {", "\t\tpolling-delay = <0>;",
                    "\t\tpolling-delay-passive = <0>;",
                    f"\t\tthermal-sensors = <&{LABELS[sensor]}{index}>;", "\t};", ""])
    out.append("};")
    return "\n".join(out).replace("\n\n};", "\n};") + "\n"


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--write", action="store_true")
    generated = render(stock_tree())
    if args.parse_args().write:
        INCLUDE.write_bytes(generated.encode())
    require(INCLUDE.read_text("utf-8") == generated, "thermal include is out of date")
    print("PASS: 21641 thermal include matches source")
