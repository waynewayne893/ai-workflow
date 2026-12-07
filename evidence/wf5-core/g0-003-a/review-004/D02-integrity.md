# D02 — 固定输入与完整性

| 固定对象 | 读回结果 |
| --- | --- |
| 正式 main | `ed637c00109c206803b13dba512c190bf22c820f` |
| FIX02 | `a51aa63165a86c26e1b4c079e9cc9647b130c199` |
| FIX03／FIX04 直接父提交 | `5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842` |
| REVIEW-003 | `6f96981429eccca6649f08ba0abd6b36a9530f78` |
| REVIEW-003 Tree | `9906b97b4cef31c0cc4861fae9b96a3993271b36` |
| FIX04 | `87b94eff015c24b626a8ef51102901607fc1d9a2` |
| FIX04 Tree | `6435c948ba0d40c9fe71ba23cc26cb3e9f6132a9` |
| 共享契约 Blob | `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` |

| SHA-256 对象 | 复算值 | 文件级核验 |
| --- | --- | --- |
| FIX04.patch | `da5900187186ea44c067bae64bc98499b509950124871ece91fa0d1e1662fe3e` | 与授权一致 |
| 原型清单 | `cb299ac9262cffba596f6062d245385ae9abb93f545f56b39659c694c1c78136` | 12/12 |
| 工程证据清单 | `6e53f20b7caf3a4bd4067868a6accbc745a4cdae5855e6d85e0a3cfb2d85306f` | 59/59 |
| 历史 AGY-001、AGY-002、REVIEW-003 | 各固定对象独立归档并核对原清单 | 26/26、45/45、49/49 |

将固定补丁应用于隔离归档的 FIX03 后，重建原型与固定 FIX04 原型逐字节相同。空的 [差异记录](patch-byte-diff.txt) 表示递归比较无差异。FIX04 的 [65 个变更文件](fix04-paths.txt) 限于原型和 FIX04 工程证据。原型变更为 README、清单、`mock.py`、`test_fix03.py` 及新增 `test_fix04.py`。`atomic_state.py`、`test_atomic_state.py`、`test_fix02.py`、`fix01/`、治理文档和历史审查证据均保持原字节。历史脚本校验见 [脚本哈希](historical-script-hashes.txt)。
