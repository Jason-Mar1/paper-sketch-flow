"""Offline smoke tests for paper-sketch-flow.

Run from the repository with `python tests/smoke.py`. Use `--root PATH` to
test a different checkout. Requires Python, Pillow and Matplotlib.
All generated files and Matplotlib caches are kept in a temporary directory.
"""
import argparse
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile

sys.dont_write_bytecode = True
parser = argparse.ArgumentParser(add_help=False)
parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
args, unittest_args = parser.parse_known_args()
ROOT = args.root.resolve()
sys.path.insert(0, str(ROOT / "scripts"))


def figure():
    # The test drawing uses Latin text and Matplotlib's bundled DejaVu Sans.
    return {
        "title": "Flow", "source": "Synthetic test figure",
        "legend": {"main": "Primary flow"},
        "canvas": [600, 280], "fonts": {"latin": "DejaVu Sans"},
        "nodes": [
            {"id": "input", "kind": "text", "value": "Input", "at": [120, 140]},
            {"id": "output", "kind": "text", "value": "Output", "at": [480, 140]},
        ],
        "edges": [{"from": "input", "to": "output"}],
        "main_path": ["input", "output"],
    }


class Smoke(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="paper-sketch-test-")
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.env = os.environ.copy()
        self.env["MPLCONFIGDIR"] = str(self.dir / "mpl")
        self.env["PYTHONDONTWRITEBYTECODE"] = "1"
        self.env["MPLBACKEND"] = "Agg"

    def run_script(self, script, *arguments):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / script), *map(str, arguments)],
            cwd=str(self.dir), env=self.env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=120,
        )

    def write_spec(self, spec):
        source = self.dir / "example.json"
        source.write_text(json.dumps(spec), encoding="utf-8")
        return source

    def test_bundled_examples_have_valid_graphs(self):
        from flow import build
        for name in ("linear.json", "orthogonal.json"):
            with self.subTest(example=name):
                source = ROOT / "assets" / name
                spec = json.loads(source.read_text(encoding="utf-8-sig"))
                scene = build(spec, source.parent)
                self.assertTrue(scene.nodes)
                self.assertTrue(scene.edges)

    def test_duplicate_id_is_rejected(self):
        spec = figure()
        spec["nodes"][1]["id"] = "input"
        result = self.run_script("render.py", self.write_spec(spec),
                                 "--out", self.dir / "out", "--strict")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("unique", result.stderr.lower())
        self.assertFalse((self.dir / "out" / "example.svg").exists())

    def test_exports_are_editable_and_office_fonts_explicit(self):
        from PIL import Image
        result = self.run_script("render.py", self.write_spec(figure()),
                                 "--out", self.dir / "out", "--strict", "--scale", "1", "--parts")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        prefix = self.dir / "out" / "example"
        svg = ET.parse(str(prefix) + ".svg").getroot()
        groups = {node.get("id") for node in svg.iter() if node.get("id")}
        self.assertTrue({"node-input", "node-output"}.issubset(groups))
        labels = list(svg.iterfind(".//{*}text"))
        self.assertTrue(any("Input" in "".join(n.itertext()) for n in labels))
        self.assertTrue(all(n.get("font-size") and n.get("font-family") for n in labels))
        with Image.open(str(prefix) + ".png") as image:
            self.assertEqual(image.size, (600, 280))
            image.verify()
        cells = ET.parse(str(prefix) + ".drawio").findall(".//mxCell")
        self.assertTrue(any(c.get("value") == "Input" for c in cells))
        self.assertTrue(Path(str(prefix) + ".pdf").read_bytes().startswith(b"%PDF-"))
        with zipfile.ZipFile(str(prefix) + ".parts.zip") as parts:
            self.assertIsNone(parts.testzip())
            layout = json.loads(parts.read("layout.json"))
            self.assertEqual(layout["canvas"], [600, 280])
            records = layout["parts"]
            self.assertTrue({"node-input", "node-output"}.issubset({r["group"] for r in records}))
            for record in records:
                part = ET.fromstring(parts.read(record["file"]))
                self.assertTrue(part.tag.endswith("svg"))
                self.assertGreater(record["width"], 0)
                self.assertGreater(record["height"], 0)

    def test_offline_comparison_and_ratio_validation(self):
        from PIL import Image
        before, after, bad = (self.dir / n for n in ("before.png", "after.png", "bad.png"))
        for path, size, color in ((before, (200, 100), "white"), (after, (400, 200), "blue"),
                                  (bad, (100, 100), "red")):
            Image.new("RGB", size, color).save(path)
        page = self.dir / "comparison.html"
        result = self.run_script("compare.py", before, after, "--out", page,
                                 "--title", "A < B", "--left", "Before", "--right", "After")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        html = page.read_text(encoding="utf-8")
        self.assertEqual(html.count("data:image/png;base64,"), 2)
        self.assertIn("A &lt; B", html)
        self.assertNotIn("@@", html)
        invalid = self.dir / "invalid.html"
        result = self.run_script("compare.py", before, bad, "--out", invalid)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(invalid.exists())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], *unittest_args], verbosity=2)
