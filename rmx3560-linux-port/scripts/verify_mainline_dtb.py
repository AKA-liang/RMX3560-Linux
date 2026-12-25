#!/usr/bin/env python3
"""Check the compiled RMX3560 mainline DTB against verified actual-FDT facts."""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUILD = ROOT / "dts" / "mainline" / "build"
DTB = BUILD / "mt6895-oplus-rmx3560.dtb"
DTS = BUILD / "mt6895-oplus-rmx3560.decompiled.dts"


def block(text: str, header: str) -> str:
    start = text.index(header)
    brace = text.index("{", start)
    depth = 0
    for i in range(brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[brace:i + 1]
    raise AssertionError(f"unterminated block {header}")


def check(cond: bool, message: str) -> None:
    if not cond:
        raise AssertionError(message)
    print("OK", message)


def main() -> None:
    for row in (BUILD.parent / "SHA256SUMS").read_text().splitlines():
        expected, name = row.split()
        check(hashlib.sha256((BUILD.parent / name).read_bytes()).hexdigest() == expected,
              "matching build manifest " + name)
    raw = DTB.read_bytes()
    dts = DTS.read_text(encoding="utf-8")
    check(raw[:4] == b"\xd0\x0d\xfe\xed", "FDT magic")
    check(len(raw) == 91461, "DTB size 91461")
    check(hashlib.sha256(raw).hexdigest() == "e0e016e7f82cd807ecd5ef2192a6f7e154aa0660079037c3daad9b3896b6c66a", "DTB sha256")
    check('model = "realme GT Neo 3 80W (RMX3560 / 21641)"' in dts, "RMX model")
    check('compatible = "realme,rmx3560", "mediatek,mt6895"' in dts, "RMX root compatible")
    check("reg = <0x00 0x40000000 0x00 0x3e605000>" in dts, "vendor_boot base memory range")
    check(not any(x in raw.lower() for x in (b"qqcandy", b"blp933")), "no qqcandy/BLP933 data")

    ufs = block(dts, "ufshci@112b0000 {")
    check('status = "okay"' in ufs, "UFS node is enabled by the pinned mainline SoC tree")
    rails = {}
    for label, name, lo, hi, delay in [
        ("mt6363_vemc", "VEMC", "0x124f80", "0x3567e0", "0x2a8"),
        ("mt6363_vufs18", "VUFS18", "0x1b7740", "0x1b7740", "0x2a8"),
        ("mt6363_vufs12", "VUFS12", "0x86470", "0x1c3a90", "0x118"),
    ]:
        b = block(dts, name + " {")
        check(f'regulator-name = "{label}"' in b, name + " actual name")
        check(f"regulator-min-microvolt = <{lo}>;" in b, name + " actual minimum")
        check(f"regulator-max-microvolt = <{hi}>;" in b, name + " actual maximum")
        check(f"regulator-enable-ramp-delay = <{delay}>;" in b, name + " actual ramp delay")
        check("regulator-allowed-modes = <0x00 0x02>" in b, name + " actual allowed modes")
        rails[name] = int(re.search(r"phandle = <(0x[0-9a-f]+)>;", b).group(1), 16)
    for prop, name in [("vcc-supply", "VEMC"), ("vccq-supply", "VUFS12"), ("vccq2-supply", "VUFS18")]:
        v = int(re.search(rf"{prop} = <(0x[0-9a-f]+)>;", ufs).group(1), 16)
        check(v == rails[name], f"ufshci {prop} -> {name} phandle")

    phy = block(dts, "usb-phy@0 {")
    check('status = "okay"' in phy, "USB2 PHY enabled in this candidate DT")
    for prop, value in [("eye-vrt", "0x07"), ("eye-term", "0x07"), ("discth", "0x0f")]:
        check(f"mediatek,{prop} = <{value}>;" in phy, f"actual merged-FDT USB2 {prop}")
    check("mediatek,rev6" not in phy and "eye-vrt-host" not in phy, "unsupported host/rev6 fields not encoded in DTB")

    usb = block(dts, "usb0@11201000 {")
    for expected in ['status = "okay"', 'dr_mode = "otg"', 'maximum-speed = "high-speed"',
                     "usb-role-switch", 'role-switch-default-mode = "peripheral"']:
        check(expected in usb, "USB controller candidate " + expected)
    vusb = block(dts, "VUSB {")
    check('regulator-name = "mt6368_vusb"' in vusb, "actual MT6368 VUSB regulator")
    check('regulator-min-microvolt = <0x124f80>' in vusb and 'regulator-max-microvolt = <0x3567e0>' in vusb,
          "actual VUSB voltage range")
    vusb_phandle = int(re.search(r"phandle = <(0x[0-9a-f]+)>;", vusb).group(1), 16)
    v = int(re.search(r"vusb33-supply = <(0x[0-9a-f]+)>;", usb).group(1), 16)
    check(v == vusb_phandle, "usb0 vusb33-supply -> actual MT6368 VUSB phandle")
    host = block(dts, "xhci0@11200000 {")
    check('status = "okay"' in host, "USB xHCI host enabled in candidate DT")

    bus = block(dts, "syscon@10001000 {")
    lvts = block(dts, "lvts@10315000 {")
    provider = re.search(r"phandle = <(0x[0-9a-f]+)>;", bus).group(1)
    check(f"clocks = <{provider} 0x00>;" in lvts and 'clock-names = "lvts_clk";' in lvts,
          "LVTS clock resolves to infracfg_ao CLK_IFRAO_THERM")
    trip = block(dts, "soc_max_crit@0 {")
    check("temperature = <0x1c714>;" in trip, "actual RMX3560 116500 mC critical trip (not inherited 116852)")
    check("hysteresis = <0x7d0>;" in trip, "actual 2000 mC hysteresis")
    check('type = "critical"' in trip, "critical trip type")
    print("PASS: RMX3560 mainline compile-check DTB invariants")


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, ValueError, OSError) as exc:
        print("FAIL:", exc, file=sys.stderr)
        raise SystemExit(1)
