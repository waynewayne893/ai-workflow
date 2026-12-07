WF5-BR-DSH-PILOT-001 — DeepSeek Harness 自身扩展研发就绪性研究
Parent Task: waynewayne893/ai-workflow#5
Authorization: R1 — Restricted Static Research Only
执行方式: 仅静态复用已读取的固定上游源码与 M01/M02/M03 已交付证据；0 工具调用、0 命令、0 工作区修改、0 插件加载、0 Runtime、0 GitHub 写入、0 额外模型/Agent。
结论状态: RESEARCH PARTIAL（研究已交付，可进入 Codex 独立静态审查；关键输入不可用与安全属性未验证已明确登记）

D01 — Fixed Source and Permission Inventory
D01.1 固定输入与访问状态
输入	固定版本	本次可访问性	证据状态
DSH upstream source	9c2670d3bce5275e0d1610272958121af87787bb（0.2.2-rc.5）	复用 M01/M02 已读取的固定文件（protocol/client/server、sdk-app README、checkpoint policy、sandbox、Cordis、Creator note 等）	VERIFIED_STATICALLY（复用）
WF5-Bridge FIX02	b8dbdf258557c71550dcb134600471b98c91dd7a	本会话未读取	UNAVAILABLE
AGY-003	ff7b5acbab0dd1af17084ab48eab2997fbc1b578	本会话未读取	UNAVAILABLE
M02 accepted evidence	2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030	已在本会话交付并复用	VERIFIED_STATICALLY（已交付证据）
M03 fixtures	4b8b92226e727385abc288f994b86e51ee0e4cef	已在本会话交付并复用	VERIFIED_STATICALLY（合成素材）
Joint candidate design	eea671532ba64adf5fe6dd51ccebdc83ed416d4d	本会话未读取	UNAVAILABLE
Shared Contract	0.3.0-draft / NOT FROZEN	私有材料未提供，未访问	UNAVAILABLE
Local installed DSH checkout	app.asar 路径	本任务未授权本地源码读取；仅使用固定上游公开源码证据	UNAVAILABLE（本地）
D01.2 权限与门禁快照
项目	状态
当前会话宿主文件策略	danger-full-access；审批提示禁用（宿主环境事实，不等于本任务授权）
本任务执行范围	R1 静态研究；文本交付；禁止任何写入/执行/插件/Runtime/GitHub/委派
P1-DSH-APPROVAL	OPEN
DSH Engineering Write	BLOCKED
E05-D	BLOCKED
E04-C / B2 Mock / Shared Contract Freeze	DEFERRED / NOT AUTHORIZED / PENDING（历史状态保持）
FIX03 工程实施	未启动
关键判定: 宿主 danger-full-access 是环境权限，不是研究授权；DSH 当前不能把自身环境权限当作工程写入或自审批依据。

D02 — Full SDK Extension Surface
扩展点	原生事实（固定源码/符号）	可做	限制	等级
Launch/Profile 配置	DeepSeekHarnessOptions：profile、dshHome、patches、provider、model、cwd、approvalRequests、超时（packages/sdk/client/src/types.ts）	外部选择 profile、叠加 patch、独立 home/工作目录	配置仍是受信组合；stdout 纯度需部署保证	VERIFIED_STATICALLY
握手与路由	initialize → serverInfo；llm.resolveCallConfig 校验 provider/model/effort/maxTokens；必要时挂载 DeepSeek fallback（server.ts#initialize）	启动前校验路由；拒绝不可用路由	握手成功 ≠ WF5 任务被接受	VERIFIED_STATICALLY
输入与命令	session/prompt（最低层，返回 messageId）；session/query（prompt 或原生命令）（types.ts、server.ts）	入队输入、接收 admission receipt	messageId 仅入队证明；命令结果不等于 Dispatch 完成	VERIFIED_STATICALLY
事件订阅	session.event（全部会话广播）、session.status（whole-agent）、subagent.started/finished、session.query.completed；客户端 subscribe / subscribeSessionTree（types.ts、client.ts、server.ts）	规范化事件、过滤血缘、构造回执素材	无 runtime instance id；SessionEvent 完整 schema 未验证；低序号/迟到/冲突需外部判定	VERIFIED_STATICALLY / INFERRED
等待	session/wait {sessionId}：根 idle + 受管后代完成；通知先于响应（server.ts#wait）	等待模型/受管后代活动	不证明后台 Job、远端或进程树停止	VERIFIED_STATICALLY
恢复	session/resume + agents.resume：恢复持久化会话、修复中断最后一轮、不发新输入；拒绝子会话/缺失/已打开（server.ts#resume）	会话级恢复	不是 WF5 工程检查点接续；中断工具结果 UNKNOWN	VERIFIED_STATICALLY
关闭	close()：协议 shutdown（best-effort）→ stdin EOF → POSIX SIGTERM / Windows 强杀；仅在真实进程退出后 resolve（client.ts、dispose.ts）	进程级终止尝试	无 per-session cancel/close；不证明进程树/后台/远端全部停止	VERIFIED_STATICALLY
审批	approval/request：sessionId、toolName、callId?、reason?；仅 allowed-once 单次授权；非法响应 fail-closed（types.ts、server.ts）	外部审批处理	只覆盖 runtime 发起审批的调用；不证明每次模型请求/工具执行被拦截	VERIFIED_STATICALLY
用户问题	user-question/ask / user-question.cancelled（types.ts、server.ts）	外部应答/取消	问题等待是进程本地；不是持久句柄	VERIFIED_STATICALLY
工作目录	`session/working-directory/get	set；未知 id 创建会话（types.ts、server.ts`）	受控目录切换	不是权限隔离；需静态 profile + OS 控制
MCP	原生只有 MCP client/manager/resources（packages/mcp/README.md）；无公开 MCP Server 包组	可选只读外部数据	模型可调用 MCP 工具；控制面不用 MCP	VERIFIED_STATICALLY
Preset	@deepseek-ai/dsh-agent-preset-registry；声明式工具/提示组合；不是安全沙箱（packages/preset/agent-preset-registry/README.md）	组合 Agent 能力	YAML/插件可执行 Host 代码；旧 revision 不跨重启	VERIFIED_STATICALLY
结论: Full SDK 的扩展面足以支撑外部确定性 Adapter（配置、事件、恢复、关闭、审批应答）；不足以单独证明每次请求/工具执行的强制门禁、run 级取消、完整停止证明与原生 Dispatch/Instance 身份。

D03 — Plugin and Creator Mode Boundary
D03.1 Cordis 插件机制（固定源码事实）
插件是实现 Service/apply(ctx) 的对象；通过 inject 声明依赖；注册通过 ctx.effect()/ctx.on() 可逆；Loader 解析 !!js 配置与 disabled；事件有 emit/waterfall/parallel/serial/bail 模式（docs/cordis-primer.md）。
插件运行在 Host 进程内，可访问 ctx 服务（tools、llm、sessions、sandbox 等）；不是与 Host 隔离的第三方沙箱。
插件加载/启用/安装由 plugin_manager 与 profile 事务管理；sdk-app 的 SDK profile 启用 tool-plugin-manager（packages/bundle/sdk-app/cordis.patch.yml），每次操作需要 full-access 或逐次审批。
D03.2 Creator Mode 与标准模式
维度	Creator Mode	标准模式	证据
新增权限	无；启用既有 plugin_manager	固定版本中同样可以启用同一工具	.agents/notes/implemented/architecture/2026-09-16-creator-persistent-plugin-management.md
安装路径	Agent 编写包与 Loader YAML（workspace 文件），install_bundle	相同	同上
安装门禁	整个管理工具要求 danger-full-access 或逐次审批；低沙箱模式下 ask/never	相同门禁	同上
影响范围	profile 持久化，影响该 profile 所有会话；重启后保留	相同	同上
HMR	新 bundle 可热激活；包替换需重启	相同	同上
是否安全隔离	否	否	Creator note + preset README
是否外部监督绕过	不自动绕过；但 plugin_manager 是 Host 代码执行面	相同	同上
结论: Creator Mode 不是权限升级，也不是隔离；它把“安装 Host 代码”的能力显式暴露给模型/操作者。若 DSH 同时拥有该能力与审批权，则形成自审批循环风险。

D03.3 插件可访问资源与版本/回退
可访问：Host 进程内的 Cordis 服务、文件系统服务、持久化、LLM、工具、Session 等；插件代码以 Host 权限运行（Creator note 明示）。
版本固定/哈希验证/隔离/回退：未在已读固定源码中获得完整契约 → UNVERIFIED；已确认 profile 变更持久化、影响所有会话、包替换需重启；未见强制签名/哈希门禁证据。
Host Plugin 与 Session Plugin 的精确职责边界：已读材料只支持 Host/Client 分裂与 preset 作用域；“Session Plugin”作为稳定契约未获直接定义 → UNVERIFIED。
D04 — Approval and Host Security Gap Register
ID	Gap	证据/场景	影响	建议控制	验证要求
G1	自审批循环	DSH 可生成 APPROVED/PASS 文本；若 Adapter 把模型文本当审批，则开发者=审批者=执行者	未授权 Host 代码/写入	审批必须来自 Core/Human 的外部签名/租约，模型文本仅作展示	审批伪造/重放负测试
G2	Creator/plugin_manager Host 代码	全权限会话可无额外提示安装 Host 代码；profile 影响所有会话	权限扩大、跨会话污染	生产 profile 禁用 plugin_manager；插件哈希/版本允许列表；OS 隔离	安装拒绝/回退测试
G3	审批覆盖不完整	原生只对发起的 approval 调用回传；无证据覆盖每次模型请求/工具执行	绕过门禁	受控传输层或 Runtime Guard Plugin（候选，未验证）	全量拦截证明
G4	无 per-session cancel / stop proof	SDK 无 cancel RPC；close 是进程级；插件卸载不退出	任务误判停止	Supervisor 进程树/Job/远端证据；STOP_UNKNOWN 保留所有权	停止范围测试
G5	版本/回退未证明	profile 变更持久化；无签名/哈希门禁证据	供应链/回滚风险	固定 commit+哈希清单；隔离 home；快照回退	版本漂移/回退演练
G6	隔离不足	sandbox 是 same-world；插件在 Host 进程	越权文件/网络	容器/微 VM/专用账户；Windows Job Object 仅生命周期	隔离边界测试
G7	日志/数据外发	会话 JSONL 本地；模型请求发往 provider；MCP 可选外连	数据合规	独立数据授权；禁用 telemetry/MCP；日志本地	数据流审计
G8	P1-DSH-APPROVAL 未闭合	历史门禁 OPEN；Engineering Write BLOCKED	工程写入不可启动	保持 BLOCKED，另立专项验收	Human 明确解锁证据
G9	Auto Review 不可信	模型/自动流程可生成 PASS 类文本	审批伪造	不采用 Auto Review 作为授权来源	审计日志
G10	宿主权限/任务权限错配	宿主动态为 danger-full-access；R1 只允许静态研究	误用环境权限	任务级 deny-by-default；外部监督独立记录	合规审计
D05 — Existing M02/M03 Reuse Assessment
资产	可复用内容	状态	不可复用/缺口
M02 (2c1e7afd…)	原生事件清单/映射、身份与血缘、生命周期语义、停止边界、审批/关闭事实	VERIFIED_STATICALLY（已交付）	完整 SessionEvent schema、run 级取消、每次请求门禁、runtime instance id
M03 (4b8b9222…)	16 个 SYNTHETIC fixtures、FX01–FX08、JSON 结构、Mock 场景	VERIFIED_STATICALLY（合成素材）	正式 JSON Schema 校验、Envelope 转换、真实 Runtime 证据
M01	SDK 组合、sdk-minimal、sandbox、preset、Creator note	VERIFIED_STATICALLY（复用）	插件发现/加载细节、Host/Session Plugin 精确定义
AGY-003	历史问题协调	UNAVAILABLE	未读取，不据此下结论
FIX02	Bridge 修复事实	UNAVAILABLE	未读取
Joint candidate design	联合候选	UNAVAILABLE	未读取
MiniMax INT-FIX02-F06	—	不承接	明确排除
未验证的自身扩展安全属性: 每次请求/工具执行拦截、插件加载边界、Creator 绕过外部监督、版本/哈希/回退、外部撤销通道、自审批分离。

D06 — Minimal Self-Extension Candidate
D06.1 候选：Bridge-Side Full SDK Adapter Extension（BSCEA）
需求关联: M02/M03 已证明事件、身份与停止边界，但 Bridge 仍缺一个可执行、可 Mock、可审查的确定性 Adapter 扩展：把 SDK 事件绑定到 Dispatch/Instance，生成回执，接入外部停止证据。
不选择插件的原因: 现有 SDK 扩展点（profile patch、事件订阅、审批应答、resume、close）足以承载该需求；插件会引入 Host 权限与版本耦合，且不能替代外部 instance/stop 证据。
候选实现位置: Bridge 侧外部 TypeScript 模块；不修改 DSH 源码、不写工作区、不加载插件。

D06.2 候选接口（伪代码，仅文本）
ts


type DispatchId = string;
type InstanceId = string;
type OwnershipVersion = number;

interface LaunchRequest {
  dispatchId: DispatchId;
  workspace: string;
  dshHome: string;
  profile: "sdk" | string;
  patches?: string[];
  provider: string;
  model: string;
}

interface LaunchReceipt {
  dispatchId: DispatchId;
  instanceId: InstanceId | null;   // from external supervisor, never native
  nativeSessionId: string | null;
  messageId: string | null;        // admission only
  launchObservation: "ACKNOWLEDGED" | "ACK_LOST" | "IN_FLIGHT" | "UNKNOWN";
}

interface StopEvidence {
  instance: "ACTIVE" | "STOPPED" | "UNKNOWN" | null;
  processTree: "ACTIVE" | "STOPPED" | "UNKNOWN" | null;
  backgroundJobs: "ACTIVE" | "STOPPED" | "UNKNOWN" | null;
  childAgents: "ACTIVE" | "STOPPED" | "UNKNOWN" | null;
  remoteRuns: "ACTIVE" | "STOPPED" | "UNKNOWN" | null;
  otherWriters: "ACTIVE" | "STOPPED" | "UNKNOWN" | null;
}

interface BsceaSession {
  launch(req: LaunchRequest): Promise<LaunchReceipt>;
  status(dispatchId: DispatchId): Promise<StatusView>;
  cancel(dispatchId: DispatchId): Promise<"CLOSE_REQUESTED" | "REFUSED" | "UNKNOWN">;
  checkpoint(dispatchId: DispatchId): Promise<CheckpointRef | null>;
  resume(ref: CheckpointRef): Promise<ResumeOutcome>;
  receipt(): Promise<ReceiptEnvelope>;
  reconcile(dispatchId: DispatchId): Promise<ReconcileOutcome>;
  verifyStop(instanceId: InstanceId): Promise<StopEvidence>;
}
输入边界: 仅 SDK 启动/输入/订阅/恢复/关闭接口；输出边界: 只追加 Journal、Envelope、Receipt，不写 DSH 源码、不安装插件。
所需权限: 进程 spawn、独立 dshHome/workspace、profile patch、SDK stdio；不新增凭据，不访问 GitHub，不安装包。
拒绝行为: approval/request 无外部应答 → fail-closed；Supervisor 无证据 → STOP_UNKNOWN；身份冲突/未知 → 保留冲突素材，不覆盖。
安全失败条件: 缺 instanceId、无外部所有权、无停止证据、旧事件覆盖当前状态、模型文本被当审批。
状态恢复: Journal append-only；checkpoint→sessionId 映射；中断工具结果 UNKNOWN；禁止自动重试。
Mock 测试: 用 M03 的 16 个 fixture；不接触真实 Runtime。
独立审查: Codex 静态审查接口/威胁模型/测试；Human 授权后由 MiniMax 或授权工程 Agent 实施。
回退: 删除/禁用 Bridge 模块；不改 DSH profile；无宿主残留。

D07 — Candidate Permission and Threat Model
资产/威胁	场景	现有控制	缺口	要求
所有权	Bridge 把本地 idle 当释放依据	Core 全局 Claim/Release	Adapter 无权释放	任何 STOP_UNKNOWN 保留所有权
审批	DSH 自己生成 APPROVED	原生 allowed-once	无外部签名	审批只由 Core/Human 外部通道授予
Dispatch 身份	两 dispatch 绑同一 session	Journal 可记录	原生无冲突检测	冲突保留并拒绝新绑定
停止	单进程退出当全停	close 等真实退出	无进程树/后台/远端证据	Supervisor 六范围证据
插件供应链	Creator 安装未经校验代码	审批/权限	无哈希/版本强制证据	固定版本+哈希+隔离+回退
事件重放	旧事件覆盖当前状态	append-only	无原生 fencing	旧 Attempt/Instance 标 stale
数据	会话日志/模型数据外发	本地 JSONL	provider/MCP 数据流	独立数据授权；MCP 默认关闭
自审批	DSH 同时开发/审批/执行	历史门禁	缺职责分离证据	三者分离；工程写入 BLOCKED
残留风险: 无真实 Runtime 的插件边界、无签名 Supervisor 证据、无插件哈希/回退实证、无每次请求门禁证明。

D08 — Mock Verification and Independent Review Plan
Schema/结构测试: M03 16 个 fixture 的 JSON 结构、枚举、synthetic: true、观测全 SYNTHETIC、无 CONTROL_DECISION；正式 JSON Schema 引擎校验由 Codex 完成。
Normalizer 测试: session.event/status/subagent/query.completed 到 Envelope 的字段映射；UNKNOWN/null 不补造；旧事件只追加。
身份/冲突测试: 两 dispatch 同 session；未知实例；旧绑定；可信当前绑定冲突；不覆盖当前状态。
启动对账测试: ack lost、known/unknown execution、不自动重试。
停止测试: 六范围分别 ACTIVE/STOPPED/UNKNOWN；任一未知 → STOP_UNKNOWN；CANCEL_REQUESTED 不等于 STOP_CONFIRMED。
审批测试: 模型生成 APPROVED 不被接受；无外部应答 fail-closed；allowed-once 单次有效。
Mock 边界: 不启动 Runtime；fixture 标记 SYNTHETIC；不得把 fixture 当真实证据。
独立审查: Codex 审查接口、威胁模型、测试与证据；Human 最终验收；DSH 不得自审。
D09 — DSH Engineering Write Readiness Assessment
A. DSH 当前可以承担的研究工作
固定源码静态分析、事件/身份/生命周期语义梳理。
合成 fixture、Mock 测试方案、威胁模型、接口草案、文档。
复用 M01/M02/M03 证据，输出差距与风险登记。
B. 可以输出候选代码但不能执行的工作
BSCEA 的 TypeScript 接口/伪代码、Envelope/Receipt schema、Mock 测试用例文本。
候选 profile patch 文本、验证清单、回退方案。
不得写入工作区、不得提交、不得加载/运行。
C. 必须由 MiniMax 或其他授权工程 Agent 代工的工作
任何仓库写入、分支/commit/push。
包构建、插件打包/安装/加载、真实测试执行。
真实 Runtime 集成、Supervisor/OS 级隔离接入、性能/故障注入。
独立安全测试与生产配置加固。
D. 未来必须通过专项安全验收才能开放的工作
DSH Engineering Write 解锁（当前 BLOCKED）。
插件安装/加载/Creator Mode plugin_manager 在生产 profile 启用。
自审批分离与外部授权/撤销通道实证。
插件版本固定、哈希验证、隔离、回退演练。
每次模型请求/工具执行门禁的覆盖证明。
进程树/后台 Job/子 Agent/远端/其他写入者的停止证明。
真实 Runtime 与 B3 实验授权。
Shared Contract 冻结与正式 DB-02 回执规范化。
判定: DSH Engineering Write NOT READY；P1-DSH-APPROVAL OPEN、DSH Engineering Write BLOCKED、E05-D BLOCKED 保持不变。

D10 — DB-02 Research Receipt
字段	值
Task	WF5-BR-DSH-PILOT-001
Authorization	R1 — Restricted Static Research Only
Execution	静态研究；0 工具调用、0 命令、0 文件写入、0 插件、0 Runtime、0 GitHub
Fixed sources	DSH 9c2670d…、M02 2c1e7afd…、M03 4b8b9222… 复用；FIX02/AGY-003/joint design UNAVAILABLE
Evidence grades	VERIFIED_STATICALLY / INFERRED / UNVERIFIED / BLOCKED（本报告内标注）
Runtime verification	NONE
Engineering write	BLOCKED（未解锁）
Review	Codex independent static review: PENDING
Acceptance	Human acceptance: PENDING
Final status	RESEARCH PARTIAL（研究已交付；关键输入不可用与安全属性未验证；可进入独立静态审查）
DB-02 分项:

execution: research delivered; partial completeness; no runtime/write.
review: pending (Codex).
acceptance: pending (Human).
停止点
DSH SELF-EXTENSION READINESS RESEARCH DELIVERED.

等待 Codex 独立审查及 Human 后续裁决。
不宣称 DSH Engineering Write 已解锁；不启动 Standalone Authority；不修改 Shared Contract；不进入 FIX03、B3 或任何真实工程实施。