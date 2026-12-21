# 统一文件解析器：一套代码解析 PDF / Word / 图片

## 一句话说清

用**抽象基类定接口、字典映射做分发、单例懒加载重资源**，把"不同格式怎么提取文字"的差异藏在各自解析器里，对外只暴露一行 `parse_file(path)`。

## 要解决的问题

1. 简历是 PDF、会议纪要是 Word、合同是扫描图片——能不能一个入口处理？
2. 新增一种格式（比如 `.txt`）要改多少地方？
3. OCR 模型很重，怎么避免每次调用都重新加载？
4. 怎么让解析器可替换、可单独测试？

## 知识地图

- 场景：为什么需要统一解析器
- 项目结构：`core` 调度 + `parsers` 实现 + `__init__` 暴露接口
- 抽象基类 `BaseParser`：统一协议
- 调度器 `UnifiedParser`：策略模式 + 懒加载单例
- 三个解析器：PDF / DOCX / 图片
- 工程化思维：封装复杂性、暴露简单接口

## 场景

要整理一堆混合格式的文档时，调用方只想说"把这份文件的内容给我"，并不关心它是 PDF 还是图片。

```python
content = parse_file("我的简历.pdf")      # 自动识别类型
content = parse_file("合同扫描件.jpg")
content = parse_file("会议纪要.docx")
```

## 项目结构

```text
easy_parser/
├── main.py                 # 入口：遍历 assets/ 逐个解析，结果写到 outputs/
├── assets/                 # 放待解析的原文件
├── outputs/                # 解析结果（<文件名>_result.txt）
└── src/
    ├── __init__.py         # 对外暴露 parse_file
    ├── core.py             # UnifiedParser：按后缀分发
    └── parsers/
        ├── __init__.py
        ├── base.py         # BaseParser 抽象基类
        ├── pdf_parser.py   # PyMuPDF
        ├── docx_parser.py  # python-docx
        └── image_parser.py # PaddleOCR
```

- **模块化**：每个文件职责单一
- **统一接口**：`from src import parse_file`
- **核心分离**：`core` 只做调度，`parsers` 做具体逻辑
- **易扩展**：新增格式只需加文件并注册

## 抽象基类：统一协议

```python
from abc import ABC, abstractmethod
from pathlib import Path

class BaseParser(ABC):
    @abstractmethod
    def parse(self, file_path: Path) -> str:
        """解析给定文件并返回提取出的文本。"""
```

- 所有具体解析器都继承 `BaseParser`，必须实现 `parse()`
- 入参是 `Path`，返回 `str`——接口统一，解析器可互相替换
- 做单元测试时可以注入假实现

## 调度器 core.py

`UnifiedParser` 初始化时做两件事：**建解析器实例**、**建后缀映射**。

```python
class UnifiedParser:
    def __init__(self):
        self.pdf_parser = PdfParser()
        self.docx_parser = DocxParser()
        self.image_parser = ImageParser()      # 模型只加载一次

        self._parser_map = {
            ".pdf": self.pdf_parser,
            ".docx": self.docx_parser,
            ".jpg": self.image_parser,
            ".jpeg": self.image_parser,
            ".png": self.image_parser,
            ".bmp": self.image_parser,
        }

    def parse(self, file_path_str) -> str:
        file_path = Path(file_path_str).resolve()
        if not file_path.exists():
            return f"Error: File not found: {file_path}"
        suffix = file_path.suffix.lower()
        parser = self._parser_map.get(suffix)
        if parser:
            return parser.parse(file_path)
        return f"Error: Unsupported file format: {suffix}"

_parser_instance = UnifiedParser()

def parse_file(file_path):
    return _parser_instance.parse(file_path)
```

- **策略模式**：用字典映射代替一长串 `if/elif`
- **单例**：模块级 `_parser_instance`，OCR 模型只初始化一次
- **统一入口**：`parse_file` 把细节全包起来
- 文件不存在、格式不支持时返回可读的错误字符串，而不是直接崩

## 三种解析器

| 解析器 | 依赖 | 做法 |
| --- | --- | --- |
| `PdfParser` | PyMuPDF (`fitz`) | 逐页 `page.get_text()`，按页码拼接 |
| `DocxParser` | python-docx | 段落 + 表格遍历，表格按 `\|` 拼接 |
| `ImageParser` | PaddleOCR | 初始化 OCR 引擎，`ocr(str(path))` 取识别文本 |

```python
import fitz

with fitz.open(file_path) as doc:
    parts = [f"--- Page {i + 1} ---\n{page.get_text()}" for i, page in enumerate(doc)]
return "\n".join(parts)
```

```python
import docx

doc = docx.Document(str(file_path))
content = [p.text for p in doc.paragraphs if p.text.strip()]
for table in doc.tables:
    for row in table.rows:
        cells = [c.text.strip() for c in row.cells if c.text.strip()]
        if cells:
            content.append(" | ".join(cells))
return "\n".join(content)
```

OCR 的输出结构在不同版本里有多种形态（`[box, (text, score)]` 列表、PaddleX 的 `rec_texts` 字典），所以 `ImageParser` 里做了分支兼容。

## main.py 的入口逻辑

- 用 `Path(__file__).resolve().parent` 定位项目根，不管从哪个目录运行都能找到 `src`
- 自动创建 `outputs/`，扫描 `assets/` 里的文件
- 用完整文件名做输出名，避免同名不同后缀互相覆盖
- 每个文件计时，并打印前 500 字符预览

## 工程化思维

- **封装复杂性**：格式差异和处理细节都留在解析器内部
- **暴露简洁接口**：用户一行 `parse_file` 就够
- **三种模式协同**：策略模式（格式映射）+ 单例（OCR 懒加载）+ 抽象基类（统一协议）
- **健壮性**：异常处理、类型提示、日志、文件不存在与未知格式的兜底

## 常见误区

- 用 `if/elif` 判断后缀而不是映射，新增格式要改核心代码。
- 每次调用都 `Instantiate` OCR 引擎，慢到不可用。
- 不统一接口，每个解析器函数名/参数都不同，没法替换。
- 解析失败就抛异常，让上游不知道文件到底哪一步出的问题。

## 小结

这个项目真正的价值不是"能解析三种格式"，而是演示了**怎么用最小代码搭一个可扩展的解析层**。后面要加 `.txt`、`.md`，就是写一个 `TxtParser` 继承 `BaseParser` 再注册一行映射。

## 自测（带答案）

1. **UnifiedParser 用后缀字典映射做了什么？**
   用策略模式按文件后缀找到对应解析器，避免一长串 if/elif。
2. **为什么把 `UnifiedParser` 做成单例？**
   OCR 模型初始化很慢，单例保证只加载一次。
3. **BaseParser 为什么用抽象基类？**
   统一协议，强制所有解析器实现 `parse()` 方法，使解析器可互换。
4. **新增一种 `.txt` 格式需要改什么？**
   写一个 `TxtParser(BaseParser)` 实现 `parse`，在 `_parser_map` 中注册 `.txt`。

## 面试题

1. **这个解析器如何体现开闭原则？**
   新增格式只需新增解析器类并注册映射，不需要改核心解析逻辑。
2. **单例模式有什么风险？**
   全局状态难以测试、并发环境下需要保证初始化线程安全，且依赖全局实例会降低可替换性。
