# Blender 辅助图形

这两个模板只负责立体组件。先从方法或数据核实数量和冻结位置，选用相符的模板。示例数字来自教学数据。原方法不适配模板时保留二维图，或根据实际几何另建场景。对比实测图要保留原图像素和判定依据。

## 后台运行

实测环境为 Blender 4.5 LTS。命令从技能根目录运行。选择可执行文件的实际路径，普通 Python 环境无需安装 bpy。先复制、修改所需输入，输出写入项目中的独立目录。重复运行会刷新该目录的同名结果。

```powershell
$blender = (Get-Command blender -ErrorAction Stop).Source
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/blender_parts.py -- --scene encoder --input assets/orthogonal.json --out ./output/encoder
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/blender_parts.py -- --scene mask --input assets/counting.json --out ./output/mask
```

未加入 PATH 时，将 `$blender` 直接设为本机 blender.exe 的路径。默认优先用可用的 OptiX 设备，未找到时选择 CPU。驱动或显存导致失败时，可在分隔符 `--` 后追加 `--cpu`。默认 16 个采样，可用 `--samples 32` 提高采样后复核。脚本只在后台创建新场景。

## 输入与对应关系

- **编码器** 读取 `kind=stack` 的节点，默认 ID 为 `encoder`，可通过 `--node` 选择。明确提供整数 `layers` 和 `frozen`。范围为 2 至 12 层，前 0 至全部层可冻结。银灰色对应连续的冻结前缀，蓝色对应其余层。如果冻结位置不连续，这个模板不适用。面板表面的纹理不表示实际张量尺寸。
- **掩码** 使用 `density`、`mask` 两个 ID 下的 `values`。两者都是 6×6 的数值数组，密度在 0 到 1 之间，掩码只取 0 或 1。可选 `masked` 必须等于逐格乘积，允许 1e-7 的绝对误差。原始网格的第一行对应远端，蓝柱表示密度，橙框表示掩码取 1。有效格内的零密度没有柱体。不能为适配模板擅自裁剪或归一化测量值。

## 组装和检查

1. 编码器导出 `encoder.blend`、第 103 帧透明图 `encoder.png` 和 `encoder-anchors.json`。锚点按帧序从零索引，图像为 1200×900，原点在左上。第 103 帧对应索引 102。每层提供正面顶端 top、正面底端 foot、背面顶端 back 和正面中心 anchor。可据此放引线，缩放、裁切后要同步转换坐标。
2. 掩码导出 `mask.blend` 和两张 1000×830 透明图。第 12 帧 `density.png` 表示原始密度，第 68 帧 `masked.png` 表示应用掩码后的密度。完整场景带关键帧，按 15 帧每秒设置，生成脚本只渲染所列静帧。
3. 用工作副本中独立的 `image` 节点引用透明图，例如 `{"id":"enc_view","kind":"image","file":"encoder/encoder.png","at":[500,300],"size":[480,360]}`。路径相对图 JSON。更新连接引用，保留原始数据 JSON。按 [制图参数](figure.md) 绘制总图。图像不会自动复用 stack 的分组文字，请在 notes 和 marks 中放置必要的范围、图例和引线。
4. 逐一核对层号及分组，用原表复算掩码有效数与密度和。用白底与实际演示底色各看一次，放大查看阴影边界，缩小查看分支和编号。立体插图在 SVG、PDF 或 Draw.io 中是内嵌位图，独立编辑几何需要 .blend。随交付提供渲染素材和原数据。跨机打开工程时检查编号字体，必要时替换为当地可用的等宽字体。
