"""自检 fastapi-backend 笔记：行数、红线词。"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "notes" / "fastapi-backend"
pat = re.compile(
    r"特训营|训练营|课程|第\s*\d+\s*周|第\s*\d+\s*讲|讲次|视频|讲义|课件|慕课网|huace|华测|harness-hermes|【Harness"
)

files = sorted(D.glob("*.md"))
print("files:", len(files))
total = 0
for f in files:
    text = f.read_text(encoding="utf-8")
    n = len(text.splitlines())
    total += n
    print(f"{f.name:24s} {n:4d} lines  {len(text):6d} chars")
print("total lines:", total)

bad = []
for f in files + [ROOT / "README.md"]:
    for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        if pat.search(line):
            bad.append((f.name, i, line[:100]))
print("redline hits:", len(bad))
for b in bad[:30]:
    print("  ", b)
