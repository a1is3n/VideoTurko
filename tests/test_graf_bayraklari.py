import pathlib
import re
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

DIT = "SD_DIT_GRAPH_SIZE=655360"
VAE = "SD_VAE_GRAPH_SIZE=786432"


class GrafBayraklari(unittest.TestCase):
    def test_ps1_blok_var(self):
        s = (ROOT / "scripts/uret.ps1").read_text(encoding="utf-8")
        self.assertIn("$Kare -gt 379 -and -not $MotorStock", s)
        self.assertIn("'SD_DIT_GRAPH_SIZE' = '655360'", s)
        self.assertIn("'SD_VAE_GRAPH_SIZE' = '786432'", s)
        self.assertIn("if (-not [Environment]::GetEnvironmentVariable($gk))", s)

    def test_sh_blok_calisir(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash yok")
        s = (ROOT / "scripts/uret.sh").read_text(encoding="utf-8")
        m = re.search(r"^# 379 kareden.*?^fi$", s, re.S | re.M)
        self.assertTrue(m)
        satirlar = [
            "set -euo pipefail",
            "sim(){ KARE=$1; IKI_ASAMA=1; ENV1=(A=1); ENV2=(B=1)",
            m.group(0),
            'echo "E1=${ENV1[*]}|E2=${ENV2[*]}"; }',
            "sim 379; sim 481; SD_VAE_GRAPH_SIZE=7 sim 481",
        ]
        r = subprocess.run([bash, "-c", "\n".join(satirlar)], capture_output=True, text=True)
        sat = [l for l in r.stdout.splitlines() if l.startswith("E1=")]
        self.assertEqual(sat[0], "E1=A=1|E2=B=1")
        self.assertEqual(sat[1], "E1=A=1 %s %s|E2=B=1 %s %s" % (DIT, VAE, DIT, VAE))
        self.assertEqual(sat[2], "E1=A=1 %s|E2=B=1 %s" % (DIT, DIT))


if __name__ == "__main__":
    unittest.main()
