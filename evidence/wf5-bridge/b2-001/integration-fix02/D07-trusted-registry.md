# D07 · Pinned Mock Registries and Transport Correlation

固定的 Mock 控制器在启动时向 Bridge 提供 Capability 与 Transport 登记器及事件来源。使用初始化时固定的登记器对象进行判定。Descriptor 的操作对象、字段映射及深层值均被递归冻结。Capability 的观察角色、决策角色、范围与记录引用须匹配独立登记。记录复制、更改、来源角色混用和调用者替换都不能取得控制资格。

对于普通请求和响应，固定 Transport 登记准确请求、响应对象，并验证请求键（若存在）、Dispatch、Session、方法及完整关联范围。登记一个请求到不同响应或 Dispatch 会失败。完全相同的重复投递保留为幂等观察，不能产生新控制资格。通用转换保留协议内容，独立可信 Transport 才能附上由 Bridge 验证的响应关联。进程内来源登记不提供生产身份认证。

I2-J 及 IFIX-F/J 覆盖有效来源、自建登记器、替换、角色、深层修改、记录复制、重复关联、跨 Dispatch 与未登记事件。见 [Capability 登记](../../../../experiments/wf5-bridge-b2/src/dsh/capabilities.ts) 和 [Transport 源码](../../../../experiments/wf5-bridge-b2/src/dsh/events.ts)。
