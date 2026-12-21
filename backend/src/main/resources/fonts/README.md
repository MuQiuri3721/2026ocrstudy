# ZhiYue CJK Regular

用于 Java PDFBox 中文复习卷的内置 TrueType 字体，避免 Linux 服务器缺少系统中文字体时把正文替换成问号。

- 原始字体：Noto Sans SC，当前开发机已安装的 `NotoSansSC-VF.ttf`。
- 上游：https://github.com/google/fonts/tree/main/ofl/notosanssc
- 版权：Copyright 2014–2021 Adobe，Reserved Font Name 为 `Source`。
- 许可证：同目录 `OFL.txt`（SIL Open Font License 1.1），与上游许可证一并保留。
- 转换：使用 fontTools.varLib.instancer 将 wght 固定为 400，保留完整字形集及版权和许可元数据；修改名称表为 `ZhiYue CJK Regular`，避免沿用保留名称。
- 应用只在生成 PDF 时按使用字形嵌入子集；不向操作系统安装字体。
