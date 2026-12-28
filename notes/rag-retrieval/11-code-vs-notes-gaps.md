# 读代码的发现：讲解说法与代码实现的差异

## 一句话说清

讲解是设计稿，代码才是这次的落地；把两边的差异列出来，才算真的「读懂了」：有的差异是升级（pypdfium2、v4 模型），有的是讲解写了而代码还没做（去重、动态 top_k、状态表）。

## 要解决的问题

1. 讲解里说的一些数字和函数，在代码里能找到吗？
2. 差异里哪些是「升级」，哪些是「还没做」？
3. 这些差异会不会影响使用？
4. 你读代码时发现哪些小问题（如调试 print）？
5. 如果要补齐，优先级是什么？

## 知识地图

```
讲解（设计稿）                        代码（当前实现）
  text-embedding-v3         →         text-embedding-v4
  PyPDF2                    →         pypdfium2
  knowledge_docs 状态表     →         无这张表
  BackgroundTasks 异步       →         同步 ingest_from_bytes
  chunk 1000 / overlap 150  →         500 / 50
  OCR 阈值 < 50             →         _SCANNED_PDF_AVG_CHARS = 20
  MAX_TEXT_LEN 400          →         800
  去重 (file_name,chunk_index)→       代码没做
  top_k 动态（简历3/学习5）  →         固定 3
```

## 核心概念

| 类型 | 例子 | 处理态度 |
| --- | --- | --- |
| 升级 | pypdfium2、text-embedding-v4、800 截断 | 照代码走 |
| 未实现 | knowledge_docs、去重、动态 top_k | 是改进项，可写建议 |
| 小瑕疵 | `_parse_docx` 的 `print(outline_lvl,'标题')` | 调试输出，不影响功能 |

## 流程与对比

**逐条校对（读代码对讲解）**

| 讲解说法 | 代码实际 | 影响 |
| --- | --- | --- |
| embedding v3 | `EMBEDDING_MODEL = "text-embedding-v4"` | 无影响，文档要写 v4 |
| PyPDF2 解析 | `pypdfium2` | 更好 |
| 有 knowledge_docs 状态表 | 没有 | 上传入库没有状态可查 |
| 13.2 说用 BackgroundTasks 异步 | 上传路由里同步调 `ingest_from_bytes` | 大文件卡接口 |
| 切块示例 1000/150 | 常量 500/50 | 对齐代码 |
| OCR 阈值 < 50 | 20 | 以代码为准 |
| 13.6 讲解写了去重代码 | retriever 没有去重 | 可能有重复来源 |
| MAX_TEXT_LEN 400 | 800 | 以代码为准 |
| top_k 按分类 3/5 | 固定传 3（`top_k=3`） | 可按 doc_category 调 |
| 讲解写了 13.7 用 sources | 代码有 | 一致 |

**改进优先级建议**
1. 上传入库异步化（或加 `knowledge_docs` 状态）——大文件体验；
2. 检索结果按 (file_name, chunk_index) 去重；
3. top_k 按 doc_category 动态；
4. 移除调试 print；加统一日志。

## 常见误区

- **只背讲解，不看代码**：面试官问「知识库文档状态表叫什么」你会答 knowledge_docs，但代码里没有。
- **把讲解的示例数字当常量**：1000/150 不是实际值。
- **把差异都当 bug**：很多是讲解旧版本或教学简化。

## 自测（带答案）

1. 代码里实际用的 embedding 模型是什么？
   答：`text-embedding-v4`（讲解写 v3）。
2. 哪张讲解承诺的表在代码里不存在？
   答：`knowledge_docs`。
3. 讲解说异步、代码是什么？
   答：上传路由里同步调用 `ingest_from_bytes`。
4. 列出两个「讲解写了、代码没做」的改进点。
   答：检索结果去重、top_k 按分类动态；还有 knowledge_docs 状态表、异步入库。

## 面试题

1. **讲解和代码不一致时以谁为准？**
   答：以实际代码为准，同时理解讲解为什么那么写（可能是设计稿或旧版本）；写笔记要标出差异。
2. **你读这个项目发现了哪些可改进点？**
   答：异步入库、状态表、检索去重、动态 top_k、清理调试 print、失败时清理孤儿向量、阈值可配置化。
3. **knowledge_docs 状态表有什么用？**
   答：记文档入库状态（file_id、status、chunk_count、error_msg），支持异步入库与失败重试。
