# Paper Sketch Flow · 论文手绘流程图

把论文方法、代码或模型配置整理成可编辑的科研图。先核对每条支路的来源，再用颜色、网格和箭头讲清计算过程。支持 **SVG、Draw.io、PDF、PNG** 和独立 SVG 组件。

[下载 Skill 安装包](https://github.com/Jason-Mar1/paper-sketch-flow/releases/latest/download/paper-sketch-flow.zip) · [下载 YOLOv5s 示例文件](https://github.com/Jason-Mar1/paper-sketch-flow/releases/latest/download/yolov5s-example.zip) · [在 PowerPoint 中修改 SVG](references/powerpoint.md)

![YOLOv5s 结构图，展示主干、四处拼接和三尺度检测输入](docs/preview.png)

从第 22 层的圆圈 C 往回看，左边的输入来自第 10 层，上方来自第 20 层经过第 21 层卷积后的输出。图里把这次卷积写在了箭头旁。放大查看 [原尺寸 PNG](docs/preview.png) 或对照 [模型配置](https://github.com/ultralytics/yolov5/blob/v7.0/models/yolov5s.yaml#L35-L44)。

## 在自己的电脑上试画

只想先看效果或在 PPT 里手改，下载 [YOLOv5s 示例包](https://github.com/Jason-Mar1/paper-sketch-flow/releases/latest/download/yolov5s-example.zip) 就可以。解压后打开 `compare.html` 拖动看两种画法，或把 `yolov5s.svg` 插入 PowerPoint。无需安装 Python。

想在本机重新出图，先安装 [Python](https://www.python.org/downloads/) 3.10 以上版本，推荐 3.12。解压 [Skill 安装包](https://github.com/Jason-Mar1/paper-sketch-flow/releases/latest/download/paper-sketch-flow.zip)，进入有 `quickstart.py` 的文件夹。

| 系统 | 第一次运行 |
| --- | --- |
| Windows | 双击 `run-demo.cmd`，或在 PowerShell 运行 `py -3 quickstart.py --setup` |
| macOS / Linux | 在终端运行 `python3 quickstart.py --setup` |

第一次运行会在当前目录创建 `.paper-sketch-env`，联网安装 Python 依赖。以后在同一个目录运行同一命令即可离线绘图。Linux 如果缺少 venv，请先安装发行版的 Python venv 组件。输出保存在 `preview/`，打开 `preview/yolov5s.svg` 或 `preview/compare.html` 查看。

绘图与对照在本机进行，不需要账号、API 密钥、显卡、模型权重或 Blender。示例优先用中文，缺少合适字体时切换到英文。可以加 `--english` 强制使用英文标签。自定义中文图请安装微软雅黑、思源黑体或 Noto Sans CJK SC 等字体。

### 换成自己的图

将 [assets/linear.json](assets/linear.json) 复制为根目录下的 `my-flow.json`。例如把第一个节点的 `label` 从「图像分块」改为「输入图像」，保存后运行以下命令。macOS / Linux 将 `py -3` 换成 `python3`。

```sh
py -3 quickstart.py --setup --input my-flow.json --out my-output
```

输出文件名跟着 JSON 文件名走。同名重跑会覆盖旧的导出文件。分支和跳连的写法见[绘图配置说明](references/figure.md)。

## 用 Codex 从论文或配置开始


下载上面的安装包，解压至用户的 [Skills 目录](https://developers.openai.com/api/reference/cli)，使文件位于 `~/.agents/skills/paper-sketch-flow/SKILL.md`。也可以用 Git 安装。下面的命令适用于 PowerShell、bash 和 zsh。

```sh
git clone https://github.com/Jason-Mar1/paper-sketch-flow.git "$HOME/.agents/skills/paper-sketch-flow"
cd "$HOME/.agents/skills/paper-sketch-flow"
python -m pip install -r requirements.txt
```

建议用独立 Python 环境安装依赖。若已运行本地示例，可让 Codex 调用目录中 `.paper-sketch-env` 里的 Python。

### 从附件开始

在 Codex 中附上论文方法段、模型配置或原图，输入下面的要求。

> $paper-sketch-flow 按附件重画结构图。先核对每个拼接点的两路输入，给主干、上采样和下采样分别配色。保留跨层连接，合并的算子标在箭头上。导出分组 SVG、Draw.io、PDF、高清 PNG 和独立组件。

Codex 负责理解材料，整理节点、连线和布局。渲染脚本读取绘图 JSON。换用自己的模型时，请按照实际结构更新层号和张量尺寸。

## 直接运行示例

如果当前 Python 已安装 `requirements.txt` 中的依赖，可在技能根目录执行以下命令。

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

Paper Sketch Flow is a Codex skill for turning research methods and model configurations into editable diagrams. Install the [release ZIP](https://github.com/Jason-Mar1/paper-sketch-flow/releases/latest/download/paper-sketch-flow.zip) under `~/.agents/skills/`, install the Python dependencies, and invoke `$paper-sketch-flow` with a paper excerpt or a model configuration. For local use without Codex, run `python quickstart.py --setup --english`. The first run downloads Python dependencies. The CLI renders a JSON drawing specification and exports grouped SVG, Draw.io, PDF, PNG and individual SVG parts.
