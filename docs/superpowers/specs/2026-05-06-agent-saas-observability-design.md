# 用户端多智能体业务 SaaS 与观测平台接入设计

日期：2026-05-06  
状态：待用户评审  
范围：`ai-agent-saas` 用户端产品、`观测平台` 内部观测系统、二者之间的 telemetry 接入边界

## 1. 背景与核心判断

本设计修正一个关键产品边界：用户端智能体 SaaS 和观测平台不是同一个产品面。

用户端智能体 SaaS 面向普通业务用户、运营、客服、销售团队。他们在这里录入客户/线索、上传资料、发起多智能体业务任务、编辑结果、确认写回客户档案。

观测平台面向我们自己的研发、运维、产品和质量团队。它用于查看用户端 SaaS 的运行质量、模型调用、成本、错误、文件解析、工具调用、工作流耗时、敏感信息脱敏、质量评分和审计线索。普通 SaaS 用户不在观测平台里执行任务。

因此，第一阶段不把 `ai-agent-saas` 的用户界面完整迁入观测平台，也不让观测平台成为用户运行智能体的主入口。正确方向是：把 `ai-agent-saas` 打磨成用户端业务 SaaS，同时把它的后端执行过程接入观测平台。

## 2. 目标用户

MVP 面向两类相邻用户，但第一优先级是运营、客服、销售团队：

- 运营团队：整理客户资料、跟进用户反馈、分析活动线索、生成沟通建议。
- 客服团队：处理工单、总结问题、判断紧急程度、生成回复草稿、复盘服务质量。
- 销售团队：处理线索、生成外呼邮件/私信、调研客户和竞品、沉淀下一步跟进计划。
- 普通用户：可通过统一多智能体助手发起自然语言任务，但最终也落到明确业务工作流中。

## 3. 产品定位

产品定位为“多智能体业务任务工作台”，不是通用聊天机器人，也不是内部观测控制台。

第一版重点是让业务团队完成以下闭环：

1. 导入或录入客户/线索资料。
2. 选择一个明确业务工作流，或通过统一助手自然语言发起任务。
3. 多智能体协作处理任务。
4. 用户查看结构化结果、编辑草稿、复制或下载交付物。
5. 用户确认后，把 AI 生成的字段变更写回客户/线索档案。
6. 系统把完整执行 telemetry 发往观测平台，用于内部质量、成本和可靠性分析。

## 4. MVP 功能范围

### 4.1 六个独立业务工作流

六个工作流都进入 MVP，但不能使用一套泛化任务模板引擎。它们方向不同，必须保留各自独立的输入表单、Agent 编排、输出结构、写回规则、质量评分和观测指标。

MVP 包含：

- 线索跟进
- 客服工单处理
- 销售邮件/私信生成
- 客户资料整理
- 复盘与质检
- 竞品/客户调研

共享的是底层能力，不共享业务流程模板。共享能力包括模型调用、密钥管理、文件解析、OCR、搜索、工具注册、Temporal workflow、Supabase 数据、结果导出、观测上报和权限校验。

### 4.2 表单 + 聊天结合

产品提供两种入口：

- 六个业务入口：每个工作流有专属表单、专属输入校验和专属结果页。
- 统一多智能体助手：用户用自然语言描述任务，系统识别任务类型，补问缺失信息，然后路由到对应业务工作流。

自然语言入口不能绕过业务工作流。所有任务必须最终归类为明确工作流，方便记录、审计、质量评分、写回和观测。

### 4.3 多智能体过程展示

普通用户默认看到简化进度：

- 当前阶段
- 阶段状态
- 可读摘要
- 是否需要人工确认
- 预计下一步

高级/调试模式展示完整协作流：

- Agent 输出
- 工具调用
- 模型名称
- 耗时
- 错误
- 文件产物
- 重试记录

观测平台始终保留完整 trace、span、tool call、模型调用、成本和错误。

### 4.4 结果输出

第一版支持：

- 页面结构化报告
- 可编辑草稿，例如邮件、私信、客服回复
- 可写回客户/线索档案的字段变更草案
- 下载文件：Markdown、PDF、Word
- 复制到剪贴板

外部推送到 CRM、企业微信、飞书、钉钉、邮箱放到第二阶段。

### 4.5 用量统计

第一版做用量统计，不做收费。

记录：

- 用户任务数
- 团队任务数
- 每个工作流运行次数
- provider/model/token 用量
- 模型调用成功率和失败率
- 文件上传数量和大小
- 文件解析类型
- OCR 次数
- 下载次数
- 写回次数
- 平均任务耗时
- 分阶段耗时
- 错误率

这些数据一部分给 SaaS 用户看，一部分进入观测平台给内部团队看。

## 5. 非目标

MVP 不做：

- 把观测平台改造成用户任务执行入口。
- 把 `ai-agent-saas` 前端 iframe 到观测平台作为正式产品体验。
- CRM、企业微信、飞书、钉钉、邮箱的正式双向集成。
- 复杂 RBAC。
- 第三方开发者插件市场。
- 自动把 AI 结果写回客户档案。
- 平台方统一承担全部模型调用成本。
- 完整计费、订阅、发票、充值。

## 6. 系统边界

### 6.1 用户端 SaaS

用户端 SaaS 继续使用 Next.js，并演进为：

- Next.js 用户界面
- Supabase Auth
- Supabase Postgres
- Supabase Storage
- Temporal Workflow/Worker
- 服务端模型 provider adapters
- 文件解析和 OCR adapters
- 搜索 adapters
- 观测平台 telemetry adapter

### 6.2 观测平台

观测平台继续是独立系统：

- FastAPI backend
- React + Vite console
- Postgres
- trace/span/tool call/metrics/eval/audit

观测平台接收用户端 SaaS 的 telemetry，不持有用户端 SaaS 的业务主数据。它可以通过 metadata 过滤 tenant/team/user/workflow/task，但不成为客户/线索的主库。

### 6.3 数据边界

用户业务数据在用户端 SaaS：

- 用户账号
- 团队
- 成员关系
- 客户/线索档案
- 上传文件
- 工作流任务
- 结果草稿
- 写回记录
- 用量统计
- 用户模型 Key 密文

内部观测数据在观测平台：

- trace
- span
- tool call
- model call telemetry
- workflow metrics
- error
- eval score
- audit metadata

观测平台只记录必要 metadata，不记录模型 Key 明文，不默认保存完整敏感客户资料。

## 7. 账号、团队与权限

### 7.1 登录方式

第一版使用邮箱验证码 / 魔法链接。

由 Supabase Auth 提供：

- 邮箱登录
- magic link
- session 管理
- 用户身份

### 7.2 团队模式

第一版做基础团队模式：

- 用户可属于一个或多个团队。
- 团队共享客户/线索池。
- 团队有管理员和成员两种基础角色。
- 暂不做复杂 RBAC。

### 7.3 任务可见性

每个任务支持混合可见性：

- 仅自己可见
- 指定成员可见
- 团队可见

后续可扩展为按客户/线索归属自动继承权限，例如负责人、协作者、主管可见。

## 8. 客户/线索数据

### 8.1 数据来源

第一版支持：

- 手动录入
- 复制粘贴
- 文件导入

CRM 集成在测试稳定后进入第二阶段。

### 8.2 文件类型

第一版文件导入支持：

- CSV
- Excel
- TXT
- Markdown
- PDF
- Word
- 图片 OCR

### 8.3 文件处理模式

支持两种处理方式：

- 默认模式：上传文件，先生成可预览的结构化解析结果，用户确认后进入客户/线索档案或工作流。
- 高级模式：上传文件后直接进入指定工作流。

默认模式优先，避免 OCR 或文档解析错误污染任务结果。

### 8.4 客户/线索核心字段

第一版客户/线索档案包括：

基础信息：

- 客户/线索名称
- 类型
- 公司
- 联系人
- 职位
- 电话
- 邮箱
- 微信/WhatsApp
- 地区
- 来源

业务信息：

- 需求描述
- 意向产品/服务
- 预算
- 预计成交时间
- 决策人
- 痛点
- 阻碍点

销售状态：

- 阶段
- 优先级
- 负责人
- 下一步动作
- 下次跟进时间

标签：

- 行业
- 规模
- 风险标签
- 兴趣标签

历史：

- 关联任务
- 上传文件
- AI 建议
- 人工确认写回记录

合规：

- 数据来源
- 授权/同意状态
- 敏感信息标记

### 8.5 写回规则

AI 结果不能自动写回主档案。所有写回必须由用户人工确认。

工作流输出分为两层：

- AI 产出的建议、分析、草稿和报告。
- 可写回字段的变更草案。

用户确认后才更新客户/线索主档案，并记录写回前后差异、操作者、时间、来源任务。

## 9. 六个工作流设计

### 9.1 线索跟进工作流

目标：根据客户资料、历史沟通、需求和上下文，给出跟进优先级、下一步动作和沟通建议。

输入：

- 客户/线索档案
- 历史沟通记录
- 用户补充背景
- 可选上传文件
- 可选外部搜索

典型 Agent：

- 资料分析 Agent
- 销售策略 Agent
- 话术生成 Agent
- 风险审查 Agent
- 汇总 Agent

输出：

- 线索摘要
- 意向判断
- 优先级建议
- 下一步动作
- 下次跟进时间建议
- 沟通话术
- 风险点
- 写回草案

可写回字段：

- 阶段
- 优先级
- 需求描述
- 痛点
- 阻碍点
- 下一步动作
- 下次跟进时间
- 标签

外部搜索：

- 默认关闭
- 用户可选开启
- 团队管理员可全局禁用

### 9.2 客服工单处理工作流

目标：总结用户问题、判断情绪和紧急度、生成客服回复草稿、建议升级路径。

输入：

- 工单文本
- 聊天记录
- 客户档案
- 产品/服务说明
- 可选附件

典型 Agent：

- 问题总结 Agent
- 情绪/紧急度判断 Agent
- 解决方案 Agent
- 回复生成 Agent
- 合规/风险审查 Agent

输出：

- 问题摘要
- 情绪判断
- 紧急度
- 可能原因
- 建议回复
- 升级路径
- 风险标签
- 写回草案

可写回字段：

- 风险标签
- 客户备注
- 服务问题摘要
- 处理建议

外部搜索：

- 默认关闭，只用用户提供资料。

### 9.3 销售邮件/私信生成工作流

目标：根据客户画像、需求和产品信息，生成个性化外呼邮件、私信或跟进消息。

输入：

- 客户档案
- 产品/服务说明
- 沟通目标
- 语气选择
- 期望渠道
- 历史沟通记录
- 可选外部搜索

典型 Agent：

- 客户画像 Agent
- 卖点匹配 Agent
- 文案生成 Agent
- 反垃圾/合规审查 Agent
- 变体生成 Agent

输出：

- 邮件标题
- 邮件正文
- 私信版本
- 短消息版本
- 跟进版本
- 个性化理由
- 风险提醒

可写回字段：

- 默认不自动写回客户档案。
- 可保存为任务历史和沟通草稿。
- 用户确认后可写入下一步动作或备注。

外部搜索：

- 默认关闭
- 用户可选开启
- 团队管理员可全局禁用

### 9.4 客户资料整理工作流

目标：从文本、文件、聊天记录、表格、截图中提取客户信息，生成结构化客户/线索档案草案。

输入：

- 手动文本
- 粘贴记录
- CSV/Excel
- PDF/Word
- 图片 OCR
- 现有客户档案

典型 Agent：

- 文件解析 Agent
- 信息抽取 Agent
- 去重/归并 Agent
- 字段规范化 Agent
- 置信度评估 Agent

输出：

- 结构化客户/线索字段
- 字段置信度
- 缺失字段
- 冲突字段
- 数据来源引用
- 写回草案

可写回字段：

- 可创建新客户/线索草案。
- 可补全现有客户/线索档案。
- 必须人工确认。

外部搜索：

- 默认关闭，只用用户提供资料。

### 9.5 复盘与质检工作流

目标：审查客服或销售对话质量，给出评分、风险点、改进建议和培训反馈。

输入：

- 聊天记录
- 通话转写
- 邮件/私信记录
- 团队质检标准
- 客户档案

典型 Agent：

- 对话摘要 Agent
- 质检规则 Agent
- 风险识别 Agent
- 改进建议 Agent
- LLM Judge Agent

输出：

- 质检评分
- 分项评分
- 风险点
- 用户情绪变化
- 销售/客服改进建议
- 可复用话术
- 写回草案

可写回字段：

- 质检评分
- 风险点
- 改进建议
- 客户备注

外部搜索：

- 默认关闭。

### 9.6 竞品/客户调研工作流

目标：对客户公司、行业、竞品、新闻、公开资料进行调研，输出销售或客服可用情报。

输入：

- 客户公司/网站
- 行业
- 目标产品/服务
- 已知竞品
- 用户补充背景

典型 Agent：

- 搜索 Agent
- 来源筛选 Agent
- 公司画像 Agent
- 竞品分析 Agent
- 机会/风险 Agent
- 汇总 Agent

输出：

- 客户背景
- 行业信息
- 竞品提及
- 机会点
- 风险点
- 推荐沟通角度
- 来源列表
- 写回草案

可写回字段：

- 背景情报
- 竞品提及
- 机会点
- 风险点
- 标签

外部搜索：

- 默认开启。
- 团队管理员可全局禁用。
- 所有 query、来源、耗时、错误进入观测平台。

## 10. Human-in-the-loop

第一版支持完整 human-in-the-loop。

工作流可以在关键节点暂停，等待用户输入或确认：

- 信息不足时补问用户。
- 文件解析结果需要确认。
- 外部搜索范围需要确认。
- 中间草稿需要编辑。
- 写回字段需要确认。
- 风险较高结果需要用户复核。
- 用户可要求某一步重跑。

用户控制能力：

- 暂停任务
- 继续任务
- 取消任务
- 重跑某一步
- 编辑中间结果
- 补充资料
- 选择是否搜索
- 确认或拒绝写回

Temporal Workflow 负责 durable wait/resume，避免任务中断后丢状态。

第一版通知只做站内通知：

- 任务列表待处理标记
- 页面右上角通知
- 待确认事项
- 工作流详情页提示

邮件、企业微信、飞书、钉钉通知放后续外部集成阶段。

## 11. 模型 Provider 与路由

### 11.1 Provider 接入原则

第一版采用主流 Provider 原生接入，不要求客户填写 base URL。

产品预置：

- Provider 名称
- API URL
- 模型列表
- 参数说明
- Key 格式提示
- 测试连接逻辑

用户只需要：

- 选择服务商
- 粘贴 API Key
- 选择模型

### 11.2 初始 Provider 范围

MVP 设计支持：

- OpenAI
- Anthropic Claude
- Google Gemini
- DeepSeek
- Kimi / Moonshot
- 阿里云通义千问
- 智谱

可保留高级入口：

- 自定义 OpenAI-compatible Provider

高级入口不作为普通用户主路径。

### 11.3 用户 Key 模式

每个用户配置自己的模型 API Key。

含义：

- 用户运行任务时默认使用自己的 Key。
- 团队任务记录可共享，但凭据归个人。
- 如果用户没有配置 Key，系统引导其配置并提供测试连接。
- 用户不需要理解 API URL。

### 11.4 Key 安全

模型 Key 安全策略：

- 服务端加密存储。
- 不显示明文。
- 支持测试连接。
- 支持轮换。
- 支持撤销/禁用。
- 记录审计事件。
- 提示用户使用最小权限或专用 API Key。
- 观测平台只记录 provider、model、key_id，不记录 key 明文。

### 11.5 模型路由

MVP 支持：

- 用户全局默认模型
- 工作流默认模型
- Agent 角色模型
- 本次任务手动指定模型

路由优先级：

1. 用户本次任务手动指定模型。
2. Agent 角色指定模型。
3. 工作流默认模型。
4. 用户全局默认模型。
5. 系统推荐默认模型。

后续预留智能路由：

- 根据任务复杂度选择模型。
- 根据上下文长度选择模型。
- 根据预算选择模型。
- 根据失败率自动 fallback。
- 根据 provider 健康状态切换。

## 12. LLM Judge 与质量评分

质量评分采用混合方案：

- 规则评分
- LLM Judge
- 用户反馈

### 12.1 规则评分

规则评分用于稳定、便宜的基础质量检查：

- 字段完整性
- 格式正确性
- 是否包含行动项
- 是否命中禁用词
- 是否缺少必要免责声明
- 是否包含可写回字段
- 是否有来源引用

### 12.2 LLM Judge

MVP 使用用户自己的默认模型 Key 进行 Judge。

架构预留：

- 团队级 Judge Key
- 平台方 Judge Key
- 独立 Judge 模型
- 每个工作流不同 Judge prompt
- 每个输出维度不同评分标准

观测平台记录：

- judge provider
- judge model
- token
- 耗时
- 评分
- 失败原因

### 12.3 用户反馈

用户可以对结果进行反馈：

- 有用/无用
- 评分
- 具体问题
- 是否采纳
- 是否写回
- 编辑幅度

反馈进入质量分析和未来优化，不直接覆盖规则评分或 Judge 评分。

## 13. 文件解析、OCR 与文档智能

### 13.1 文件解析架构

文件解析必须是独立层，不能让前端把文件内容直接丢给模型。

处理流程：

1. 上传到 Supabase Storage。
2. 记录文件 metadata。
3. Worker 执行解析。
4. 生成结构化预览。
5. 用户确认。
6. 进入工作流或写入客户/线索草案。

### 13.2 混合解析策略

CSV / Excel / TXT / Markdown：

- 优先使用服务端开源解析库。

PDF / Word：

- 先尝试服务端解析文本和表格。
- 复杂、扫描件或图片型文档走阿里云 OCR/文档智能。

图片：

- 默认走阿里云 OCR。

### 13.3 OCR Provider

OCR 做多 Provider 抽象，默认 Provider 是阿里云 OCR。

Provider interface 需要支持：

- 图片 OCR
- PDF OCR
- 表格识别
- 置信度
- 原始响应存储策略
- 错误码标准化
- 成本/用量统计

## 14. 搜索与外部调研

搜索做多 Provider 抽象。

默认第一版 Provider：

- Bing Web Search

后续可扩展：

- Tavily
- SerpAPI
- 自建搜索/抓取
- 企业内部知识库搜索

工作流默认策略：

- 竞品/客户调研：默认开启外部搜索。
- 线索跟进：用户可选开启。
- 销售邮件/私信生成：用户可选开启。
- 客服工单处理：默认关闭。
- 客户资料整理：默认关闭。
- 复盘与质检：默认关闭。

团队管理员可以全局关闭外部搜索。

所有外部搜索行为进入观测平台：

- provider
- query
- 来源数量
- 耗时
- 错误
- 是否命中管理员禁用

敏感 query 应按脱敏策略处理。

## 15. 扩展架构

产品必须优先注重架构设计和可扩展性。第一版不开放复杂配置给客户，但边界必须提前预留。

### 15.1 Workflow Registry

每个业务工作流作为独立模块注册：

- workflow type
- version
- input schema
- output schema
- writeback schema
- default agent plan
- quality scoring rules
- allowed tools
- observability tags

新增第 7、第 8 个工作流时，不应改主任务执行框架。

### 15.2 Model Provider Registry

每个模型服务商作为 adapter 注册：

- provider id
- auth schema
- model catalog
- capability metadata
- streaming support
- tool calling support
- vision support
- context limits
- retry policy
- error normalization

主执行层只调用统一接口，不直接依赖具体 provider SDK。

### 15.3 Tool/Plugin Registry

工具以 registry 方式接入：

- 搜索
- OCR
- 文档解析
- CRM
- 邮箱
- 企业微信
- 飞书
- 钉钉
- 知识库

每个工具声明：

- 输入 schema
- 输出 schema
- 权限要求
- 是否允许外部网络
- 是否可用于某工作流
- 是否需要管理员开启
- telemetry mapping

### 15.4 Integration Layer

外部系统连接器必须放在 integration layer，不污染核心工作流：

- CRM connector
- Email connector
- WeCom connector
- Feishu connector
- DingTalk connector
- Calendar connector

工作流只依赖抽象接口，例如 `createFollowUpActivity`、`syncLeadDraft`，不依赖具体 CRM SDK。

### 15.5 Observability Adapter

所有扩展点必须自动接入观测平台：

- workflow started/completed/failed
- activity started/completed/failed
- model call
- tool call
- file parse
- OCR
- search
- human intervention
- writeback confirmation
- quality score

### 15.6 分阶段开放

扩展能力按阶段开放：

1. MVP：只由我们通过代码扩展，保证稳定。
2. 第二阶段：团队管理员可配置模型、工具、工作流参数。
3. 第三阶段：开放第三方插件/连接器，并加入沙箱、审核和权限控制。

## 16. Temporal 工作流系统

### 16.1 选择

第一版使用 Temporal 作为专业队列/工作流系统。

部署策略：

- 本地 Docker Compose 运行 Temporal。
- 生产使用 Temporal Cloud。

### 16.2 映射

一个业务任务对应一个 Temporal Workflow。

Workflow 内部包含多个 Activity：

- 文件解析
- OCR
- 客户资料抽取
- 外部搜索
- 模型调用
- Agent 步骤
- 质量评分
- 生成结果
- 等待人工确认
- 写回草案生成
- 观测上报

### 16.3 能力要求

Temporal 需要支持：

- 重试
- 超时
- 取消
- 恢复
- 查询状态
- 暂停等待用户
- resume signal
- step rerun
- durable execution

### 16.4 用户交互

Next.js API 负责：

- 创建任务
- 查询任务状态
- 发起取消/暂停/继续
- 发送用户确认 signal
- 请求重跑某一步
- 读取事件流

Temporal Worker 负责实际执行。

## 17. Supabase 数据架构

### 17.1 Supabase 使用范围

Supabase 提供：

- Auth
- Postgres
- Storage

应用服务端负责：

- 模型调用
- Agent 编排
- 文件解析
- OCR
- 搜索
- Temporal workflow
- 观测上报

### 17.2 核心表建议

用户与团队：

- profiles
- teams
- team_members

模型配置：

- user_model_credentials
- user_model_preferences
- provider_connection_tests

客户/线索：

- leads
- lead_contacts
- lead_notes
- lead_files
- lead_writeback_history

任务：

- workflow_runs
- workflow_events
- workflow_artifacts
- workflow_visibility
- workflow_human_actions

文件：

- uploaded_files
- parsed_documents
- parse_jobs

用量：

- usage_events
- model_usage_events
- file_usage_events
- workflow_usage_rollups

通知：

- notifications

审计：

- audit_events

### 17.3 RLS 原则

Supabase RLS 必须按 team 和 visibility 控制：

- 用户只能看到自己所属团队的数据。
- 仅自己可见任务只有 owner 可读。
- 指定成员可见任务只有 owner 和被授权成员可读。
- 团队可见任务团队成员可读。
- 写回客户/线索需要校验团队权限。
- 模型 Key 只允许所有者管理，不允许团队成员读取。

## 18. 观测平台接入

### 18.1 租户映射

采用混合观测租户映射：

- 默认按环境建立观测 project，例如 dev/staging/prod。
- 每条 telemetry metadata 带 SaaS tenant_id、team_id、user_id、workflow_type、task_id。
- 企业大客户可独立观测 project/API key。

### 18.2 观测指标

全部纳入观测平台：

- 每个客户/团队的任务运行次数
- 每个工作流成功率/失败率
- 模型成本和 token 用量
- 工具调用失败率
- 文件解析失败率
- 平均任务耗时
- 分阶段耗时
- 用户确认写回率
- 用户编辑 AI 草稿比例
- 工作流结果质量评分
- API key 配置失败
- 模型连接失败
- 异常日志
- 敏感信息脱敏命中情况

### 18.3 Trace 结构建议

一个 workflow run 映射为一个 trace。

Span 建议：

- workflow root span
- file parse span
- OCR span
- search span
- agent step span
- model call span
- quality scoring span
- human wait span
- writeback span

Tool calls 建议记录：

- search query
- OCR request metadata
- parser type
- CRM connector
- export generator

敏感字段按脱敏策略处理。

### 18.4 用户端与观测端差异

用户端看到任务结果和必要进度。

观测平台看到：

- 内部错误
- provider 错误码
- retry
- timeout
- token
- latency
- quality score
- redaction hit
- tool failure
- workflow history

普通用户不进入观测平台，也不查看内部 trace。

## 19. 安全与合规

### 19.1 模型 Key

- 加密存储。
- 不回显。
- 支持轮换和撤销。
- 只记录 key_id。
- 观测平台不记录明文。

### 19.2 文件与客户资料

- 上传文件存 Supabase Storage。
- 文件访问受 RLS/签名 URL 控制。
- 解析中间产物按团队隔离。
- 敏感信息脱敏后进入观测平台。
- 用户确认后才写回客户档案。

### 19.3 外部搜索

- 团队管理员可禁用。
- 默认只在特定工作流开启。
- query 做敏感信息检查。
- 搜索结果保留来源和时间。

### 19.4 Agent 工具执行

MVP 不允许模型任意执行 shell 命令。

所有工具必须通过 Tool Registry 注册，并声明权限、输入 schema、输出 schema 和观测映射。

### 19.5 审计

记录：

- 登录
- 模型 Key 创建/测试/轮换/撤销
- 文件上传/解析
- 任务创建
- 人工介入
- 写回确认
- 可见性变更
- 管理员开关外部搜索

## 20. 本地与生产部署

### 20.1 本地开发

本地需要：

- `ai-agent-saas` Next.js app
- Supabase local 或远端开发项目
- Temporal Docker Compose
- 观测平台本地 API
- 观测平台 web console

注意：当前 `C:\Users\Administrator\Desktop\ai-agent-saas` 是 Junction，真实路径是 `D:\dev\10-active\ai-agent-saas`。Next 16 dev server 应从真实路径启动，避免路径拼接问题。

### 20.2 生产

生产建议：

- 用户端 Next.js 部署到 Vercel 或等价平台。
- Supabase 托管 Auth/Postgres/Storage。
- Temporal Cloud。
- 观测平台独立部署。
- 模型 provider keys 由用户自己配置。
- 观测平台 project 按环境拆分，企业大客户可独立 project。

## 21. 阶段计划

### 21.1 Phase 0：架构基础

- 明确 monorepo/多仓边界。
- 建立 Supabase schema 初版。
- 建立 Temporal worker 框架。
- 建立 provider registry。
- 建立 workflow registry。
- 建立 tool registry。
- 建立 observability adapter。
- 建立基本登录和团队。

### 21.2 Phase 1：核心数据与模型配置

- 邮箱 magic link 登录。
- 团队与成员。
- 用户模型 Key 加密存储。
- provider 原生连接测试。
- 用户默认模型和工作流默认模型。
- 客户/线索档案。
- 文件上传基础。

### 21.3 Phase 2：文件解析与客户资料整理

- CSV/Excel/TXT/Markdown 解析。
- PDF/Word 基础解析。
- 阿里云 OCR adapter。
- 解析预览。
- 客户资料整理工作流。
- 人工确认写回。

### 21.4 Phase 3：六个业务工作流

- 线索跟进。
- 客服工单处理。
- 销售邮件/私信生成。
- 客户资料整理。
- 复盘与质检。
- 竞品/客户调研。
- 每个工作流独立 input/output/writeback/scoring。

### 21.5 Phase 4：Human-in-the-loop 与站内通知

- 等待用户确认。
- 补充资料。
- 暂停/继续/取消。
- 重跑步骤。
- 站内通知。
- 工作流事件流。

### 21.6 Phase 5：观测与质量评分

- telemetry 全量接入观测平台。
- 规则评分。
- LLM Judge。
- 用户反馈。
- 用量统计。
- 内部 metrics dashboard 增强。

### 21.7 Phase 6：生产化加固

- RLS 审查。
- 密钥轮换。
- 审计日志。
- 错误处理。
- 限流。
- 任务超时策略。
- 数据保留策略。
- 导出文件安全。

### 21.8 Phase 7：外部集成

- CRM。
- 企业微信。
- 飞书。
- 钉钉。
- 邮箱。
- 日历。
- 知识库。

## 22. 风险与缓解

### 22.1 范围过大

六个工作流、文件全类型、Temporal、Supabase、模型多 Provider、完整 human-in-the-loop 都进入第一版，范围较大。

缓解：

- 先完成共享架构骨架。
- 每个工作流按垂直切片上线。
- 不做 CRM 和计费。
- 不开放第三方插件。

### 22.2 用户自带 Key 体验复杂

普通业务用户可能不熟悉模型 API Key。

缓解：

- 预置 Provider URL。
- 只让用户粘贴 Key。
- 提供图文指引。
- 提供测试连接。
- 显示最小权限建议。

### 22.3 文件解析质量不稳定

PDF、Word、图片 OCR 可能不稳定。

缓解：

- 默认解析预览。
- 字段置信度。
- 用户确认后再写回。
- 复杂文档走阿里云 OCR/文档智能。

### 22.4 Agent 输出污染客户数据

AI 可能错误抽取或建议错误。

缓解：

- 只生成写回草案。
- 必须人工确认。
- 记录写回历史。
- 支持撤销或版本对比。

### 22.5 观测数据泄露敏感信息

客户资料可能进入 trace。

缓解：

- observability adapter 默认脱敏。
- metadata 最小化。
- 不记录模型 Key。
- 对搜索 query、文件内容、模型 prompt 做敏感字段策略。

### 22.6 Temporal 引入复杂度

Temporal 能力强，但学习和部署成本高。

缓解：

- 本地 Docker Compose。
- 生产 Temporal Cloud。
- Workflow 设计保持清晰边界。
- Activity 保持幂等。
- Human-in-the-loop 通过 signal/query 统一处理。

## 23. 验收标准

设计落地后的 MVP 应满足：

- 用户可用邮箱 magic link 登录。
- 用户可加入团队。
- 用户可配置自己的模型 API Key 并测试连接。
- 用户可创建和管理客户/线索。
- 用户可上传 CSV/Excel/TXT/Markdown/PDF/Word/图片。
- 用户可预览文件解析结果并确认。
- 六个业务工作流均可运行。
- 每个工作流有独立输入、输出、写回草案和评分。
- 工作流支持 human-in-the-loop。
- 用户可暂停、继续、取消、重跑步骤。
- 用户可查看普通进度和高级协作流。
- 用户可复制、编辑、下载结果。
- 用户确认后才写回客户/线索。
- 用量统计可按用户、团队、工作流查看。
- 观测平台可看到 workflow trace、model call、tool call、file parse、OCR、search、quality score、error。
- 模型 Key 不明文展示，不进入观测平台。

## 24. 实施约束

- 不覆盖观测平台当前未提交改动。
- 用户端 SaaS 与观测平台保持产品边界。
- 先做架构骨架，再做六个 workflow 垂直切片。
- 每个扩展点必须有 registry/adapter 边界。
- 新增工作流、模型 Provider、工具、外部集成时，不应改核心执行框架。
- 测试覆盖按风险递增，优先覆盖密钥、权限、写回、文件解析、Temporal 状态和观测上报。

## 25. 需要用户评审的重点

请重点确认：

- 用户端 SaaS 与观测平台的边界是否正确。
- 六个工作流是否都按独立业务流程处理。
- 用户自带模型 Key 的模式是否符合商业预期。
- Supabase + Temporal Cloud 是否作为生产基础设施方向。
- Human-in-the-loop 是否确实要作为第一版核心能力。
- 文件全类型导入是否坚持放入 MVP。
- 所有扩展接口都提前预留，但第一版只内部代码扩展，这个阶段安排是否合适。
