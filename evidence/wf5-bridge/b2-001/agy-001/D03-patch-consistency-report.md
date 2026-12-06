# D03 — 原始补丁与固定候选源码一致性报告

## 1. 补丁哈希与隔离应用结果
- 原始补丁: `evidence/wf5-bridge/b2-001/WF5-BR-B2-001.patch` (`105683` bytes)
- 预期 SHA-256: `91a010beca98de658f431d04a45392862d3b354eccbc3b8bc0c18cb1d95fec0e`
- 实算 SHA-256: `91a010beca98de658f431d04a45392862d3b354eccbc3b8bc0c18cb1d95fec0e` (匹配: **True**)
- 基线 Parent: `ed637c00109c206803b13dba512c190bf22c820f`
- `git apply --check`: 退出码 `0`
- `git apply`: 退出码 `0`
- `experiments/wf5-bridge-b2/` 外受影响文件数: `15`
- `diff -ruN` (应用后源码 vs GitHub 固定候选 `c5ba2401d38fa6d07d80ed595b6de22bb701c595`): 退出码 `0` (0 表示完全一致)
- 全部 `20` 个实验源码文件逐字节一致: **True**；文件模式一致: **True**

## 2. 逐文件对比表 (`experiments/wf5-bridge-b2/`)

| # | 文件路径 | 字节数 | 权限模式 | 补丁应用后 SHA-256 | 固定候选 SHA-256 | 一致性 |
| --- | --- | ---: | --- | --- | --- | --- |
| 1 | `experiments/wf5-bridge-b2/HANDOFF-M02-M03.md` | 3302 | `0o644` | `593b5b173be5c3e8ed14336ba076466a29afd5c807fbdff5be9bc2174008bbf6` | `593b5b173be5c3e8ed14336ba076466a29afd5c807fbdff5be9bc2174008bbf6` | **IDENTICAL** |
| 2 | `experiments/wf5-bridge-b2/README.md` | 3237 | `0o644` | `403cca78905b7a062501f02714aa1a13b6cd79f47d8ea621b24fb0239ac7dec9` | `403cca78905b7a062501f02714aa1a13b6cd79f47d8ea621b24fb0239ac7dec9` | **IDENTICAL** |
| 3 | `experiments/wf5-bridge-b2/TRACEABILITY.md` | 2926 | `0o644` | `2b5edef67bf75bf48b4969ad6b1761b700ec8c6de466a00449445ae0e26c700d` | `2b5edef67bf75bf48b4969ad6b1761b700ec8c6de466a00449445ae0e26c700d` | **IDENTICAL** |
| 4 | `experiments/wf5-bridge-b2/interfaces/example-fixture.json` | 623 | `0o644` | `af354edbc0d710ab8728030ab3ca29c1d12933de95042a247f2f0fcd0e7b6af5` | `af354edbc0d710ab8728030ab3ca29c1d12933de95042a247f2f0fcd0e7b6af5` | **IDENTICAL** |
| 5 | `experiments/wf5-bridge-b2/interfaces/native-adapter-fixture.schema.json` | 2922 | `0o644` | `75de9aeb589fb6cac73b961095aca046c276c4fdd6c2637a8fa84cb406fc4b81` | `75de9aeb589fb6cac73b961095aca046c276c4fdd6c2637a8fa84cb406fc4b81` | **IDENTICAL** |
| 6 | `experiments/wf5-bridge-b2/interfaces/native-capability-descriptor.schema.json` | 4137 | `0o644` | `2cdd393fd2f6295709345c2855872c4b0bac12142fb69698b91b68a01951cc25` | `2cdd393fd2f6295709345c2855872c4b0bac12142fb69698b91b68a01951cc25` | **IDENTICAL** |
| 7 | `experiments/wf5-bridge-b2/interfaces/native-event-envelope.schema.json` | 3984 | `0o644` | `dfef9b2bce02a0a0da455926ded124023f661013a78e62b460d4cc4ce21ccf0d` | `dfef9b2bce02a0a0da455926ded124023f661013a78e62b460d4cc4ce21ccf0d` | **IDENTICAL** |
| 8 | `experiments/wf5-bridge-b2/package.json` | 33 | `0o644` | `a90fc33418afa2b9cbf4768524b021135b965ecdf993457505bfae3ac44a8428` | `a90fc33418afa2b9cbf4768524b021135b965ecdf993457505bfae3ac44a8428` | **IDENTICAL** |
| 9 | `experiments/wf5-bridge-b2/src/bridge.ts` | 18035 | `0o644` | `b3af349af00d08c043e2db5d4480c7ff5abec4eff9df1f5eb8d3f9e4c79641b6` | `b3af349af00d08c043e2db5d4480c7ff5abec4eff9df1f5eb8d3f9e4c79641b6` | **IDENTICAL** |
| 10 | `experiments/wf5-bridge-b2/src/capabilities.ts` | 4725 | `0o644` | `69cc361a0141394c01b9d9c0d42855c572044345874d67fe91dd65684e16f772` | `69cc361a0141394c01b9d9c0d42855c572044345874d67fe91dd65684e16f772` | **IDENTICAL** |
| 11 | `experiments/wf5-bridge-b2/src/checkpoint.ts` | 1994 | `0o644` | `a1777b4c8702daf8e5ab86259593df49a2ed553664bc8983eac61ccfbfe7e760` | `a1777b4c8702daf8e5ab86259593df49a2ed553664bc8983eac61ccfbfe7e760` | **IDENTICAL** |
| 12 | `experiments/wf5-bridge-b2/src/core.ts` | 4721 | `0o644` | `cced08c8ac6be46b67f669830704fa5a651753fc22d2ac9af713e0c7e59fa854` | `cced08c8ac6be46b67f669830704fa5a651753fc22d2ac9af713e0c7e59fa854` | **IDENTICAL** |
| 13 | `experiments/wf5-bridge-b2/src/events.ts` | 1366 | `0o644` | `a8c4c0287cb66f3b636b8388a2016ca4dd654e76e249ee3441d11d85bf2f664e` | `a8c4c0287cb66f3b636b8388a2016ca4dd654e76e249ee3441d11d85bf2f664e` | **IDENTICAL** |
| 14 | `experiments/wf5-bridge-b2/src/model.ts` | 5354 | `0o644` | `ebc5cf7580181a92fe326ff94fc272395eea8105c730a938cac806d92b2b3815` | `ebc5cf7580181a92fe326ff94fc272395eea8105c730a938cac806d92b2b3815` | **IDENTICAL** |
| 15 | `experiments/wf5-bridge-b2/src/receipt.ts` | 414 | `0o644` | `4f6b569ff1bb33e68189371edf9a4f81df105c2e54601475c5ca3acb910a93a0` | `4f6b569ff1bb33e68189371edf9a4f81df105c2e54601475c5ca3acb910a93a0` | **IDENTICAL** |
| 16 | `experiments/wf5-bridge-b2/src/runtime.ts` | 7848 | `0o644` | `e970149624953a728074dc1ccfe4531df3b1fa34bf6e20c85a7fee733bbace87` | `e970149624953a728074dc1ccfe4531df3b1fa34bf6e20c85a7fee733bbace87` | **IDENTICAL** |
| 17 | `experiments/wf5-bridge-b2/src/store.ts` | 1401 | `0o644` | `9168937a4686f7a2a3e63b431308e9ff12a8b834399d25ddc17a601d0760e692` | `9168937a4686f7a2a3e63b431308e9ff12a8b834399d25ddc17a601d0760e692` | **IDENTICAL** |
| 18 | `experiments/wf5-bridge-b2/test/b2.test.ts` | 25586 | `0o644` | `f48f511f7691d21bf1a6e2b80cdced9edf3ca1a68fab6b9da1b17826c0659828` | `f48f511f7691d21bf1a6e2b80cdced9edf3ca1a68fab6b9da1b17826c0659828` | **IDENTICAL** |
| 19 | `experiments/wf5-bridge-b2/test/fixtures.ts` | 5859 | `0o644` | `b2fe9ceadafed1d24ba0ed0343bfafc9f4a0eef9ed19395304d5a35b87b35e6d` | `b2fe9ceadafed1d24ba0ed0343bfafc9f4a0eef9ed19395304d5a35b87b35e6d` | **IDENTICAL** |
| 20 | `experiments/wf5-bridge-b2/test/restart-child.ts` | 414 | `0o644` | `5c659923f67259c31a7a293cdfd995c623442e40c8740e4d290c2ff975f89c86` | `5c659923f67259c31a7a293cdfd995c623442e40c8740e4d290c2ff975f89c86` | **IDENTICAL** |
