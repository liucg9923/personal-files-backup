# 校验与来源记录

- `校验结果.txt`：本次检查的总结。
- `SHA256SUMS`：所有实体文件的 SHA-256 摘要，用来检查后续文件是否发生改动。
- `pdf-qpdf-warnings.log`：qpdf 的警告明细。其中部分课件是线性化 PDF，内部提示表与实际对象长度不完全一致；`pdfinfo` 已成功解析全部 PDF，因此这些被标记为警告，不是损坏。
- `pdf-fatal-failures.log`和 `archive-fatal-failures.log`：严重失败文件。本次应为空文件。

检查方式：PDF 使用 `qpdf --check` 并用 `pdfinfo` 复核；DOCX、PPTX、ZIP、JAR 使用 `unzip -t` 检查压缩包内部结构。
