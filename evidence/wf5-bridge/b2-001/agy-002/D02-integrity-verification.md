# D02 — FIX01 文件完整性与补丁一致性校验清单

## 1. Git 对象与 44 文件变更范围核验
- FIX01 Candidate Commit: `06eb9ce04e0aac9499aee8243e4235a40f9ec87d` (匹配: **True**)
- Parent Commit (Original Candidate): `c5ba2401d38fa6d07d80ed595b6de22bb701c595` (父提交数: `1`, 匹配: **True**)
- FIX01 Tree SHA: `c8fcb5d06f4794f607abce871e9cafb1781560a1` (匹配: **True**)
- AGY-001 Review Commit: `58623dc4ccd4a0b650d24a71e22307e229d9aafe` (匹配: **True**, `D11-SHA256SUMS`=`18f9ce338674d46a8e3601a9c8b16b3b731795e0cb4ee17fe5b7cef4a6518794`)
- 相对 `c5ba2401` 变更文件数: **`44`** (`experiments/wf5-bridge-b2/` `17` 项 [3 新增 / 14 修改]；`evidence/wf5-bridge/b2-001/fix01/` `27` 项 [全部新增 `A`])
- 允许范围外文件数: `0`；正式文档及历史 `b2-001` 证据未改: **True**

## 2. 补丁哈希与隔离应用一致性
- 补丁路径: `evidence/wf5-bridge/b2-001/fix01/WF5-BR-B2-001-FIX01.patch` (`92129` bytes)
- 预期 SHA-256: `0d28a85bcfc417a1598ed8fbdd5a2626dfe2eff895b06e24494fbee15d11fb3a`
- 实算 SHA-256: `0d28a85bcfc417a1598ed8fbdd5a2626dfe2eff895b06e24494fbee15d11fb3a` (匹配: **True**)
- 基于 `c5ba2401` 隔离 `git apply --check` (rc=`0`) & `git apply` (rc=`0`), 范围外文件 `41`
- `diff -ruN` vs `06eb9ce0` 源码目录: rc=`0`；全部 `23` 个实验目录文件逐字节一致: **True**、模式一致: **True**

## 3. FIX01 `SHA256SUMS` 49 项逐文件复算
- `sha256sum -c evidence/wf5-bridge/b2-001/fix01/SHA256SUMS` 退出码 `0` (**49/49 OK**)
- 清单自身 SHA-256: `a09119c4a7bfdb25085bfe30d83e1177082aacca81972ec7078baf8cd7e1eaca` (`5686` bytes)
- 基准核验：`baseline-hashes.txt` 含 46 项 OK；`agy-hashes.txt` 含 30 项 OK；独立复核 `AGY-001 D11-SHA256SUMS` rc=`0`；`agy-baseline-observations.json` 与 AGY-001 原产物逐字节一致: **True**

| # | 文件路径 | 字节数 | 预期 SHA-256 | 实算 SHA-256 | 结果 |
| --- | --- | ---: | --- | --- | --- |
| 1 | `evidence/wf5-bridge/b2-001/fix01/D01-remediation-matrix.md` | 3459 | `ed616e8d19bc4c278a841d5c4411d237ad8cc83eda90ee0b6987cf386a875d8f` | `ed616e8d19bc4c278a841d5c4411d237ad8cc83eda90ee0b6987cf386a875d8f` | **OK** |
| 2 | `evidence/wf5-bridge/b2-001/fix01/D04-original-test-protection.md` | 1404 | `a54fe03d83c98ff6f601c1f555e9f17ac6dfd7a3fdce5dc126d889f107ac7614` | `a54fe03d83c98ff6f601c1f555e9f17ac6dfd7a3fdce5dc126d889f107ac7614` | **OK** |
| 3 | `evidence/wf5-bridge/b2-001/fix01/D09-authorization-index.md` | 912 | `5766593cd25a6804e5915a99e236c3f40537303784100d3499e2483e2e48feac` | `5766593cd25a6804e5915a99e236c3f40537303784100d3499e2483e2e48feac` | **OK** |
| 4 | `evidence/wf5-bridge/b2-001/fix01/D10-db02-fix01.json` | 2130 | `c8e10ac4601e7893dac76844650170448b509c93aceaa82c4bbaf8af14cb2598` | `c8e10ac4601e7893dac76844650170448b509c93aceaa82c4bbaf8af14cb2598` | **OK** |
| 5 | `evidence/wf5-bridge/b2-001/fix01/D12-core-coordination.md` | 1090 | `1f4c8b8c8eb2656ba68369ae620c1a770d8fca8ae9e02ac34610553a42e5c697` | `1f4c8b8c8eb2656ba68369ae620c1a770d8fca8ae9e02ac34610553a42e5c697` | **OK** |
| 6 | `evidence/wf5-bridge/b2-001/fix01/WF5-BR-B2-001-FIX01.patch` | 92129 | `0d28a85bcfc417a1598ed8fbdd5a2626dfe2eff895b06e24494fbee15d11fb3a` | `0d28a85bcfc417a1598ed8fbdd5a2626dfe2eff895b06e24494fbee15d11fb3a` | **OK** |
| 7 | `evidence/wf5-bridge/b2-001/fix01/agy-baseline-observations.json` | 9904 | `ae6d3befddad5367306c7e43b459e63108d3cd6a96ce1422141b721b6e7e1124` | `ae6d3befddad5367306c7e43b459e63108d3cd6a96ce1422141b721b6e7e1124` | **OK** |
| 8 | `evidence/wf5-bridge/b2-001/fix01/agy-hashes.txt` | 1151 | `f98eb6140546f7be02dc701efb8340bfa75a535a2f48ad39e09d7c1512eff63e` | `f98eb6140546f7be02dc701efb8340bfa75a535a2f48ad39e09d7c1512eff63e` | **OK** |
| 9 | `evidence/wf5-bridge/b2-001/fix01/agy-original-10.stderr` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | **OK** |
| 10 | `evidence/wf5-bridge/b2-001/fix01/agy-original-10.tap` | 2520 | `f979dce5f8c750c99cd7c30ccd035c02750023a094d645e55c34c314ec4c954b` | `f979dce5f8c750c99cd7c30ccd035c02750023a094d645e55c34c314ec4c954b` | **OK** |
| 11 | `evidence/wf5-bridge/b2-001/fix01/baseline-command.txt` | 345 | `df33049752e8dbb51a49f88ce1dd68cfe0187961d163f45eb4f9e94464311f92` | `df33049752e8dbb51a49f88ce1dd68cfe0187961d163f45eb4f9e94464311f92` | **OK** |
| 12 | `evidence/wf5-bridge/b2-001/fix01/baseline-exit.json` | 42 | `389de5bc371398beca30ad187df88fafb170055ff155a29f4b423e76d0df8eca` | `389de5bc371398beca30ad187df88fafb170055ff155a29f4b423e76d0df8eca` | **OK** |
| 13 | `evidence/wf5-bridge/b2-001/fix01/baseline-hashes.txt` | 2461 | `e715c8aee895fb231268ef16f9bc816a72b9753a1a0fc37d5c16b58771a55787` | `e715c8aee895fb231268ef16f9bc816a72b9753a1a0fc37d5c16b58771a55787` | **OK** |
| 14 | `evidence/wf5-bridge/b2-001/fix01/collect-results.py` | 1972 | `fc36de23c903732194fd0506fd8fa8f27c9d1af060f52d0645109f15b717802e` | `fc36de23c903732194fd0506fd8fa8f27c9d1af060f52d0645109f15b717802e` | **OK** |
| 15 | `evidence/wf5-bridge/b2-001/fix01/fixture-diff.patch` | 11046 | `790ff6354ded447e34697d329449bc9bd24cf1237fb90b19007b75ff256650d0` | `790ff6354ded447e34697d329449bc9bd24cf1237fb90b19007b75ff256650d0` | **OK** |
| 16 | `evidence/wf5-bridge/b2-001/fix01/original-42.stderr` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | **OK** |
| 17 | `evidence/wf5-bridge/b2-001/fix01/original-42.tap` | 51702 | `46368c369c7513957c75959db77b6862e9c541f54c8de0d3bb322f3bd90b35a8` | `46368c369c7513957c75959db77b6862e9c541f54c8de0d3bb322f3bd90b35a8` | **OK** |
| 18 | `evidence/wf5-bridge/b2-001/fix01/repro-1.exit` | 2 | `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa` | `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa` | **OK** |
| 19 | `evidence/wf5-bridge/b2-001/fix01/repro-1.stderr` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | **OK** |
| 20 | `evidence/wf5-bridge/b2-001/fix01/repro-1.tap` | 109529 | `b3853a0c1973fe236b666d384d69047d1a16f628082c5d5d1431488909816468` | `b3853a0c1973fe236b666d384d69047d1a16f628082c5d5d1431488909816468` | **OK** |
| 21 | `evidence/wf5-bridge/b2-001/fix01/repro-2.exit` | 2 | `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa` | `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa` | **OK** |
| 22 | `evidence/wf5-bridge/b2-001/fix01/repro-2.stderr` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | **OK** |
| 23 | `evidence/wf5-bridge/b2-001/fix01/repro-2.tap` | 109524 | `5b9e9ddb49f10396c0b9fa02b25c792e1c23a789a2f66b19c184e9d0c3aeca1c` | `5b9e9ddb49f10396c0b9fa02b25c792e1c23a789a2f66b19c184e9d0c3aeca1c` | **OK** |
| 24 | `evidence/wf5-bridge/b2-001/fix01/reproduce.sh` | 656 | `68f566264805fac7b4a73b09841579fc8fe22539578c1c0111e834354df5fbe7` | `68f566264805fac7b4a73b09841579fc8fe22539578c1c0111e834354df5fbe7` | **OK** |
| 25 | `evidence/wf5-bridge/b2-001/fix01/source-diff-stat.txt` | 1158 | `3db2cfda6601dbef7f328f0e63e4ba133d6e5435493e63323d869c72154f5a3f` | `3db2cfda6601dbef7f328f0e63e4ba133d6e5435493e63323d869c72154f5a3f` | **OK** |
| 26 | `evidence/wf5-bridge/b2-001/fix01/test-results.json` | 360488 | `0bfdecb50c6c5052c18433973ce3b77f7312716a05d68d1f308746335ed6210c` | `0bfdecb50c6c5052c18433973ce3b77f7312716a05d68d1f308746335ed6210c` | **OK** |
| 27 | `experiments/wf5-bridge-b2/HANDOFF-M02-M03.md` | 3750 | `670fab9dbe0f4f849dc6ac4a0002d50b32386dc284d246d6cff4ba2963b784c9` | `670fab9dbe0f4f849dc6ac4a0002d50b32386dc284d246d6cff4ba2963b784c9` | **OK** |
| 28 | `experiments/wf5-bridge-b2/INTERFACE-COMPATIBILITY.md` | 2164 | `cf3163defbe192ffc054236e230db4437a0e3bbd4677b2ce28d8e2ec8d4c0aa1` | `cf3163defbe192ffc054236e230db4437a0e3bbd4677b2ce28d8e2ec8d4c0aa1` | **OK** |
| 29 | `experiments/wf5-bridge-b2/README.md` | 3586 | `05875c45e51d0c172f4213b2027ff3c2b15872501cc3edf0442bd41643594144` | `05875c45e51d0c172f4213b2027ff3c2b15872501cc3edf0442bd41643594144` | **OK** |
| 30 | `experiments/wf5-bridge-b2/TRACEABILITY.md` | 3396 | `fea5d3ffd62a674b18489a9847d292f904f6c31afbbf6066a0bd98f2391c8722` | `fea5d3ffd62a674b18489a9847d292f904f6c31afbbf6066a0bd98f2391c8722` | **OK** |
| 31 | `experiments/wf5-bridge-b2/interfaces/example-fixture.json` | 1005 | `16d98a14e445f6f4f7c632b41c6c87beabbbf416fefbe914f31ba7257464d654` | `16d98a14e445f6f4f7c632b41c6c87beabbbf416fefbe914f31ba7257464d654` | **OK** |
| 32 | `experiments/wf5-bridge-b2/interfaces/native-adapter-fixture.schema.json` | 5450 | `409857c235219a9386e2e423b7f62181e1855149ce47437cc238bc13a26ec06d` | `409857c235219a9386e2e423b7f62181e1855149ce47437cc238bc13a26ec06d` | **OK** |
| 33 | `experiments/wf5-bridge-b2/interfaces/native-capability-descriptor.schema.json` | 4999 | `75b238d716a7e2eb1c41812ff5fc9806285effcb32526e3dae9022192b6bba36` | `75b238d716a7e2eb1c41812ff5fc9806285effcb32526e3dae9022192b6bba36` | **OK** |
| 34 | `experiments/wf5-bridge-b2/interfaces/native-event-envelope.schema.json` | 8931 | `4e28753d779d61c3f69361a6a85edb179fb0940815675a730ced1e94cc7bee96` | `4e28753d779d61c3f69361a6a85edb179fb0940815675a730ced1e94cc7bee96` | **OK** |
| 35 | `experiments/wf5-bridge-b2/package.json` | 33 | `a90fc33418afa2b9cbf4768524b021135b965ecdf993457505bfae3ac44a8428` | `a90fc33418afa2b9cbf4768524b021135b965ecdf993457505bfae3ac44a8428` | **OK** |
| 36 | `experiments/wf5-bridge-b2/src/bridge.ts` | 20827 | `487e7936630b3e4d42593e205d22f411e69433124f6f02b640c2550c4cd196b1` | `487e7936630b3e4d42593e205d22f411e69433124f6f02b640c2550c4cd196b1` | **OK** |
| 37 | `experiments/wf5-bridge-b2/src/capabilities.ts` | 3576 | `c137072373d453f4eae1a7869642e39a8f4fe7f46d9ddd397ce3d7de1a694a05` | `c137072373d453f4eae1a7869642e39a8f4fe7f46d9ddd397ce3d7de1a694a05` | **OK** |
| 38 | `experiments/wf5-bridge-b2/src/checkpoint.ts` | 4038 | `14f3a5c473e0b4b1de2199b359021ab6d41056c991ea8044332e887170eb0d00` | `14f3a5c473e0b4b1de2199b359021ab6d41056c991ea8044332e887170eb0d00` | **OK** |
| 39 | `experiments/wf5-bridge-b2/src/core.ts` | 4721 | `cced08c8ac6be46b67f669830704fa5a651753fc22d2ac9af713e0c7e59fa854` | `cced08c8ac6be46b67f669830704fa5a651753fc22d2ac9af713e0c7e59fa854` | **OK** |
| 40 | `experiments/wf5-bridge-b2/src/events.ts` | 2566 | `06de3cb9bece1d95bf3c147bee876a3a716ed2e282ea4c4167580b76bde66df8` | `06de3cb9bece1d95bf3c147bee876a3a716ed2e282ea4c4167580b76bde66df8` | **OK** |
| 41 | `experiments/wf5-bridge-b2/src/interfaces.ts` | 3812 | `8e5b9c0197515c0f8c4094db1e68dafd82f8cf3288fb7c2b460907956e48157d` | `8e5b9c0197515c0f8c4094db1e68dafd82f8cf3288fb7c2b460907956e48157d` | **OK** |
| 42 | `experiments/wf5-bridge-b2/src/model.ts` | 5371 | `b060c7ed3353bdf56f21925e297659f035c7eafd3111878c6e73d3e760bc3c96` | `b060c7ed3353bdf56f21925e297659f035c7eafd3111878c6e73d3e760bc3c96` | **OK** |
| 43 | `experiments/wf5-bridge-b2/src/receipt.ts` | 414 | `4f6b569ff1bb33e68189371edf9a4f81df105c2e54601475c5ca3acb910a93a0` | `4f6b569ff1bb33e68189371edf9a4f81df105c2e54601475c5ca3acb910a93a0` | **OK** |
| 44 | `experiments/wf5-bridge-b2/src/runtime.ts` | 7848 | `e970149624953a728074dc1ccfe4531df3b1fa34bf6e20c85a7fee733bbace87` | `e970149624953a728074dc1ccfe4531df3b1fa34bf6e20c85a7fee733bbace87` | **OK** |
| 45 | `experiments/wf5-bridge-b2/src/store.ts` | 1401 | `9168937a4686f7a2a3e63b431308e9ff12a8b834399d25ddc17a601d0760e692` | `9168937a4686f7a2a3e63b431308e9ff12a8b834399d25ddc17a601d0760e692` | **OK** |
| 46 | `experiments/wf5-bridge-b2/test/b2.test.ts` | 25775 | `311d81198928ce120bfcc18fc3eba447713e0e979b7d9bae0f103009323d3ef1` | `311d81198928ce120bfcc18fc3eba447713e0e979b7d9bae0f103009323d3ef1` | **OK** |
| 47 | `experiments/wf5-bridge-b2/test/fix01.test.ts` | 16183 | `c616060e81befe41b0117cd9f7bc3bad59df43039862b24b977a204cf50fe035` | `c616060e81befe41b0117cd9f7bc3bad59df43039862b24b977a204cf50fe035` | **OK** |
| 48 | `experiments/wf5-bridge-b2/test/fixtures.ts` | 7722 | `67d82f715b5db4a82078ded15db723e93347849f4b332ed1123d2e00953ba7e3` | `67d82f715b5db4a82078ded15db723e93347849f4b332ed1123d2e00953ba7e3` | **OK** |
| 49 | `experiments/wf5-bridge-b2/test/restart-child.ts` | 414 | `5c659923f67259c31a7a293cdfd995c623442e40c8740e4d290c2ff975f89c86` | `5c659923f67259c31a7a293cdfd995c623442e40c8740e4d290c2ff975f89c86` | **OK** |
