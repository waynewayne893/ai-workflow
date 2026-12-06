# REVIEW-003 复现

固定候选为 `5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842`。将该版本原型归档至独立目录，在其根目录使用 Python 3.12 和内置 SQLite：

```sh
TMPDIR=EMPTY_TEMP timeout 50s python3 -B -m unittest discover -v
PYTHONPATH=ABSOLUTE_PROTOTYPE_DIR TMPDIR=NEW_TEMP timeout 30s python3 -B ABSOLUTE_REVIEW_DIR/verify_same_core.py
PYTHONPATH=ABSOLUTE_PROTOTYPE_DIR TMPDIR=NEW_TEMP timeout 35s python3 -B ABSOLUTE_REVIEW_DIR/count-instances.py NEW_JSON_PATH
```

AGY 复跑命令：

```sh
TMPDIR=NEW_TEMP timeout 40s python3 -B replay-agy.py ORIGINAL_AGY_SCRIPT ABSOLUTE_PROTOTYPE_DIR EMPTY_OUTPUT_DIR
```

原 AGY 脚本来自 `04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a:evidence/wf5-core/g0-003-a/agy-001/D04-D07-counterexamples/independent_counterexamples.py`。保留原字节，运行包装器只重定位源目录和输出目录。

Mutation 在另一份隔离原型源码归档上，用 FIX02 的 `mock.py` 替换 FIX03 的 `mock.py`，或只将 `Core.release` 内调用 `self.state._release(...)` 的那行减少缩进一级。用独立 TMPDIR 运行 `timeout 50s python3 -B -m unittest -v test_fix03`。两个副本均不属于审查候选。

运行 `python3 -B analyze-results.py ABSOLUTE_FIX02_EVIDENCE_DIR` 比较已发布 FIX02 逐案计数及 AGY 语义摘要。复核目录内可用 `sha256sum -c SHA256SUMS` 校验。
