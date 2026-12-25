"""Check dormant RMX3560 connectivity wiring against F.40 and the phone inventory."""
import json

from board import ROOT, nodes
from thermal_board import PORT, cells, stock_tree
from verify_thermal import require

EVIDENCE = ROOT / "evidence/F40/android-20261225-113209.json"
DTB = PORT / "dts/mainline/build/mt6895-oplus-rmx3560.dtb"


def check_network(stock, candidate, live):
    require(live["properties"]["ro.product.model"] == "RMX3560" and
            live["properties"]["ro.boot.prjname"] == "21641" and
            live["properties"]["ro.build.version.ota"] == "RMX3560_11.F.40_2400_202503241033",
            "wrong device evidence")
    require(live["drivers"]["mtk_conninfra"] == ["10001000.consys"], "unexpected consys binding")
    sh, ch = ({v["phandle"]: p for p, v in t.items() if "phandle" in v} for t in (stock, candidate))
    props = live["network_fdt_properties"]
    ref, target = stock["/consys@18000000"], candidate["/consys@10001000"]
    wifi = candidate["/wifi@18000000"]
    for src_name, device in (("consys@18000000", target), ("wifi@18000000", wifi)):
        src = stock["/" + src_name]
        require(device["status"] == b"disabled\0", "unverified node enabled")
        for field in ("compatible", "reg", "emi-size", "emi-alignment", "emi-max-addr"):
            require(src[field] == device[field] and field in props[src_name],
                    src_name + " mismatched " + field)
        require(src["emi-addr"] == bytes(4) and "emi-addr" in props[src_name], "recheck EMI allocation")
        require(not {"emi-addr", "memory-region", "scp-shm-addr"} & device.keys(),
                "unverified memory assignment")
    for field in ("pinctrl-names", "tcxo_support", "scp-shm-size", "#thermal-sensor-cells"):
        require(ref[field] == target[field], field)
    require(len(target["reg"]) == 24 * 16, "register count")
    require(target["pinctrl-0"] == b"" and not any(
        name.startswith(sh[ref["pinctrl-0"]] + "/") for name in stock), "unexpected default pins")
    for pin, expected in (("pinctrl-1", 0x6c03), ("pinctrl-2", 0x6c00)):
        a = stock[sh[ref[pin]] + "/pins_cmd_dat"]["pinmux"]
        b = candidate[ch[target[pin]] + "/pins"]["pinmux"]
        require(a == b and cells(a) == (expected,), "GPIO108 function " + pin)
    pd0, pd1 = ref["power-domains"], target["power-domains"]
    require(sh[pd0[:4]].removeprefix("/soc/") == ch[pd1[:4]].removeprefix("/soc@0/") and
            stock[sh[pd0[:4]]]["compatible"] == candidate[ch[pd1[:4]]]["compatible"] and
            pd0[4:] == pd1[4:] and cells(pd1[4:]) == (1,), "connectivity power domain")
    for rail in ("mt6363_vcn13", "mt6363_vrfio18", "mt6368_vcn33_1", "mt6368_vcn33_2", "mt6368_vant18"):
        provider = ch[target[rail + "-supply"]]
        a, b = stock[provider.removeprefix("/soc@0")], candidate[provider]
        require(a["regulator-name"] == rail.encode() + b"\0", "wrong supply " + rail)
        for key in ("regulator-name", "regulator-min-microvolt", "regulator-max-microvolt",
                    "regulator-enable-ramp-delay", "regulator-allowed-modes"):
            require(a[key] == b[key], rail + " " + key)
    require(wifi["flavor_bin"] == stock["/wifi@18000000"]["flavor_bin"], "Wi-Fi firmware family")
    require(wifi["interrupts"] == stock["/wifi@18000000"]["interrupts"] and
            cells(candidate[ch[candidate["/"]["interrupt-parent"]]]["#interrupt-cells"]) == (4,),
            "Wi-Fi interrupt wiring")
    require("memory-region" in props["wifi@18000000"] and "memory-region" not in props["consys@18000000"],
            "review runtime memory bindings")
    reservations = [key for key in props if key.startswith("reserved-memory/")]
    require(len(reservations) == 2, "missing runtime reservation names")
    for key in reservations:
        require({"no-map", "reg"} <= set(props[key]), "unexpected reservation flags")
        require(not live["shell_readable"]["/proc/device-tree/" + key + "/reg"],
                "new memory data available for review")


if __name__ == "__main__":
    check_network(stock_tree(), nodes(DTB.read_bytes()), json.loads(EVIDENCE.read_text("utf-8")))
    print("PASS: 24 register ranges, power domain, GPIO108, five supplies and both Wi-Fi IRQs")
    print("Both nodes disabled. No device memory reservations inferred. No WLAN test.")
