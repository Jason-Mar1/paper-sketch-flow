"""Run the included offline demo or render a local JSON drawing specification."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
DEMO = HERE / "assets" / "yolov5s"
ENV = HERE / ".paper-sketch-env"
TRANSLATIONS = {
    "三尺度目标检测": "Multi-scale detection",
    "输入图像": "Input", "主干提取": "Backbone",
    "自顶向下融合": "Top-down", "自底向上融合": "Bottom-up",
    "等比缩放与补边": "Letterbox", "步长 2 卷积": "Conv / 2",
    "步长 2": "Stride 2", "上采样 ×2": "Upsample ×2",
    "读图提示": "Key", "C  为通道拼接": "C = Concat",
    "编号对应配置层": "IDs = layer indices", "尺寸按高、宽、": "Tensor shape:",
    "通道数排列": "H × W × C",
    "按作用合并连续算子，保留四处拼接和三路检测输入。": "Grouped layers. Four concatenations and three detection scales.",
    "立体网格示意张量形状，颜色不表示激活值。": "Grids illustrate shapes, not activations.",
}


def prepare():
    import venv
    python = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        print("Creating an isolated environment in", ENV, flush=True)
        venv.EnvBuilder(with_pip=True).create(ENV)
    # Keep the first download and all installed packages local to this environment.
    probe = subprocess.run([str(python), "-c", "import matplotlib, PIL"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if probe.returncode:
        subprocess.run([str(python), "-m", "pip", "install", "-r",
                        str(HERE / "requirements.txt")], check=True)
    return python


def demo_spec(work, english):
    from matplotlib import font_manager
    spec = json.loads((DEMO / "yolov5s.json").read_text(encoding="utf-8"))
    fonts = {entry.name for entry in font_manager.fontManager.ttflist}
    cjk = next((font for font in (
        "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Noto Sans SC",
        "Source Han Sans SC", "SimHei", "WenQuanYi Micro Hei", "Heiti SC",
        "Arial Unicode MS", "SimSun") if font in fonts), None)
    if english or not cjk:
        print("Using English demo labels and bundled DejaVu Sans.")
        spec["title"] = "YOLOv5s multi-scale detection"
        for note in spec["notes"]:
            for phrase, label in TRANSLATIONS.items():
                note["text"] = note["text"].replace(phrase, label)
        spec["fonts"] = {"zh": "DejaVu Sans", "latin": "DejaVu Sans"}
    else:
        spec["fonts"]["zh"] = cjk
        if "Arial" not in fonts:
            spec["fonts"]["latin"] = "DejaVu Sans"
    for node in spec["nodes"]:
        if node.get("file"):
            shutil.copyfile(DEMO / node["file"], work / node["file"])
    path = work / "yolov5s.json"
    path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--setup", action="store_true", help="Install dependencies in a local virtual environment if needed.")
    ap.add_argument("--english", action="store_true", help="Use English labels for the built-in example.")
    ap.add_argument("--input", type=Path, help="Render your own drawing JSON instead of the demo.")
    ap.add_argument("--out", type=Path, default=HERE / "preview")
    args = ap.parse_args()
    if sys.version_info < (3, 10):
        ap.error("Use Python 3.10 or newer (3.12 recommended).")
    os.environ.update(MPLBACKEND="Agg", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    if args.setup:
        python = prepare()
        return subprocess.call([str(python), str(HERE / "quickstart.py")] +
                               [a for a in sys.argv[1:] if a != "--setup"])
    try:
        import matplotlib, PIL
    except ImportError:
        ap.error("Dependencies missing. Run this script with --setup or install requirements.txt.")
    output = args.out.resolve()
    with tempfile.TemporaryDirectory(prefix="paper-sketch-") as folder:
        source = args.input.resolve() if args.input else demo_spec(Path(folder), args.english)
        subprocess.run([sys.executable, str(HERE / "scripts/render.py"), str(source),
                        "--out", str(output), "--parts"], check=True)
        if not args.input:
            subprocess.run([sys.executable, str(HERE / "scripts/compare.py"),
                            str(DEMO / "boxes.png"), str(output / "yolov5s.png"),
                            "--yolov5s", "--out", str(output / "compare.html")], check=True)
    print("Done. Open", output / (source.stem + ".svg"))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, subprocess.CalledProcessError) as error:
        raise SystemExit("Setup or render failed: " + str(error))
