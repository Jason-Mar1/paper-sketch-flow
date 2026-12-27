# 在 PowerPoint 里修改 SVG

需要把图放进幻灯片时，先交付 .svg 原稿，另存一份编辑副本。若需要分开摆放组件，渲染时加 `--parts`。其中的 layout.json 记录原图坐标。原文件中有多少个 SVG 组与 Office 转换后会得到多少个形状是两件事。

## Windows 桌面版的操作

1. 打开一张空白幻灯片。在「插入」中选「图片」，再从「此设备」选择 .svg 文件。选中后可以先等比缩放，检查所有标题、公式、节点、线条、嵌入图片和字体。提供的 [练习图](../assets/powerpoint/practice.svg) 只画第 22 层的两条输入，适合第一次练习。
2. 右键单击 SVG，使用「转换为形状」。出现确认提示时同意。仅插入时它还是一个图形，不能跳过转换直接当组合拆开。如果转换后仍以组为单位被选中，使用 Ctrl + Shift + G 取消组合，点空白处后选择目标图元。
3. 修改线条时使用「形状格式」下的「形状轮廓」。实心箭头是封闭形状时，选「形状填充」。箭头和线身如果拆成不同对象，要分别设置，或按 Ctrl 多选。框选前留意特征块和箭头的层级。
4. 拖动单独图元，按方向键微调。文字仍是文本框时双击或按 F2 编辑。若转换后是轮廓，删掉要替换的旧标签后用新文本框放回同一位置。使用 [改后示例](../assets/powerpoint/edit.svg) 对照第 21 层的深蓝箭头和层号。
5. 选中相关对象后按 Ctrl + G 重新组合，保存为 .pptx。只改页面时保留 SVG 源文件。

## 兼容性与核验

- 有些 PowerPoint 版本不提供「转换为形状」。可将 `.parts.zip` 内需要的图元作为单独 SVG 插入，或制作含原生箭头和文本框的 PPTX。若用户明确要逐字编辑，应优先提供真正的 PPTX 文本框。
- 导出的普通 SVG 文字使用显式 font-size、font-family 等属性。PowerPoint 对 CSS font 简写的支持可能不完整。看到字号变化时先核对字体和 SVG 样式，再用目标版本渲染验证。
- 数学公式、已转曲文字通常需要回到源文件改。嵌入照片、Blender 透明图只能作为图像整体移动、缩放或替换。需要编辑内部网格时应使用源工程。
- 明确区分实际导入验证、转换菜单操作示意和原生 PPTX 对象编辑验证。不要承诺所有文字转换后仍为文本框。

微软说明见 [编辑 SVG 图像](https://support.microsoft.com/zh-cn/office/graphics-visuals/edit-svg-images-in-microsoft-365) 和 [组合与取消组合的快捷键](https://support.microsoft.com/zh-cn/office/keyboard-shortcuts-for-working-with-shapes-text-boxes-and-wordart)。
