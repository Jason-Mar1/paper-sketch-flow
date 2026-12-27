# 从方法描述到可编辑的图

## 直接运行

选择能导入 `matplotlib` 和 `PIL` 的 Python，命令以技能目录为基准。使用绝对路径时不需要切换目录。原文件名决定输出前缀，同名重跑会替换这些导出结果，原始 JSON 和输入图片会保留。

```powershell
python scripts/render.py assets/orthogonal.json --out ./preview --scale 2 --strict
```

若缺依赖，在适合该项目的独立环境中安装 `matplotlib` 和 `Pillow`。未找到指定字体会尝试常见可用字体并记录告警。用 `fonts.zh` 和 `fonts.latin` 指定本机字体族名。SVG 和 Draw.io 以查看端的字体为准，跨设备展示可优先用 PDF、PNG。

## 写一个输入

只有 `nodes` 的顺序图默认按数组顺序从左向右排列并连接。仅在确实是顺序关系时使用。先从 [linear.json](../assets/linear.json) 改起。分支、残差和循环用显式布局，画布以像素计，左上角为原点，纵坐标向下。手动模式要求每个节点有中心点 `at`，同时列出所有连线。没有连线时显式传空数组。每个节点的 `size` 是图形本体宽高，标题、公式和注释另占空间。

```json
{
  "title": "两个特征逐元素相加",
  "source": "等尺寸特征相加的教学示意",
  "canvas": [960, 480],
  "legend": {"main": "主分支及输出", "accent": "残差分支"},
  "main_path": ["x", "merge", "z"],
  "nodes": [
    {"id":"x","kind":"tensor","at":[130,150],"size":[112,120],"label":"主分支"},
    {"id":"r","kind":"tensor","at":[130,355],"size":[112,120],"role":"accent","label":"残差分支"},
    {"id":"merge","kind":"sum","at":[455,150],"size":[52,52]},
    {"id":"z","kind":"tensor","at":[780,150],"size":[112,120],"label":"输出","formula":"Z=X+R"}
  ],
  "edges": [
    {"from":"x","to":"merge","math":"X"},
    {"from":"r","to":"merge","ports":"rb","via":[[455,355]],"role":"accent","math":"R"},
    {"from":"merge","to":"z"}
  ]
}
```

上例的残差支路从张量右侧出发，从加号底部进入，端口为 `rb`。更复杂的走线见 [orthogonal.json](../assets/orthogonal.json)。

## 图元与标签

每个节点用唯一英文 `id`，首字符为字母，后接字母、数字、下划线或连字符。标签可用中英文。将示意用的内部网格或色阶与真实的实验测量值区分开。

| kind | 图形 | 参数与限制 |
|---|---|---|
| `image` | 原始图片、掩码或实测输出 | `file` 指向本地文件，推荐相对 JSON 的路径。等比放入并嵌入导出文件，不虚构检测框 |
| `grid` | 分块或权重矩阵 | `rows`、`cols` 各 1–24。可传同形 0–1 矩阵 `values`，不传为均匀示意 |
| `stack` | 多层结构 | `layers` 为 1–48，`frozen` 是起始连续冻结层数。`ranges` 两段文字标出冻结、训练范围。非连续冻结请改用多组图元 |
| `tensor` | 网格张量 | `grid` 是前表面网格细分，`slices` 是厚度细分，真实张量维度另用公式标注 |
| `strip` | 向量或通道条 | `cells` 为 1–96。可给一维 0–1 数组 `values`，方向由宽高确定 |
| `sum`、`product`、`concat` | 加、乘、拼接 | 前两种用圆内加号、乘号。拼接默认用双竖线，`symbol` 可改。另标出运算语义和轴 |
| `project`、`combine` | 向量正交分解、补入并归一化 | 专用于单位主向量上的投影与非零正交残差。参数 `g`、`r`、`residual` 或 `delta`、`result` 可改数学标记。`combine.alpha` 是图示补入量，范围 (0, 0.65]。超出范围改用自定义几何，不要篡改原值 |
| `scores` | 0–1 分数与阈值 | `scores` 是含 `label`、`value` 的列表，`display` 可指定精度。`thresholds` 和等长的 `cut_roles` 标出对照阈值。预留 `left_pad`、`right_pad` 给名称、数字 |
| `text`、`math` | 无框标签或公式 | 提供 `value` 和可选 `text_size`。本体 `size` 作为连线避让范围 |
| `custom` | 自定义关系或操作 | 见下方局部坐标约定 |

- 在节点写 `label`、`caption`、`formula` 分别作标题、补充文字与独立公式，配套选项为 `label_size`、`label_side`（top/bottom）、`caption_size`、`formula_size`，也能分别设置 `*_role`。不要把同一信息重复写三次。
- 数学字段用 Matplotlib MathText 支持的 LaTeX 子集，无美元符号。JSON 中反斜杠写两次，例如 `"formula":"f_p=\\sum_{r\\in V} w_r z_r"`。普通标签中的下标或命令不会自动排版。无法解析时核对公式或另用合适的矢量数学排版工具，勿以渲染失败为由修改数学定义。
- `style` 默认为 `paper`，板书示意可设 `pen`。配色由 `colors` 中的语义角色映射到十六进制颜色。默认 `main` 蓝、`accent` 红、`frozen` 灰、`ink` 深墨、`muted` 灰蓝。给用到的强调色写 `legend`，它保存进检查记录。读者需要看见的解释请用标题、直接标注或图注，程序不自动加图例。
- `notes` 放画布上的局部说明，每条给 `at`、`text` 或 `math`，可选 `size`、`align`（left/center/right）、`role`、`bold` 和 `font`。`marks` 是引导线，给绝对坐标 `points`，按需指定 `lw`、`arrow`、`dash`、`role`。
- `custom.parts` 的局部坐标在 0 到 1 之间，以节点左上为原点。`kind` 可为 `line`（points、arrow、dash）、`polygon`（points、fill）、`ellipse`（at、两个半径 r、fill）、`text` 或 `math`（at、value、size、align）。`role` 和 `fill` 写颜色角色，线宽 `lw` 和字号仍用像素。仅在已有图元不能准确表达方法时使用。

## 连线和验收

- `edges` 中的 `from` 和 `to` 引用节点。`ports` 依次为起点和终点的侧面，l/r/t/b 对应左、右、上、下。`start_offset`、`end_offset` 是沿边偏移的像素，正值向右或向下。`gap` 控制线与图元间距。`via` 为按行进顺序列出的折点。各段应让出文字和箭头的空间。
- `main_path` 列出主线的节点 ID，每一跳必须有真实的有向边。其余分支和跳连也须显式列出。`dash` 用于有定义的特殊连线，给 `meaning` 并在图内说明。边的 `label` 或 `math` 默认放在最长段上方，用 `at` 微调。独立放大的节点可设 `inset: true`，不改变真实拓扑。
- `--scale` 取 1 到 4，仅改变 PNG 分辨率。渲染输出 `.svg`、`.drawio`、`.pdf`、`.png`，另外给出 `.small.png`、灰度模糊图 `.squint.png` 和 `.audit.json`。返回 1 表示输入或导出失败，`--strict` 下返回 2 表示有待处理告警并保留预览。
- `--parts` 额外导出 `.parts.zip`，每个节点、连接和标注各有一个透明 SVG。压缩包中的 `layout.json` 记录图元相对于原图左上角的像素位置和宽高。可解压后选取任意图元插入演示文稿。改动输入后请带相同参数重跑，以同步更新拆件。
- 自动检查涵盖节点和边的引用、主线、颜色理由、标注越界或重叠、拥挤的箭头、连接线与文字或节点的冲突，以及 SVG 分组、Draw.io 结构、PNG 尺寸。自定义图形内部遮挡、箭头之间交叉、字体替换、其他软件的最终显示及科学正确性仍需人工检查。先改布局，再看最终稿件尺寸下的预览。
