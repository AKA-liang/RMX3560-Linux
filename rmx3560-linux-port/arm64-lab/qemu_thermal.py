"""Run the real ARM64 NTC driver on an isolated QEMU page with synthetic samples."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import tempfile

from board import merge, nodes, OUT, ROOT
from build import add_lab_modules, archive, digest, guest_files
from test_boot import QEMU
from thermal_board import PORT
from verify_thermal import THERMAL_SERVER, check_kernel, require

DTC = ROOT / "sources/mt6895-mainline-build/scripts/dtc/dtc.exe"
CANDIDATE = PORT / "dts/mainline/build/mt6895-oplus-rmx3560.dtb"
CONTROL = PORT / "artifacts/mainline-6.18.0-rmx-server-20261225"
PAGE = 0x70000000
SAMPLES = {"ap_ntc": 0xc000, "ltepa_ntc": 0x1c000, "nrpa_ntc": 0x2c000, "ntc_invalid": 0x4000}
EXPECTED = {"ap_ntc": "25000", "ltepa_ntc": "52479", "nrpa_ntc": "-2060", "ntc_invalid": "unavailable"}
INIT = r"""#!/bin/sh
export PATH=/bin
mount -t proc proc /proc
mount -t sysfs sys /sys
echo "LAB_PLATFORM $(tr -d '\000' </proc/device-tree/model) $(uname -rm)"
if [ -f /lab_adc.ko ]; then
    insmod /rmem.ko || echo LAB_RMEM_FAIL
    insmod /lab_adc.ko no_ready=LAB_FAULT || echo LAB_ADC_FAIL
    sleep 1
fi
for z in /sys/class/thermal/thermal_zone*; do
    [ -f "$z/type" ] || continue
    name=$(cat "$z/type")
    if value=$(cat "$z/temp" 2>/dev/null); then
        echo "LAB_TEMP $name $value"
    else
        echo "LAB_TEMP $name unavailable"
    fi
done
echo LAB_THERMAL_DONE
poweroff -f
while :; do sleep 1; done
"""


CALIBRATION = {
    63: struct.pack("<4H", 0x4072, 0x7366, 0x25ce, 0x067f),
    68: struct.pack("<5H", 0x7400, 0xa641, 0xdc42, 0x6f25, 0x0007),
}
EXTRA_TEMPS = {"chargeric_temp_ntc": "29700", "flashlight_ntc": "25000",
               "pmic6363_vio18": "25000", "pmic6363_vs1_vs3": "27147",
               "pmic6363_bk3_bk7": "20169", "pmic6363_vs2": "34662",
               "pmic6368_buck1": "23316", "pmic6368_vpa": "30831",
               "pmic6368_vcn33_1": "26000", "pmic6368_vrf18_aif": "23316"}


def add_iio(tree, handles, sensors, zones):
    """Use the real PMIC ADC and thermal drivers over in-memory test hardware."""
    reserved = []
    data = bytearray(0x30000)
    labels = {"/realme-temp": "accessory", "/mt6363-temp": "ts63", "/mt6368-temp": "ts68"}
    for index, (ic, values) in enumerate(CALIBRATION.items(), 1):
        p = tree[f"/mt63{ic}-temp"]
        adc = handles[p["io-channels"][:4]]
        # Import the stock-matched channel definitions, including both pull-ups.
        children = []
        for path, child in tree.items():
            if path.rpartition("/")[0] != adc:
                continue
            chan = int.from_bytes(child["channel"], "big")
            if chan not in (5, 6, 7, 8, 23, 25):
                continue
            sel = int.from_bytes(child.get("pures", b"\0"), "big")
            children.append(f"{path.split('/')[-1]} {{ channel = <{chan}>; pures = <{sel}>; }};")
        sensors.append(f"""virtual-pmic{ic} {{
            compatible = "lab,adc{ic}";
            adc{ic}: mt63{ic}-auxadc {{
                compatible = "mediatek,mt63{ic}-auxadc";
                #io-channel-cells = <1>;
                {" ".join(children)}
            }};
        }};""")
        # No eFuse operations. The kernel NVMEM provider uses a separate RAM page.
        offset, length = struct.unpack(">II", tree[handles[p["nvmem-cells"]]]["reg"])
        require(length == len(values) and offset + length < 0x10000, "unexpected NVMEM range")
        start = index * 0x10000 + offset
        data[start:start+length] = values
        addr = PAGE + index * 0x10000
        reserved.append(f"""calibration@{addr:x} {{
            compatible = "nvmem-rmem";
            reg = <0 0x{addr:x} 0 0x10000>;
            no-map;
            nvmem-layout {{
                compatible = "fixed-layout";
                #address-cells = <1>;
                #size-cells = <1>;
                cell{ic}: calibration@{offset:x} {{ reg = <0x{offset:x} {length}>; }};
            }};
        }};""")
    for path, label in labels.items():
        chip = tree[path]
        props = [f'{k} = [{chip[k].hex(" ")}];' for k in
                 ("compatible", "#thermal-sensor-cells", "io-channel-names",
                  "temperature-lookup-table", "nvmem-cell-names") if k in chip]
        raw = chip["io-channels"]
        chans = []
        for i in range(0, len(raw), 8):
            adc = handles[raw[i:i+4]].rsplit("/", 1)[-1]
            require(adc in ("mt6363-auxadc", "mt6368-auxadc"), "wrong virtual provider")
            chans.append(f'<&adc{adc[4:6]} {int.from_bytes(raw[i+4:i+8], "big")}>')
        props.append("io-channels = " + ", ".join(chans) + ";")
        if "nvmem-cells" in chip:
            props.append(f"nvmem-cells = <&cell{label[-2:]}>;")
        sensors.append(f'{label}: {path[1:]} {{ {" ".join(props)} }};')
    for name in EXTRA_TEMPS:
        ref = tree["/soc@0/thermal-zones/" + name]["thermal-sensors"]
        idx = int.from_bytes(ref[4:], "big")
        zones.append(f"""{name} {{
            polling-delay = <0>;
            polling-delay-passive = <0>;
            thermal-sensors = <&{labels[handles[ref[:4]]]} {idx}>;
        }};""")
    return "\n".join(reserved), data


def overlay(pmic):
    tree = nodes(CANDIDATE.read_bytes())
    handles = {s["phandle"]: path for path, s in tree.items() if "phandle" in s}
    sensors, zones = [], []
    for idx, name in enumerate(SAMPLES):
        # Only the compatible and NTC curve are imported. No real board MMIO is mapped.
        source = name if name in ("ap_ntc", "ltepa_ntc", "nrpa_ntc") else "ap_ntc"
        ref = tree["/soc@0/thermal-zones/" + source]["thermal-sensors"]
        chip = tree[handles[ref]]
        require(chip["compatible"] == b"mediatek,mt6895-board-ntc\0", "unexpected NTC driver")
        curve = chip["temperature-lookup-table"].hex(" ")
        sensors.append(f"""ntc{idx}: thermal-sensor@{PAGE + 4*idx:x} {{
            compatible = "mediatek,mt6895-board-ntc";
            reg = <0 0x{PAGE + 4*idx:x} 0 4>;
            #thermal-sensor-cells = <0>;
            temperature-lookup-table = [{curve}];
        }};""")
        zones.append(f"""{name} {{
            thermal-sensors = <&ntc{idx}>;
            polling-delay = <0>;
            polling-delay-passive = <0>;
        }};""")
    reserved, data = add_iio(tree, handles, sensors, zones) if pmic else ("", bytearray(16))
    struct.pack_into("<4I", data, 0, *SAMPLES.values())
    source = f"""/dts-v1/;
/plugin/;
/ {{
    fragment@0 {{
        target-path = "/";
        __overlay__ {{
            #address-cells = <2>;
            #size-cells = <2>;
            reserved-memory {{
                #address-cells = <2>;
                #size-cells = <2>;
                ranges;
                samples@{PAGE:x} {{ reg = <0 0x{PAGE:x} 0 0x10000>; no-map; }};
                {reserved}
            }};
            {" ".join(sensors)}
            thermal-zones {{ {" ".join(zones)} }};
        }};
    }};
}};
"""


    return source, data


def test_kernel(control, pmic, timeout):
    folder = CONTROL if control else THERMAL_SERVER
    config, symbols = check_kernel(folder)
    require(("CONFIG_MTK_RMX3560_THERMAL=y" in config) == (not control), "driver selection")
    require(("rmx_thermal_probe" in symbols) == (not control), "linked thermal driver")
    machine = "virt,gic-version=3"
    options = ["-cpu", "cortex-a76", "-smp", "2", "-m", "1024", "-nodefaults", "-no-reboot",
               "-display", "none", "-monitor", "none", "-nic", "none", "-serial", "stdio",
               "-device", "virtio-rng-device"]
    label = "thermal-control" if control else "thermal-driver"
    if pmic:
        label = "thermal-timeout" if timeout else "thermal-pmic"
    with tempfile.TemporaryDirectory(dir=OUT) as d:
        p = Path(d)
        subprocess.run([QEMU, "-machine", machine + ",dumpdtb=base.dtb", *options],
                       cwd=d, check=True, capture_output=True, timeout=25)
        base = (p / "base.dtb").read_bytes()
        fdt = nodes(base)
        require(fdt["/"]["model"] == b"linux,dummy-virt\0" and
                fdt["/memory@40000000"]["reg"] == struct.pack(">QQ", 0x40000000, 0x40000000),
                "unexpected virtual address space")
        env = {**os.environ, "PATH": r"C:\msys64\usr\bin;" + os.environ["PATH"]}
        source, data = overlay(pmic)
        subprocess.run([DTC, "-@", "-I", "dts", "-O", "dtb", "-o", "test.dtbo", "-"],
                       env=env, cwd=d, input=source.encode(), check=True, timeout=15)
        merged = merge(base, (p / "test.dtbo").read_bytes())
        (p / "test.dtb").write_bytes(merged)
        (p / "samples.bin").write_bytes(data)
        files = guest_files(ROOT / "tools/arm64-lab/inputs")
        del files["www/board.json"]
        if pmic:
            add_lab_modules(files, folder / "Image", ("rmem.ko", "lab_adc.ko"))
        files["init"] = (stat.S_IFREG | 0o755, INIT.replace("LAB_FAULT", str(int(timeout))).encode(), 0, 0)
        (p / "test.gz").write_bytes(archive(files))
        result = subprocess.run([QEMU, "-machine", machine, *options, "-dtb", "test.dtb",
                                 "-kernel", folder / "Image", "-initrd", "test.gz", "-append",
                                 "console=ttyAMA0 rdinit=/init panic=2 loglevel=7",
                                 "-device", f"loader,addr=0x{PAGE:x},file=samples.bin,force-raw=on"],
                                cwd=d, capture_output=True, timeout=150)
    serial = OUT / (label + ".log")
    serial.write_bytes(result.stdout + result.stderr)
    log = serial.read_text("utf-8", errors="replace")
    print("\n".join(line for line in log.splitlines() if "LAB_" in line or "rmx3560-thermal" in line))
    require(result.returncode == 0 and "LAB_PLATFORM linux,dummy-virt 6.18.0 aarch64" in log and
            "Power down" in log and "LAB_THERMAL_DONE" in log and "Kernel panic" not in log,
            "incomplete guest, see " + str(serial))
    measured = dict(re.findall(r"LAB_TEMP (\w+) (\S+)", log))
    expected = {} if control else EXPECTED.copy()
    if pmic:
        expected.update(EXTRA_TEMPS)
    if timeout:
        expected["chargeric_temp_ntc"] = "unavailable"
        require("VIN5 Time out!" in log, "expected ADC timeout not observed")
    require(measured == expected, "unexpected thermal readings: " + str(measured))
    report = dict(platform="QEMU virt", kernel_sha256=digest(folder / "Image"),
                  curve_source_sha256=digest(CANDIDATE), console_sha256=digest(serial),
                  synthetic_samples=SAMPLES, observed_millidegrees=measured, clean_shutdown=True,
                  virtual_pmic=pmic, injected_vin5_timeout=timeout)
    (OUT / (label + ".json")).write_text(json.dumps(report, indent=2) + "\n", "utf-8")
    print("PASS:", label)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--control", action="store_true", help="run the previous kernel without the driver")
    mode.add_argument("--pmic", action="store_true", help="include two virtual IIO providers and synthetic calibration")
    mode.add_argument("--timeout", action="store_true", help="force a VIN5 timeout with a virtual provider")
    args = parser.parse_args()
    test_kernel(args.control, args.pmic or args.timeout, args.timeout)
