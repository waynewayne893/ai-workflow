# Reproduction

These commands stay outside the git repository. They install pinned local packages, run the disposable workerd prototype, and do not log in to Cloudflare.

```bash
bash /opt/cursor/artifacts/gb-r02/reproduce.sh
```

Expected authoritative result: 18 passed, 0 failed, exit code 0. The script writes a fresh log under `/tmp/gb-r02-reproduce/logs/runtime-tests.jsonl`. The preserved GB-R02 log remains `/opt/cursor/artifacts/gb-r02/logs/runtime-tests.jsonl`.
