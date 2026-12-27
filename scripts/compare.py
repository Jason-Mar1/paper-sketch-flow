"""Create an offline split-view comparison of two registered PNG figures."""
import argparse
import base64
from html import escape
from pathlib import Path
import re
from PIL import Image

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "compare.html"


def read_image(path):
    with Image.open(path) as im:
        if im.format != "PNG" or getattr(im, "is_animated", False):
            raise ValueError(f"需要静态 PNG 文件，收到 {path.name}")
        w, h = im.size
        im.verify()
    return w, h, base64.b64encode(path.read_bytes()).decode("ascii")


def labels(yolo):
    if yolo:
        return dict(TITLE="同一份 YOLOv5s，两种画法", BRAND="YOLOv5s 图形对照",
                    HEAD="同一份 <span>YOLOv5s</span>，<span>两种画法</span>",
                    INTRO="这两张图按同一份 v7.0 配置绘制。拖动分割线，看看两版如何画出特征、拼接和检测头。",
                    LEFT="普通方框", RIGHT="手绘 Skill", CENTER="放大拼接", END="放大检测头",
                    FOOT="两版都依据 Ultralytics YOLOv5s v7.0 配置绘制，方框版为本次制作的对照样图。图片已内嵌，可离线使用。",
                    NOTES=[("特征怎么表示", "比较文字方框与网格张量。彩色网格示意形状，尺寸以标注为准。"),
                           ("拼接怎么走", "查看四处 Concat，沿连接线追踪上采样、下采样和跨层输入。"),
                           ("三路如何汇合", "在检测头处核对第 17、20、23 层的三路输入与对应尺度。")])
    return dict(TITLE="结构图重画前后", HEAD="结构图重画前后", BRAND="论文手绘流程图",
                INTRO="拖动红线切换两种画法，也可以单独查看一张图，或上下对照。",
                LEFT="原图", RIGHT="重绘", CENTER="放大中部", END="放大右侧",
                FOOT="由 paper-sketch-flow 制作，图片已内嵌，可离线使用。",
                NOTES=[("先看主线", "从输入追到输出，看看主路径是否容易辨认。"),
                       ("再看分支", "放大连接处，核对各条支路的方向与汇合位置。"),
                       ("最后看标注", "对照两张图中的符号、尺寸和文字，确认含义。")])


def build(args):
    if args.out.suffix.lower() not in (".html", ".htm") or args.out.resolve() in (
            TEMPLATE.resolve(), args.before.resolve(), args.after.resolve()):
        raise ValueError("输出需另存为 HTML 文件")
    w, h, before = read_image(args.before)
    w2, h2, after = read_image(args.after)
    if w * h2 != w2 * h:
        raise ValueError(f"请先对齐画布宽高比，当前为 {w}×{h} 和 {w2}×{h2}")
    if args.yolov5s and w * 1184 != 2200 * h:
        raise ValueError("--yolov5s 仅用于本技能附带的 YOLOv5s 总图模板")
    data = labels(args.yolov5s)
    if args.title:
        data["TITLE"] = data["HEAD"] = escape(args.title)
    if args.left:
        data["LEFT"] = escape(args.left)
    if args.right:
        data["RIGHT"] = escape(args.right)
    data["NOTES"] = "\n".join(
        f'<div class="note"><b>{i:02d}　{escape(t)}</b><p>{escape(d)}</p></div>'
        for i, (t, d) in enumerate(data["NOTES"], 1))
    data.update(W=str(w), H=str(h), BEFORE=before, AFTER=after)
    out = re.sub(r"@@([A-Z]+)@@", lambda m: data[m[1]], TEMPLATE.read_text(encoding="utf8"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(out, encoding="utf8")
    print(f"{args.out}  |  {w}×{h} + {w2}×{h2}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("before", type=Path)
    ap.add_argument("after", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--title")
    ap.add_argument("--left", help="左侧短标签")
    ap.add_argument("--right", help="右侧短标签")
    ap.add_argument("--yolov5s", action="store_true", help="仅用于内置 YOLOv5s 总图的说明和局部定位")
    args = ap.parse_args()
    try:
        build(args)
    except (OSError, ValueError, SyntaxError) as e:
        ap.error(str(e))


if __name__ == "__main__":
    main()
