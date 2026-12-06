# WF5-BR-B2-001 GitHub 交付证据

原始隔离验证以候选补丁 SHA-256 `91a010beca98de658f431d04a45392862d3b354eccbc3b8bc0c18cb1d95fec0e` 标识，当时的 `candidate_commit_sha=null`。此目录保留原工程回执、DB-02 记录、原始补丁和合成测试日志。最终两轮为 `evidence/repro-1.tap` 和 `evidence/repro-2.tap`。初轮失败保存在 `evidence/initial.tap`，断言修正记录见 `evidence/fault-evidence.json`。三个实验接口及 M02/M03 交接在 [B2 源目录](../../../experiments/wf5-bridge-b2/)。

`ORIGINAL-PACKAGE-SHA256SUMS` 保留原包清单用于溯源。原包的 `source/` 映射到仓库的实验目录。原始 HAR-002 离线授权文件和 ZIP 保留在隔离交付包。由仓库根目录运行 `sha256sum -c evidence/wf5-bridge/b2-001/SHA256SUMS` 校验本次候选的源码和文本证据。

独立复核与验收为 pending。真实分布式原子性、真实 Runtime、停止能力、原生幂等和完整 TypeScript 静态检查仍未验证。
