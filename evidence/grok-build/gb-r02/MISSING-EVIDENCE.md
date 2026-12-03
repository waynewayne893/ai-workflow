# Missing evidence declaration

This file records evidence that exists as bytes outside git, or that never existed as a file. Nothing here was reconstructed and presented as an original source.

## Never stored

- GB-R01 test source. The checks ran as inline Python in the shell and were not saved as source files. They were not rewritten for this commit.
- GB-R01 terminal transcript. The terminal folder contained no captured log. `protocol-results.json`, `t1-rerun.json`, `t11-sticky-denial.json`, and the two SQLite files are the raw outputs that were stored.
- A pre-amendment copy of `protocol-results.json`. The stored file was amended during GB-R01 to mark the first T1 assertion invalid and T10 not run. The original numeric detail remains inside that file. `t1-rerun.json` is the separate authoritative race rerun.

## Official pages withheld from git

The retrieved Cloudflare and Google documentation pages do not contain a redistribution license. Their full text is not committed. Hashes below identify the exact bytes reviewed. A later fetch of the same URL can differ. Duplicate hashes mean the same bytes were saved twice.

| SHA-256 | Bytes | Artifact path | Source URL |
| --- | ---: | --- | --- |
| `babe08001353559eb553e0e9c2850ae98381fe8f3cc397bcb4038f35784272c0` | 16357 | `docs/cf-do-limits.md` and `handoff/gb-r01-evidence/cf-do-limits.md` | https://developers.cloudflare.com/durable-objects/platform/limits/ |
| `f1e4699a5c6abf320196415f5e484536d571d42bb4ab6d2ccd30fc2ffa998fd2` | 20512 | `docs/cf-do-pricing.md` and `handoff/gb-r01-evidence/cf-do-pricing.md` | https://developers.cloudflare.com/durable-objects/platform/pricing/ |
| `e7c7a42aca6f85bc3f0bdadb918979aed8e926c8438127f477a72d4b227f3083` | 4183 | `docs/cf-sqlite-billing.md` and `handoff/gb-r01-evidence/cf-sqlite-billing.md` | https://developers.cloudflare.com/changelog/post/2025-12-12-durable-objects-sqlite-storage-billing/ |
| `654550ada073e814a41e14e2adb2ecf08a2d649611a6dba3f35cdd6358956187` | 28849 | `docs/cf-workers-limits.md`, `handoff/gb-r01-evidence/cf-workers-limits.md`, and `handoff/gb-r01-evidence/cf-workers-limits-account.md` | https://developers.cloudflare.com/workers/platform/limits/ |
| `4054b25b84e5748bc80fcdea59d88113cb6174f766edf6c145901a40f5b8188d` | 37342 | `docs/cf-workers-pricing.md` and `handoff/gb-r01-evidence/cf-workers-pricing.md` | https://developers.cloudflare.com/workers/platform/pricing/ |
| `78f3df546b6f17f2f1ccbb2cac6104d8491239343cdb578cc988a26af595d071` | 7958 | `docs/observability-pricing.md` | https://developers.cloudflare.com/observability/pricing/ |
| `7287d2312772482a725beeb63f9d7d5a3f00094273077efea6f8d5b292de67ec` | 18893 | `docs/workers-logs.md` | https://developers.cloudflare.com/workers/observability/logs/workers-logs/ |
| `6fd5feaf0df40ebdaae8c47418b15b067d5c15f62305aa5bb6cbc51b864dc231` | 7429 | `handoff/gb-r01-evidence/cf-do-index.md` | https://developers.cloudflare.com/durable-objects/ |
| `06904e7e26de521e566606810d3258bd966e9b464b91edbfc07ed3e6a4958361` | 85589 | `handoff/gb-r01-evidence/cf-do-rules.md` | https://developers.cloudflare.com/durable-objects/best-practices/rules-of-durable-objects/ |
| `89fd8512364e0af3c30f0b399c84f58571ac62a0aff8c8f92dd36ea8e453b3da` | 40590 | `handoff/gb-r01-evidence/cf-do-sqlite.md` | https://developers.cloudflare.com/durable-objects/api/sqlite-storage-api/ |
| `4eabde353f52d285f3252ea780304ed439ae0e029e89951568577dd6dd4d04c0` | 5009 | `handoff/gb-r01-evidence/gas-lock.html` | https://developers.google.com/apps-script/reference/lock/lock |
| `f358d7d47ac4da73364f167a6a04cbb1ff52fbf920e4881acc8597197d78d8aa` | 3161 | `handoff/gb-r01-evidence/gas-lockservice.html` | https://developers.google.com/apps-script/reference/lock/lock-service |
| `e9c24ab183c9623f73134514fb5146c8acf3ebd8ec74ef96668d6addcad671d2` | 4300 | `handoff/gb-r01-evidence/gas-manifest.md` | https://developers.google.com/apps-script/manifest |
| `16963e10f60f73f0b15f29d9c412bceb8686205e2863afa6ab1f7c4941fa2c10` | 1829 | `handoff/gb-r01-evidence/gas-manifests.md` | https://developers.google.com/apps-script/concepts/manifests |
| `e39d232ffd668d29532b000cb8543fcff6d53d48a126afd1e809ddd166e65722` | 9267 | `handoff/gb-r01-evidence/gas-properties-guide.md` | https://developers.google.com/apps-script/guides/properties |
| `714d09b74b496970a60aceb8c06c08fa8aaf9d043abaea04502ced195852231b` | 3219 | `handoff/gb-r01-evidence/gas-properties.html` | https://developers.google.com/apps-script/reference/properties/properties-service |
| `90aaed7ce73c52cfb725776c38dbc09ee973a57ed186172cc69062d635e4b160` | 7589 | `handoff/gb-r01-evidence/gas-quotas.html` | https://developers.google.com/apps-script/guides/services/quotas |
| `dd6167ad2fdedeac10d8bfd70891a9a9593249e9fdc35cafdd588cbf418e8692` | 7826 | `handoff/gb-r01-evidence/gas-scriptprops.html` | https://developers.google.com/apps-script/reference/properties/properties |
| `3c80f82d2ec296eb820d2d0c17b98a1e747316dffe16b8ac894563552cfda461` | 10303 | `handoff/gb-r01-evidence/gas-web.html` | https://developers.google.com/apps-script/guides/web |
| `7d8c6db27eaf88d7389a73ba97ecbbf11ef36626e434c7912866fda12cf4a80a` | 1340 | `handoff/gb-r01-evidence/gas-webapp-manifest.md` | https://developers.google.com/apps-script/manifest/web-app-api-executable |

`handoff/GB-R01-PRESERVED-SHA256.txt` and `EVIDENCE-MANIFEST.txt` still list these hashes. Those manifests are committed. The page bodies are not.
