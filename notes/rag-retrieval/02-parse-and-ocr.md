# 扫描版 PDF 的 OCR 兜底：pypdfium2 渲染 + 火山通用 OCR

## 一句话说清

电子版 PDF 用 pypdfium2 逐页取字；如果整份没字或平均每页不足 20 字，就判定为扫描件——把每页渲染成 150 DPI 的 PNG，逐页调火山引擎 `OCRNormal` 拿回文本。

## 要解决的问题

1. 读侧为什么又提到了「文档解析」？
2. 什么情况下算扫描件，阈值是多少？
3. OCR 具体做了哪几步？
4. 凭证、错误怎么处理？
5. 为什么要「先文字后 OCR」，不是所有 PDF 都 OCR？

## 知识地图

```
_parse_pdf(path)
  │ pypdfium2 逐页 get_text_range()
  │ avg_chars = len(text) / page_count
  ├─ 文本非空且 avg_chars ≥ 20 → 直接返回文本
  └─ 否则 → 判定扫描版 → ocr_pdf(path)
        ├─ _render_pdf_to_pngs：page.render(scale=150/72≈2.083).to_pil() → PNG bytes
        ├─ _get_visual_service()：校验 volc_access_key / volc_secret_key → VisualService
        └─ _ocr_image_bytes：base64 → service.ocr_api("OCRNormal", {"image_base64": ...})
                → data["line_texts"] 逐行 join("\n") → 按页拼接全文
```

## 核心概念

| 名称 | 值 / 说明 |
| --- | --- |
| `_SCANNED_PDF_AVG_CHARS` | 20（平均每页字符低于它 → 扫描件） |
| `RENDER_DPI` | 150（OCR 效果与速度的折中） |
| `RENDER_SCALE` | `150 / 72 ≈ 2.083`（pypdfium2 基准 72 DPI） |
| `_OCR_ACTION` | `"OCRNormal"`（火山通用 OCR 接口） |
| `volc_access_key` / `volc_secret_key` | 火山引擎凭证，来自 settings（环境变量） |
| `line_texts` | OCR 返回的按行文本数组 |

## 流程与对比

**为什么不用 PyPDF2**：pypdfium2 取文字更快更稳，而且能 `page.render()` 把页面转成图片 —— OCR 兜底正好也要渲染，一个库全包了。

**触发条件有两个**（代码注释）：
1. 整份完全没抽到文本（典型纯扫描件）；
2. 平均每页字符过低（扫描件里个别页有零星可选文字）。

**为什么不全量 OCR**：OCR 是按次收费的，电子版 PDF 直接取文字又快又零成本；只有「文字提不出来」的才走 OCR。

**OCR 四步**：渲染（PDF → PNG）→ 预处理（分辨率选择）→ 识别（调 OCR 接口）→ 文本还原（`line_texts` 拼成整页文本）。

## 常见误区

- **以为 OCR 是解析库自带的**：OCR 要调云服务（火山引擎），有 AK/SK 和费用。
- **渲染 scale 用 1**：72 DPI 太糊，OCR 识别率差；150 DPI 是折中。
- **凭证缺失不报错**：代码在 `_get_visual_service` 就抛 `RuntimeError`，避免网络层超时把问题搞混。
- **OCR 结果按坐标排版**：代码只用 `line_texts` 纯文本，没有版面坐标。
- **忘了异常兜底**：OCR 失败会抛到上层，`ingest` 失败需要重试或改走其他服务。

## 自测（带答案）

1. 扫描件判定的阈值是多少？
   答：`_SCANNED_PDF_AVG_CHARS = 20`，平均每页字符 < 20 或全文为空即判为扫描件。
2. OCR 的渲染 DPI 和 scale 怎么算？
   答：DPI 150，scale = 150/72 ≈ 2.083。
3. 火山 OCR 的调用名和返回字段是什么？
   答：`OCRNormal`，返回 `data["line_texts"]`。
4. 缺火山凭证会怎样？
   答：`_get_visual_service` 抛 `RuntimeError("VOLC_ACCESS_KEY / VOLC_SECRET_KEY 未配置，无法调用火山 OCR")`。

## 面试题

1. **电子版和扫描版 PDF 怎么区别处理？**
   答：先 pypdfium2 取字，平均每页 ≥ 阈值直接用文本；否则渲染成图片走 OCR，最后都产出纯文本。
2. **OCR 失败怎么办？**
   答：抛给上层让 ingest 失败（可重试），或换服务（如 paddleocr）；不要静默返回空文本，否则文档「成功入库」但一问三不知。
3. **OCR 的工程坑有哪些？**
   答：分辨率、按次计费、凭证管理、限流、版面还原（这里只取纯文本）、页码和错误处理。
