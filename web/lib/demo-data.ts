import type { ManuscriptSection, ResearchMessage, SeedPaper, StageId } from "@/lib/types";

export const STAGES: Array<{
  id: StageId;
  index: string;
  label: string;
  short: string;
  description: string;
}> = [
  { id: "idea", index: "01", label: "Idea 交流", short: "Idea", description: "澄清问题与可证伪假设" },
  { id: "library", index: "02", label: "论文搜集", short: "搜集", description: "检索、筛选与题录队列" },
  { id: "reader", index: "03", label: "论文阅读", short: "阅读", description: "定位证据与跨文献笔记" },
  { id: "writer", index: "04", label: "论文写作", short: "写作", description: "章节草稿与实时修改" },
  { id: "review", index: "05", label: "审核修改", short: "审核", description: "Gate、缺口与定向打回" },
];

export const INITIAL_MESSAGES: ResearchMessage[] = [
  {
    id: "msg-1",
    role: "researcher",
    author: "你",
    time: "09:18",
    body: "我想研究金属韧性损伤过程中，位错活动、空洞演化和承载失稳之间的时间顺序。",
  },
  {
    id: "msg-2",
    role: "agent",
    author: "研究总控",
    time: "09:19",
    body: "这个问题可以被收敛为一条可证伪事件链：位错密度显著变化、空洞体积分数持续上升、应力峰值与承载下降。当前还缺材料体系、晶向、势函数、应变率窗口和多 seed 复验边界。",
    tags: ["5 个未知项", "3 个候选事件", "需真实 MD"],
  },
  {
    id: "msg-3",
    role: "agent",
    author: "研究总控",
    time: "09:20",
    body: "建议先建立检索问题和结果落位表，再锁定模拟协议。synthetic fixture 只能验证分析链路，不能支持材料机理结论。",
    tags: ["证据边界已声明"],
  },
];

export const PREVIEW_PAPERS: SeedPaper[] = [
  {
    paper_id: "preview-dislocation-void",
    project_id: "md-metal-ductile-damage-pilot",
    title: "检索候选｜位错活动与空洞形核的时序关联",
    abstract: "界面预览记录，用于演示筛选、阅读和证据状态；不是已检索论文摘要，连接外部论文源后应由真实题录替换。",
    authors: ["待检索"],
    year: 2025,
    source: "界面预览 · 待外部检索",
    status: "preview",
    evidenceGrade: "E0",
    topics: ["位错", "空洞形核", "事件顺序"],
  },
  {
    paper_id: "preview-strain-rate",
    project_id: "md-metal-ductile-damage-pilot",
    title: "检索候选｜应变率与温度对金属损伤演化的影响",
    abstract: "界面预览记录，用于验证检索过滤与 seed paper 队列；尚无 DOI、全文许可或真实来源定位。",
    authors: ["待检索"],
    year: 2024,
    source: "界面预览 · 待外部检索",
    status: "preview",
    evidenceGrade: "E0",
    topics: ["应变率", "温度", "分子动力学"],
  },
  {
    paper_id: "preview-potential",
    project_id: "md-metal-ductile-damage-pilot",
    title: "检索候选｜势函数选择对缺陷演化预测的敏感性",
    abstract: "界面预览记录。正式入库前必须核验来源、版本、许可和方法适用边界。",
    authors: ["待检索"],
    year: 2023,
    source: "界面预览 · 待外部检索",
    status: "preview",
    evidenceGrade: "E0",
    topics: ["势函数", "敏感性", "可复现性"],
  },
  {
    paper_id: "preview-event-definition",
    project_id: "md-metal-ductile-damage-pilot",
    title: "检索候选｜原子尺度损伤事件的识别与统计",
    abstract: "界面预览记录，用来展示证据定位、问题陪读和跨文献综合入口，不承载科研事实。",
    authors: ["待检索"],
    year: 2022,
    source: "界面预览 · 待外部检索",
    status: "preview",
    evidenceGrade: "E0",
    topics: ["事件定义", "统计", "证据定位"],
  },
];

export const INITIAL_SECTIONS: ManuscriptSection[] = [
  {
    id: "abstract",
    label: "摘要",
    shortLabel: "摘要",
    body: "金属韧性损伤涉及位错活动、空洞形核与长大、晶格无序扩展以及承载能力下降等相互耦合的过程。本文拟建立一套可复验的分子动力学事件轴分析框架，将应力—应变响应与原子尺度缺陷指标置于统一的时间坐标中。当前已经验证的是输入校验、RunManifest、artifact lineage 和确定性后处理软件链路；真实材料体系、轨迹数据与独立复验尚未完成，因此本文不将界面预览或 synthetic fixture 写成材料机理结论。",
    citations: 0,
    gaps: 2,
  },
  {
    id: "introduction",
    label: "1. 引言",
    shortLabel: "引言",
    body: "仅凭宏观应力—应变曲线难以区分屈服、缺陷积累、空洞演化和最终失稳之间的先后关系。分子动力学模拟能够同时输出载荷响应与原子构型，为事件级关联分析提供基础，但不同研究对事件定义、时间窗口与重复性要求并不一致。本研究以可追溯证据链为约束，提出先登记模拟边界，再定义事件，最后比较多 seed 与对照组的分析流程。",
    citations: 0,
    gaps: 1,
  },
  {
    id: "related-work",
    label: "2. 相关工作",
    shortLabel: "相关工作",
    body: "相关研究可按空洞演化、位错机制、晶格无序表征和加载条件敏感性四条线索组织。正式稿需为每条论证补充许可明确的全文定位、适用材料边界和相互冲突的结果；当前阶段仅保留检索结构，不生成不存在的引用。",
    citations: 0,
    gaps: 4,
  },
  {
    id: "method",
    label: "3. 方法",
    shortLabel: "方法",
    body: "分析输入包括材料标识、温度、应变率、加载模式、数据分类以及至少五个连续观测点。每个运行记录输入 checksum、环境、参数、seed、执行状态、输出 hash 和 lineage。事件检测围绕峰值应力、持续承载下降、位错密度变化、空洞体积分数增长与晶格无序指标展开。未知参数保持未定义，不由模型补齐。",
    citations: 0,
    gaps: 2,
  },
  {
    id: "results",
    label: "4. 结果组织",
    shortLabel: "结果",
    body: "结果部分将按“宏观曲线—缺陷事件—空间构型—对照与复验”的顺序落位。当前可陈述的结果仅限软件链路：确定性后处理能够从受控结构化观测中生成指标 JSON，并保留输入、运行和输出校验信息。由于尚无真实 MD 轨迹和独立复验，本节不报告材料数值，也不判断普适事件顺序。",
    citations: 0,
    gaps: 3,
  },
  {
    id: "discussion",
    label: "5. 讨论与局限",
    shortLabel: "讨论",
    body: "候选事件链只有在材料、晶向、势函数、尺寸、温度、应变率和 seed 变化下保持稳定，才具备更强解释力。即使观察到时间相关，也不能自动推出因果关系。后续需要通过对照组、参数敏感性与独立复验区分稳健规律和特定配置下的偶然顺序。",
    citations: 0,
    gaps: 2,
  },
];

export const REVIEW_FINDINGS = [
  { id: "f-1", level: "阻断", title: "真实 MD 结果缺失", body: "结果 Gate 保持关闭；synthetic fixture 不能支持材料机理结论。" },
  { id: "f-2", level: "主要", title: "引用覆盖为 0", body: "相关工作与方法声明尚未绑定许可全文 locator。" },
  { id: "f-3", level: "主要", title: "模拟协议未锁定", body: "材料、晶向、势函数、尺寸和应变率窗口仍是未知项。" },
  { id: "f-4", level: "建议", title: "补充事件稳健性设计", body: "建议预注册窗口敏感性和多 seed 重复性判据。" },
];
