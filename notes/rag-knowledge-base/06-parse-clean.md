# 文档解析与清洗：三格式、标题层级、去重门槛

## 一句话说清

入库第一步是把 PDF / DOCX / TXT 抽成纯文本：PDF 用 pypdfium2 逐页取字（提不到字判为扫描件转 OCR），DOCX 用 python-docx 且把标题大纲级别翻成 Markdown 的 `#`，TXT 直接读；随后统一做清洗、过短丢弃、MD5 去重。

## 要解决的问题

1. 三种文件格式分别怎么解析？
2. 为什么 PDF 解析从 PyPDF2 换成了 pypdfium2？
3. Word 的标题样式怎么保留成切块能用的结构？
4. 清洗要去掉哪些噪声？
5. 哪些块不能要？

## 知识地图

```
上传文件
 ├─ .pdf  → pypdfium2 逐页 get_text_range() → join("\n")
 │            └─ 无文本或平均每页 <20 字 → 判定扫描件 → ocr_pdf(path)
 ├─ .docx → python-docx 逐段；w:outlineLvl 0/1/2 → "# " / "## " / "### "
 └─ .txt  → read_text(encoding="utf-8", errors="ignore")
              ▼
          _normalize：去零宽字符、压空白、合并空行、去页码行
              ▼
          _filter_and_dedupe_chunks：strip → <20 字丢 → MD5 去重
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| pypdfium2 | PDF 解析库，逐页取文本更快、更稳（代码在用） |
| python-docx | DOCX 解析，可读段落与样式 |
| `w:outlineLvl` | Word 大纲级别：0 → 一级标题，1 → 二级，2 → 三级 |
| 扫描件 | 扫描图片组成的 PDF，没有可提取的文本层 |
| MD5 去重 | 对块内容算哈希，内容完全相同只留一份 |
| 噪声 | 零宽字符、连续空行、单独成行的页码等 |

## 流程与对比

**PDF 的「提取不到文字」判断**

```python
pages = []
for page in pdf:                       # pypdfium2
    text = page.get_textpage().get_text_range()
    pages.append(text)
text = "\n".join(pages)
# 如果整份没字，或平均每页有效字符 < _SCANNED_PDF_AVG_CHARS(=20) → 走 OCR
```

**DOCX 的标题保结构**：读每个段落的 `w:outlineLvl`，非空就给它前面加 `#` 前缀（0→`# `，1→`## `，2→`### `）。这样一来，下一步递归切块器按 `\n### `、`\n## `、`\n# ` 的优先级切分时，才认得出「这是标题」。

**清洗规则（`_normalize`）**：
- 去零宽字符（`\u200b`–`\u200f`、`\ufeff`）
- 合并连续空格；把 3 个以上连续换行压成 2 个
- 去掉独立成行的页码（如 `12`）
- 去首尾空白

## 常见误区

- **Word 标题是手写的加粗文本**：没设大纲级别 → `w:outlineLvl` 是 None → 拿不到标题层级，只能按正文切。
- **以为所有 PDF 都能提文字**：扫描件没有文字层，需要 OCR。
- **不检查每页字符数**：白页也算一页，会被平均值拉偏；所以用「平均每页 < 20」这类阈值。
- **忘了 dedupe**：PDF 页眉页脚重复、模板话术重复，会变成许多相同块。
- **docx 里的调试 print**：解析时 console 会刷「标题」字样（源码遗留调试输出），不影响功能。

## 自测（带答案）

1. 代码用哪个库解析 PDF？为什么不直接用 PyPDF2？
   答：pypdfium2，逐页 `get_text_range()`；它比 PyPDF2 性能与准确性更好，也支持页渲染给 OCR 用。
2. DOCX 标题层级怎么判断、怎么变成切块用的标记？
   答：读 `w:outlineLvl`（0/1/2）→ 分别加 `# `/`## `/`### ` 前缀。
3. `_filter_and_dedupe_chunks` 的两条门槛？
   答：strip 后长度 < `MIN_CHUNK_LEN`（20）丢弃；MD5 指纹相同的只留一个。
4. 为什么要有「平均每页 < 20 字」的扫描件判定？
   答：正常 PDF 文字层有字，扫描件的文字层是空的或只有很少字符，靠阈值判断转 OCR。

## 面试题

1. **PDF、Word、TXT 三种文档怎么统一成文本？**
   答：PDF 逐页取字（缺字转 OCR）；DOCX 逐段取文并保留标题层级为 Markdown 前缀；TXT 直接 utf-8 读；最后统一 `_normalize` 清洗。
2. **为什么要把 Word 标题转成 `#` 标记？**
   答：喂给递归切块器，让它按标题优先级切分，保证一节的内容不会被切散、标题不会落到别的块。
3. **解析阶段的质量问题有哪些？**
   答：扫描件提不到字、表格串行、页眉页脚重复、标题层级丢失、编码乱码（utf-8 errors=ignore 兜底）。
