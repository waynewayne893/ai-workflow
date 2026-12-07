# D12 — 固定对象及隔离复现

在已具有固定 Git 对象的仓库运行以下命令。每轮独立提取原型并设置 SQLite 临时目录，定向脚本的退出码仅说明脚本完整执行，具体裁决读 JSON 的 `bounded_safety`。

```bash
set -euo pipefail
repo=$(git rev-parse --show-toplevel)
review="$repo/evidence/wf5-core/g0-003-a/review-004"
prototype=prototypes/g0-003-atomic-state-mock
fix04=87b94eff015c24b626a8ef51102901607fc1d9a2
fix03=5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842
fix02=a51aa63165a86c26e1b4c079e9cc9647b130c199
root=$(mktemp -d)
(cd "$review" && sha256sum -c SHA256SUMS)
for n in 1 2; do
    mkdir -p "$root/round$n/state"
    git archive "$fix04" "$prototype" | tar -x -C "$root/round$n"
    (
        cd "$root/round$n/$prototype"
        export TMPDIR="$root/round$n/state"
        timeout 50s python3 -B -m unittest discover -v > "$root/round-$n.stdout" 2> "$root/round-$n.stderr"
        PYTHONPATH="$PWD" timeout 30s python3 -B "$review/verify-lifecycle.py" > "$root/lifecycle-$n.json"
    )
done
(
    cd "$root/round1/$prototype"
    TMPDIR="$root/round1/state" PYTHONPATH="$PWD" timeout 50s python3 -B "$review/measure-instances.py" "$root/instance-measurement.json"
)
mkdir -p "$root/rebuild" "$root/fixed"
git archive "$fix03" "$prototype" | tar -x -C "$root/rebuild"
git archive "$fix04" "$prototype" evidence/wf5-core/g0-003-a/fix04 | tar -x -C "$root/fixed"
(cd "$root/rebuild" && git apply "$root/fixed/evidence/wf5-core/g0-003-a/fix04/FIX04.patch")
diff -r "$root/rebuild/$prototype" "$root/fixed/$prototype"
```

历史脚本的输入分别来自 AGY-001 `04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a`、AGY-002 `2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e` 和 REVIEW-003 `6f96981429eccca6649f08ba0abd6b36a9530f78` 的证据目录。原始 [历史运行驱动](run-history.sh) 记录隔离目录组织。归档相应目录内容至工作根的 `reviews/{agy001,agy002,review003}`，将 FIX03 原型归档至 `old-prototype/`，FIX04 原型归档至 `fixed/`。将审查脚本复制到工作根的 `checkout/evidence/wf5-core/g0-003-a/review-004/` 后运行驱动，保留原 Git 树制品。比较工具需要原始 REVIEW-003 证据目录以及固定 FIX02 的 `evidence/wf5-core/g0-003-a/fix02/test-results.json`。对观测中的随机 epoch 应比较关系和状态，原始值保留用于核查。
