"""Exercise the compiled driver's conversion functions and the FDT verifier."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from board import nodes
from build import HERE, OUT
from thermal_board import ACCESSORY, INCLUDE, render, stock_tree
from verify_thermal import PORT, compare

CANDIDATE = PORT / "dts/mainline/build/mt6895-oplus-rmx3560.dtb"


class BoardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = stock_tree()

    def test_calculation(self):
        curve = self.stock[ACCESSORY]["temperature-lookup-table"]
        inputs = " ".join(str(v) for v, in struct.iter_unpack(">i", curve))
        env = os.environ.copy()
        if os.name == "nt":
            env["PATH"] = r"C:\msys64\usr\bin;" + env["PATH"]
        cc = shutil.which("gcc", path=env["PATH"])
        self.assertIsNotNone(cc)
        OUT.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            exe = Path(tmp) / "readings.exe"
            subprocess.run([cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-ftrapv",
                            "thermal_math_test.c", "-o", exe.relative_to(HERE).as_posix()],
                           check=True, cwd=HERE, env=env)
            subprocess.run([exe], input=inputs.encode(), check=True, cwd=tmp, env=env)

    def test_compiled_tree(self):
        self.assertEqual(INCLUDE.read_text("utf-8"), render(self.stock))
        compare(self.stock, nodes(CANDIDATE.read_bytes()))

    def test_reject_miswiring(self):
        for suffix, key, cause in (
            ("/vin7_100k", "pures", "ambiguous channel"),
            ("/mt6368-efuse/nvmem-layout/calibration@52", "reg", "incorrect binding"),
            ("/realme-temp", "temperature-lookup-table", "incorrect binding"),
            ("/thermal-sensor@1c8050d4", "reg", "TIA resource"),
            ("/thermal-zones/pmic6363_vs2", "thermal-sensors", "incorrect binding"),
            ("/mt6368-auxadc/chip_temp", "channel", "ambiguous channel"),
            ("/thermal-zones/chargeric_temp_ntc", "polling-delay", "review policy"),
            ("/thermal-zones/soc_max/trips/soc_max_crit@0", "temperature", "critical"),
        ):
            with self.subTest(node=suffix, key=key):
                t = nodes(CANDIDATE.read_bytes())
                s, = (v for path, v in t.items() if path.endswith(suffix))
                s[key] = s[key][:-1] + bytes([s[key][-1] ^ 1])
                with self.assertRaisesRegex(ValueError, cause):
                    compare(self.stock, t)


if __name__ == "__main__":
    unittest.main()
