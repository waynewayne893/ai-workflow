# FIX02 固定输入与本地启动核验

| 输入 | 独立读回 |
| --- | --- |
| 正式 main | `ed637c00109c206803b13dba512c190bf22c820f` |
| 原 G0-003-A | `08b06e14ec479602802759de6d358e0125d01dc6`，直接父提交为正式 main |
| FIX01 / FIX02 直接父提交 | `523cd95a70ef00165f8b64bdb55cb17209cfdf95` |
| FIX01 Tree | `c6141790197b2203027af29fa310832a2d0677a0` |
| AGY-001 | `04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a`，直接父提交为 FIX01，仅作审查输入 |
| AGY Tree | `8cf42cb2bd82e988feba424b3a5565ebddf8cbcb` |
| Shared Contract | `0.3.0-draft / NOT FROZEN`，blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` |

AGY 清单 26/26、FIX01 原型清单 9/9、FIX01 证据清单 32/32。参阅固定 [AGY-001](https://github.com/waynewayne893/ai-workflow/tree/04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a/evidence/wf5-core/g0-003-a/agy-001)。原 FIX01 离线 ZIP 与历史快照的独立核验边界保持原样。

Codex Cloud 现有隔离实例，Python 3.12.14、SQLite 3.53.1、Git 2.56.1。复用 FIX01 已核验实例，另建工程 checkout 与各轮独立 SQLite 临时目录。工程 checkout 无默认远端。原工作区及历史文件均未编辑。
