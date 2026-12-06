# 复现命令及制品地图

在任意拥有固定 FIX01 Git 对象的仓库之外使用空目录：

```sh
git -C REPOSITORY rev-parse 523cd95a70ef00165f8b64bdb55cb17209cfdf95
bash reproduce.sh REPOSITORY FIX02.patch EMPTY_DIRECTORY
python3 collect-results.py
```

每轮从固定父提交归档应用补丁，在独立 TMPDIR 运行 unittest。最终脚本与日志在本目录。原始 AGY 脚本从固定审查提交提取，保存原哈希，按 `TMPDIR=EMPTY_TEMP python3 -B replay-agy.py ORIGINAL_AGY_SCRIPT PROTOTYPE_DIR OUT_DIR` 运行。脚本未改写，重放工具只覆盖 host path。

D01/D02 为固定输入与复现。D03 为 `FIX02.patch`。D04–D07 为发现矩阵、`test_fix02.py`、原始 stdout/stderr、逐案 JSON 与 AGY 28 组比较。D08/D09 为事务与协议边界。D10/D11 为资源、远端门禁和 DB-02。D12 为本页及 SHA256SUMS。应从候选仓库根运行 `sha256sum -c evidence/wf5-core/g0-003-a/fix02/SHA256SUMS`。
