# GB-R01 检索摘要（10 行）

检索时间：2026-12-02 22:04 America/Tijuana。只读，未部署、未付费、未改主仓库历史。
权威全文报告：`/workspace/GROK_BUILD_GB_R01_REPORT.md`。原始页面在本机 `/tmp/gb-r01-evidence/`，不入库。
Cloudflare 官方定价页写明：Workers Free 可用 SQLite Durable Objects；超限后该类操作报错，不自动转付费。Workers Paid 最低 5 美元/月。
同一官方材料存在冲突：Workers Free 的 CPU 为 10 ms，Durable Objects 限制表又写每次请求默认 30 秒。采用前必须实测哪一条生效。
SQLite 存储计费公告目标日是 2026-01-07，并写明 Free 计划不收费；2026-12-03 UTC 取回的页面仍用将来时，不能当作“计费已经按新文案落地”的证明。
Apps Script 官方配额：脚本属性合计 500 KB、单值 9 KB、消费者每天 5 万次读写；配额可随时取消或下调且不另行通知。
Web App 清单允许 `ANYONE_ANONYMOUS`。非 Google 身份的 Agent 只能靠应用层密钥，平台登录不能当权限边界。
LockService 是互斥锁，不是已文档化的多键事务。本环境没有执行 Apps Script，也没有执行 Cloudflare 运行时。
本地 SQLite 协议测试表明：让出线程的无锁扣减会超卖；`BEGIN IMMEDIATE` 加幂等键能守住余额。这不证明两个云候选的运行时。
既有 DB-00-R01 冻结了常驻服务和额外数据库。本审查不改变该决定。
