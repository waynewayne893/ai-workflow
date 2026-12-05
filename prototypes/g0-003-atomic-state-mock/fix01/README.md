# G0-003-A FIX01 · 验收证据

本目录是隔离 FIX01 交付包的仓库摘录。固定输入为候选提交 `08b06e14ec479602802759de6d358e0125d01dc6`；实现与测试位于上一级原型目录。原始 REVIEW-001 ZIP 和完整 FIX01 ZIP 保留在隔离工作区，不提交到 GitHub。两者 SHA-256 分别为 `e29e635efa1da7be812a32b5570701942af3be9155803817a38eb37bb1b36d26` 和 `d314d5aea538a968e6b48de1888bf3ab054c5e4beef592286a7bdf6d142322e5`。本目录包含原始独立复核 ZIP 的文本摘录及合成测试输出。

从仓库根目录复现：

```sh
cd prototypes/g0-003-atomic-state-mock
sha256sum -c SHA256SUMS
cd fix01
sha256sum -c SHA256SUMS
cd ..
python3 -B -m unittest discover -v
```

`WF5-CORE-G0-003-A-FIX01-RECEIPT.md` 是远端交付前的本地执行回执；它的远端写入状态及早期远端读回均为历史快照。当前远端候选状态应以本次 Git 提交和独立读回为准。`FIX01.patch` 为针对固定候选的原始补丁。`evidence/suite-final.stdout.txt` 和 `.stderr.txt` 是最终一轮原始输出，重复验证见 `evidence/repeat-verification.txt`。F03/F04 的测试是行为刻画，正式协议结论仍待 G0-004。
