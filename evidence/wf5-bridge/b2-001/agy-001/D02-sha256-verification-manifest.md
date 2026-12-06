# D02 — 46 项完整哈希验证与 Git 对象核验清单

## 1. Git 固定提交与范围核验
- Candidate Commit: `c5ba2401d38fa6d07d80ed595b6de22bb701c595` (匹配固定输入: `True`)
- Parent Commit: `ed637c00109c206803b13dba512c190bf22c820f` (父提交数: `1`, 匹配固定输入: `True`)
- Git Tree: `67cc77dfcbf71e00869f9cffcf7265c7973e643c` (匹配固定输入: `True`)
- 相对 Parent 变更文件总数: `47` (新增 `A`: `47`, 其他变更: `0`)
- 目录分布: `experiments/wf5-bridge-b2/` `20` 个文件，`evidence/wf5-bridge/b2-001/` `27` 个文件，允许范围外文件: `0`
- 正式/受保护文档变更检查 (`README.md`, `AGENTS.md`, `HANDOFF.md`, `docs/v5`): 均无变更 (`True`)

## 2. `SHA256SUMS` 46 项逐文件核验
- 执行命令: `sha256sum -c evidence/wf5-bridge/b2-001/SHA256SUMS` -> 退出码 `0` (46/46 OK)
- 第 47 个新增文件（自校验清单本身）: `evidence/wf5-bridge/b2-001/SHA256SUMS` (`sha256=2b5fb5dfef929ee355f5aa09cab7a4c4f079fbb6cb1d0c4676519461fe373f53`, `5313` bytes)

| # | 文件路径 | 字节数 | 预期 SHA-256 | 实算 SHA-256 | 结果 |
| --- | --- | ---: | --- | --- | --- |
| 1 | `experiments/wf5-bridge-b2/HANDOFF-M02-M03.md` | 3302 | `593b5b173be5c3e8ed14336ba076466a29afd5c807fbdff5be9bc2174008bbf6` | `593b5b173be5c3e8ed14336ba076466a29afd5c807fbdff5be9bc2174008bbf6` | **OK** |
| 2 | `experiments/wf5-bridge-b2/README.md` | 3237 | `403cca78905b7a062501f02714aa1a13b6cd79f47d8ea621b24fb0239ac7dec9` | `403cca78905b7a062501f02714aa1a13b6cd79f47d8ea621b24fb0239ac7dec9` | **OK** |
| 3 | `experiments/wf5-bridge-b2/TRACEABILITY.md` | 2926 | `2b5edef67bf75bf48b4969ad6b1761b700ec8c6de466a00449445ae0e26c700d` | `2b5edef67bf75bf48b4969ad6b1761b700ec8c6de466a00449445ae0e26c700d` | **OK** |
| 4 | `experiments/wf5-bridge-b2/interfaces/example-fixture.json` | 623 | `af354edbc0d710ab8728030ab3ca29c1d12933de95042a247f2f0fcd0e7b6af5` | `af354edbc0d710ab8728030ab3ca29c1d12933de95042a247f2f0fcd0e7b6af5` | **OK** |
| 5 | `experiments/wf5-bridge-b2/interfaces/native-adapter-fixture.schema.json` | 2922 | `75de9aeb589fb6cac73b961095aca046c276c4fdd6c2637a8fa84cb406fc4b81` | `75de9aeb589fb6cac73b961095aca046c276c4fdd6c2637a8fa84cb406fc4b81` | **OK** |
| 6 | `experiments/wf5-bridge-b2/interfaces/native-capability-descriptor.schema.json` | 4137 | `2cdd393fd2f6295709345c2855872c4b0bac12142fb69698b91b68a01951cc25` | `2cdd393fd2f6295709345c2855872c4b0bac12142fb69698b91b68a01951cc25` | **OK** |
| 7 | `experiments/wf5-bridge-b2/interfaces/native-event-envelope.schema.json` | 3984 | `dfef9b2bce02a0a0da455926ded124023f661013a78e62b460d4cc4ce21ccf0d` | `dfef9b2bce02a0a0da455926ded124023f661013a78e62b460d4cc4ce21ccf0d` | **OK** |
| 8 | `experiments/wf5-bridge-b2/package.json` | 33 | `a90fc33418afa2b9cbf4768524b021135b965ecdf993457505bfae3ac44a8428` | `a90fc33418afa2b9cbf4768524b021135b965ecdf993457505bfae3ac44a8428` | **OK** |
| 9 | `experiments/wf5-bridge-b2/src/bridge.ts` | 18035 | `b3af349af00d08c043e2db5d4480c7ff5abec4eff9df1f5eb8d3f9e4c79641b6` | `b3af349af00d08c043e2db5d4480c7ff5abec4eff9df1f5eb8d3f9e4c79641b6` | **OK** |
| 10 | `experiments/wf5-bridge-b2/src/capabilities.ts` | 4725 | `69cc361a0141394c01b9d9c0d42855c572044345874d67fe91dd65684e16f772` | `69cc361a0141394c01b9d9c0d42855c572044345874d67fe91dd65684e16f772` | **OK** |
| 11 | `experiments/wf5-bridge-b2/src/checkpoint.ts` | 1994 | `a1777b4c8702daf8e5ab86259593df49a2ed553664bc8983eac61ccfbfe7e760` | `a1777b4c8702daf8e5ab86259593df49a2ed553664bc8983eac61ccfbfe7e760` | **OK** |
| 12 | `experiments/wf5-bridge-b2/src/core.ts` | 4721 | `cced08c8ac6be46b67f669830704fa5a651753fc22d2ac9af713e0c7e59fa854` | `cced08c8ac6be46b67f669830704fa5a651753fc22d2ac9af713e0c7e59fa854` | **OK** |
| 13 | `experiments/wf5-bridge-b2/src/events.ts` | 1366 | `a8c4c0287cb66f3b636b8388a2016ca4dd654e76e249ee3441d11d85bf2f664e` | `a8c4c0287cb66f3b636b8388a2016ca4dd654e76e249ee3441d11d85bf2f664e` | **OK** |
| 14 | `experiments/wf5-bridge-b2/src/model.ts` | 5354 | `ebc5cf7580181a92fe326ff94fc272395eea8105c730a938cac806d92b2b3815` | `ebc5cf7580181a92fe326ff94fc272395eea8105c730a938cac806d92b2b3815` | **OK** |
| 15 | `experiments/wf5-bridge-b2/src/receipt.ts` | 414 | `4f6b569ff1bb33e68189371edf9a4f81df105c2e54601475c5ca3acb910a93a0` | `4f6b569ff1bb33e68189371edf9a4f81df105c2e54601475c5ca3acb910a93a0` | **OK** |
| 16 | `experiments/wf5-bridge-b2/src/runtime.ts` | 7848 | `e970149624953a728074dc1ccfe4531df3b1fa34bf6e20c85a7fee733bbace87` | `e970149624953a728074dc1ccfe4531df3b1fa34bf6e20c85a7fee733bbace87` | **OK** |
| 17 | `experiments/wf5-bridge-b2/src/store.ts` | 1401 | `9168937a4686f7a2a3e63b431308e9ff12a8b834399d25ddc17a601d0760e692` | `9168937a4686f7a2a3e63b431308e9ff12a8b834399d25ddc17a601d0760e692` | **OK** |
| 18 | `experiments/wf5-bridge-b2/test/b2.test.ts` | 25586 | `f48f511f7691d21bf1a6e2b80cdced9edf3ca1a68fab6b9da1b17826c0659828` | `f48f511f7691d21bf1a6e2b80cdced9edf3ca1a68fab6b9da1b17826c0659828` | **OK** |
| 19 | `experiments/wf5-bridge-b2/test/fixtures.ts` | 5859 | `b2fe9ceadafed1d24ba0ed0343bfafc9f4a0eef9ed19395304d5a35b87b35e6d` | `b2fe9ceadafed1d24ba0ed0343bfafc9f4a0eef9ed19395304d5a35b87b35e6d` | **OK** |
| 20 | `experiments/wf5-bridge-b2/test/restart-child.ts` | 414 | `5c659923f67259c31a7a293cdfd995c623442e40c8740e4d290c2ff975f89c86` | `5c659923f67259c31a7a293cdfd995c623442e40c8740e4d290c2ff975f89c86` | **OK** |
| 21 | `evidence/wf5-bridge/b2-001/DB-02-P1-attempt-1.json` | 1315 | `e92f3fc4a675b2c0c1d03d04a6f96fa868018e68703992f4c82afd6c30176460` | `e92f3fc4a675b2c0c1d03d04a6f96fa868018e68703992f4c82afd6c30176460` | **OK** |
| 22 | `evidence/wf5-bridge/b2-001/DB-02-P2-attempt-1.json` | 1940 | `b6a7d525ee956c2db6add15968ab907c6d518ebd6ad04001645430d582116e61` | `b6a7d525ee956c2db6add15968ab907c6d518ebd6ad04001645430d582116e61` | **OK** |
| 23 | `evidence/wf5-bridge/b2-001/DB-02-preflight-attempt-2.json` | 1606 | `21cba6f0428bb660643084450236d3ea78ee8c855dcc92287e0cab22a6c1f90c` | `21cba6f0428bb660643084450236d3ea78ee8c855dcc92287e0cab22a6c1f90c` | **OK** |
| 24 | `evidence/wf5-bridge/b2-001/ORIGINAL-PACKAGE-SHA256SUMS` | 4772 | `c6f3747f6b141733974ddeb713b112f57ba0a9116e3385ab3f14ee1778b5b02a` | `c6f3747f6b141733974ddeb713b112f57ba0a9116e3385ab3f14ee1778b5b02a` | **OK** |
| 25 | `evidence/wf5-bridge/b2-001/README.md` | 1009 | `99d44a7474a8302ccd576d7aece22cb5557cd96117ad4f31378942e98eb366cd` | `99d44a7474a8302ccd576d7aece22cb5557cd96117ad4f31378942e98eb366cd` | **OK** |
| 26 | `evidence/wf5-bridge/b2-001/WF5-BR-B2-001-RECEIPT.md` | 3408 | `166aa51105d3090fbec692e17ea3c25e13bd87c750df8e5225c666943592fec2` | `166aa51105d3090fbec692e17ea3c25e13bd87c750df8e5225c666943592fec2` | **OK** |
| 27 | `evidence/wf5-bridge/b2-001/WF5-BR-B2-001.patch` | 105683 | `91a010beca98de658f431d04a45392862d3b354eccbc3b8bc0c18cb1d95fec0e` | `91a010beca98de658f431d04a45392862d3b354eccbc3b8bc0c18cb1d95fec0e` | **OK** |
| 28 | `evidence/wf5-bridge/b2-001/evidence/collect-results.py` | 2673 | `29261daa35e98edff4330a79ce15549e2672edd8b2456e98009df6cdc245df28` | `29261daa35e98edff4330a79ce15549e2672edd8b2456e98009df6cdc245df28` | **OK** |
| 29 | `evidence/wf5-bridge/b2-001/evidence/debug2.stderr` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | **OK** |
| 30 | `evidence/wf5-bridge/b2-001/evidence/debug2.tap` | 50443 | `4c0d76fe6060dee0a4db0f0aa8ae2a12987a14a5d2da8923d4438d19876b4c34` | `4c0d76fe6060dee0a4db0f0aa8ae2a12987a14a5d2da8923d4438d19876b4c34` | **OK** |
| 31 | `evidence/wf5-bridge/b2-001/evidence/fault-evidence.json` | 41050 | `91eaf488637a07db617c6a04f47137fa3934b85b3cd6d45c7028e1445f4d3ba2` | `91eaf488637a07db617c6a04f47137fa3934b85b3cd6d45c7028e1445f4d3ba2` | **OK** |
| 32 | `evidence/wf5-bridge/b2-001/evidence/final-worktree.txt` | 1002 | `34669c832c23aadcac5312153240eef6280dfcaa4643ff29998fa5d91cbca6fa` | `34669c832c23aadcac5312153240eef6280dfcaa4643ff29998fa5d91cbca6fa` | **OK** |
| 33 | `evidence/wf5-bridge/b2-001/evidence/initial.stderr` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | **OK** |
| 34 | `evidence/wf5-bridge/b2-001/evidence/initial.tap` | 45942 | `baf700d70d0301d8f1b6b3479c942f8052874cde55a451de4c822b29bb344883` | `baf700d70d0301d8f1b6b3479c942f8052874cde55a451de4c822b29bb344883` | **OK** |
| 35 | `evidence/wf5-bridge/b2-001/evidence/interim-1.stderr` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | **OK** |
| 36 | `evidence/wf5-bridge/b2-001/evidence/interim-1.tap` | 50574 | `22c4ad3344ca964cd74f4267e39a6f8d5ce30f00a6063b8e6cfec7330ff6113e` | `22c4ad3344ca964cd74f4267e39a6f8d5ce30f00a6063b8e6cfec7330ff6113e` | **OK** |
| 37 | `evidence/wf5-bridge/b2-001/evidence/interim-2.stderr` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | **OK** |
| 38 | `evidence/wf5-bridge/b2-001/evidence/interim-2.tap` | 50576 | `4c16faee2de5af03a847c61b25df0ced954209fa0d759b385fe813c163509943` | `4c16faee2de5af03a847c61b25df0ced954209fa0d759b385fe813c163509943` | **OK** |
| 39 | `evidence/wf5-bridge/b2-001/evidence/node-version.txt` | 9 | `4409d3bfa08b82f385bd424eeda65fc63b756129f0e89e82df77f1fecafccc14` | `4409d3bfa08b82f385bd424eeda65fc63b756129f0e89e82df77f1fecafccc14` | **OK** |
| 40 | `evidence/wf5-bridge/b2-001/evidence/repro-1.stderr` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | **OK** |
| 41 | `evidence/wf5-bridge/b2-001/evidence/repro-1.tap` | 51707 | `e64b011e77985344f33712a999aad471f97aeed86cb24d9ac2675bdcc23e4d7b` | `e64b011e77985344f33712a999aad471f97aeed86cb24d9ac2675bdcc23e4d7b` | **OK** |
| 42 | `evidence/wf5-bridge/b2-001/evidence/repro-2.stderr` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | **OK** |
| 43 | `evidence/wf5-bridge/b2-001/evidence/repro-2.tap` | 51703 | `d274b88acdb6299198237c7dc18ad78c0a79012ecf5c1c51c42dbbd17aea7e0c` | `d274b88acdb6299198237c7dc18ad78c0a79012ecf5c1c51c42dbbd17aea7e0c` | **OK** |
| 44 | `evidence/wf5-bridge/b2-001/evidence/restart-evidence.json` | 12132 | `acf794a4763743f531a91fd5b2167be373e3aece3a73bfd5809dcb4f4013fa2c` | `acf794a4763743f531a91fd5b2167be373e3aece3a73bfd5809dcb4f4013fa2c` | **OK** |
| 45 | `evidence/wf5-bridge/b2-001/evidence/test-results.json` | 164980 | `6862f2cba4e9646469585949a46e55c16d547f4fce2bd85519307ee23f1f23d8` | `6862f2cba4e9646469585949a46e55c16d547f4fce2bd85519307ee23f1f23d8` | **OK** |
| 46 | `evidence/wf5-bridge/b2-001/evidence/tracked-diff.txt` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | **OK** |

## 3. 与 `ORIGINAL-PACKAGE-SHA256SUMS` (45 项) 及 DB-02 引用的交叉核对与异常记录
- 原交付包共 `45` 项；其中在 GitHub 候选与原包共有的 `44` 个文件中，SHA-256 差异数 = `0`。
- **异常/缺失项（归入 BR-REV-F04）**:
  - 原包中 `./evidence/HAR-002-offline-input.txt` (`sha256=3b9940880a728886d119ea88654a0a66e48719f2936a6f9ed3a2e720c61d2d01`) **未包含**在 GitHub 候选 `c5ba2401d38fa6d07d80ed595b6de22bb701c595` 中。
- **GitHub 交付新增文件（原包无）**:
  - `evidence/wf5-bridge/b2-001/ORIGINAL-PACKAGE-SHA256SUMS` (`c6f3747f6b141733974ddeb713b112f57ba0a9116e3385ab3f14ee1778b5b02a`)
  - `evidence/wf5-bridge/b2-001/README.md` (`99d44a7474a8302ccd576d7aece22cb5557cd96117ad4f31378942e98eb366cd`)
  - 以及 `evidence/wf5-bridge/b2-001/SHA256SUMS` 本身。
- **DB-02 引用路径偏移（静态记录）**:
  - `DB-02-P1-attempt-1.json` 的 `artifacts[1].url` 记录为 `source/experiments/wf5-bridge-b2/HANDOFF-M02-M03.md`（原离线包相对路径），实际仓库路径为 `experiments/wf5-bridge-b2/HANDOFF-M02-M03.md`（哈希一致：`593b5b173be5c3e8ed14336ba076466a29afd5c807fbdff5be9bc2174008bbf6`）。
  - `DB-02-preflight-attempt-2.json` 的 `criteria_ref` 与 `artifacts[0].url` 均指向 `evidence/HAR-002-offline-input.txt`，该文件在 GitHub 候选中缺失。
