# Paper Sketch Flow · 论文手绘流程图

把论文方法、代码或模型配置整理成可编辑的科研图。先核对每条支路的来源，再用颜色、网格和箭头讲清计算过程。支持 **SVG、Draw.io、PDF、PNG** 和独立 SVG 组件。

[下载 Skill 安装包](https://github.com/Jason-Mar1/paper-sketch-flow/releases/latest/download/paper-sketch-flow.zip) · [下载 YOLOv5s 示例文件](https://github.com/Jason-Mar1/paper-sketch-flow/releases/latest/download/yolov5s-example.zip) · [在 PowerPoint 中修改 SVG](references/powerpoint.md)

![YOLOv5s 结构图，展示主干、四处拼接和三尺度检测输入](docs/preview.png)

从第 22 层的圆圈 C 往回看，左边的输入来自第 10 层，上方来自第 20 层经过第 21 层卷积后的输出。图里把这次卷积写在了箭头旁。放大查看 [原尺寸 PNG](docs/preview.png) 或对照 [模型配置](https://github.com/ultralytics/yolov5/blob/v7.0/models/yolov5s.yaml#L35-L44)。

## 安装到 Codex

下载上面的安装包，解压至用户的 [Skills 目录](https://developers.openai.com/api/reference/cli)，使文件位于 `~/.agents/skills/paper-sketch-flow/SKILL.md`。也可以用 Git 安装。下面的命令适用于 PowerShell、bash 和 zsh。

```sh
git clone https://github.com/Jason-Mar1/paper-sketch-flow.git "$HOME/.agents/skills/paper-sketch-flow"
cd "$HOME/.agents/skills/paper-sketch-flow"
python -m pip install -r requirements.txt
```

建议使用 Python 3.10–3.12 的独立环境。确保 Codex 调用的 Python 能导入 Matplotlib 和 Pillow。中文图需要微软雅黑、思源黑体、Noto Sans CJK SC 等可用字体。内置示例可以离线渲染，无需下载模型权重或安装 Blender。

## 第一次使用

在 Codex 中附上论文方法段、模型配置或原图，输入下面的要求。

> $paper-sketch-flow 按附件重画结构图。先核对每个拼接点的两路输入，给主干、上采样和下采样分别配色。保留跨层连接，合并的算子标在箭头上。导出分组 SVG、Draw.io、PDF、高清 PNG 和独立组件。

Codex 负责理解材料，整理节点、连线和布局。渲染脚本读取绘图 JSON。换用自己的模型时，请按照实际结构更新层号和张量尺寸。

## 直接运行示例

在技能根目录执行以下命令。

```sh
python scripts/render.py assets/yolov5s/yolov5s.json --out preview --scale 2 --strict --parts
python scripts/compare.py assets/yolov5s/boxes.png preview/yolov5s.png --yolov5s --out preview/compare.html
```

打开 `preview/compare.html` 可离线拖动分割线。页面中的方框版由同一配置绘制，供比较画法。要与 AI 直接生图比较，保留真实的首张结果，见[对照方法](references/direct-vs-skill.md)。

| 要做什么 | 打开什么 |
| --- | --- |
| 在 PPT 里选中单个部件 | 用 `yolov5s.svg`，或解压 `yolov5s.parts.zip` 取出独立图元 |
| 修改连线和文字 | 在 diagrams.net 中打开 `yolov5s.drawio` |
| 插入论文或报告 | `yolov5s.pdf` 或 `yolov5s.png` |
| 检查图面 | 查看 `yolov5s.audit.json`、缩略图和灰度预览，再逐条复核连接 |

本例导出 78 组图元。PowerPoint 中先插入 SVG，右键选择「转换为形状」，仍然整组选中时再取消组合。Office 可能把文字转成轮廓，内嵌的街景和三维网格按图片整体编辑。可以先试试[纯矢量练习图](assets/powerpoint/practice.svg)，然后看[改色与补层号后的效果](assets/powerpoint/edit.svg)。

## 更多例子

- [最小顺序图](assets/linear.json) 与 [自定义 JSON 说明](references/figure.md)
- [多分支与公式](assets/orthogonal.json) 和 [密度计数](assets/counting.json)
- [YOLOv5s 的连接检查](references/yolov5s.md) 与 [可选的 Blender 立体插图](references/blender.md)

公开示例使用 AI 生成的公交街景。三张 Blender 网格插图示意特征形状和通道分组，不代表实测激活值。图中的层号和尺寸对应 YOLOv5s v7.0、640 × 640 输入。

## 维护与测试

```sh
python tests/smoke.py
```

离线测试覆盖图结构、重复节点检查、分组与字体、导出文件和交互对比页。通过自动检查后，仍需核对图中表达的算法与原始材料是否一致。

## English

Paper Sketch Flow is a Codex skill for turning research methods and model configurations into editable diagrams. Install the [release ZIP](https://github.com/Jason-Mar1/paper-sketch-flow/releases/latest/download/paper-sketch-flow.zip) under `~/.agents/skills/`, install the Python dependencies, and invoke `$paper-sketch-flow` with a paper excerpt or a model configuration. You can request English labels. The CLI renders a JSON drawing specification and exports grouped SVG, Draw.io, PDF, PNG and individual SVG parts.
