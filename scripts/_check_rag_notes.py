# -*- coding: utf-8 -*-
"""自检 rag-knowledge-base / rag-retrieval 笔记：行数、红线词、必备小节、README 覆盖。"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOPICS = ["rag-knowledge-base", "rag-retrieval"]

pat = re.compile(
    r"特训营|训练营|课程|第\s*\d+\s*周|第\s*\d+\s*讲|讲次|视频|讲义|课件|慕课网|huace|华测|harness-hermes|【Harness"
)
SECTIONS = ["一句话说清", "要解决的问题", "知识地图", "核心概念", "流程与对比", "常见误区", "自测（带答案）", "面试题"]

problems = []
for topic in TOPICS:
    D = ROOT / "notes" / topic
    files = sorted(D.glob("*.md"))
    print("==", topic, "files:", len(files))
    total = 0
    for f in files:
        text = f.read_text(encoding="utf-8")
        n = len(text.splitlines())
        total += n
        missing = [s for s in SECTIONS if s not in text]
        print(f"{f.name:36s} {n:4d} lines  {len(text):6d} chars", ("MISSING: " + ",".join(missing)) if missing else "")
        if missing and f.name != "README.md":
            problems.append((topic, f.name, missing))
    print("total lines:", total)

    # README links exist
    readme = (D / "README.md").read_text(encoding="utf-8")
    for m in re.findall(r"\]\(([^)]+\.md)\)", readme):
        if not (D / m).exists():
            problems.append((topic, "README link missing", m))

    bad = []
    for f in files + [ROOT / "README.md"]:
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if pat.search(line):
                bad.append((topic, f.name, i, line[:120]))
    print("redline hits:", len(bad))
    for b in bad[:30]:
        print("  ", b)
    if bad:
        problems.extend(bad)

print("problems:", len(problems))
for p in problems:
    print("  ", p)
