"use client";

import { AlertTriangle, Check, FileUp, Play, RotateCcw, Save, Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { FormEvent, ReactNode, useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import type {
  Brief, Capability, Evidence, IdeaMessage, Paper, ProjectFile, ReadingCard,
  ResearchContextMemory, Review, Run, ScientificReviewArtifact,
  ScientificReviewRun, Synthesis, VersionedArtifact, WorkspaceId,
} from "@/lib/types";

type Shared = {
  projectId: string; capabilities: Capability[]; revision: number; onChanged: () => Promise<void>;
};

function useLoad<T>(loader: () => Promise<T>, revision: number, initial: T) {
  const [data, setData] = useState<T>(initial);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    try { setData(await loader()); setError(""); } catch (cause) { setError(errorMessage(cause)); }
  }, [loader]);
  useEffect(() => { queueMicrotask(() => void load()); }, [load, revision]);
  return { data, error, load };
}

function WorkspaceHeader({ number, eyebrow, title, children }: { number: string; eyebrow: string; title: string; children: ReactNode }) {
  return <header className="workspace-heading"><span className="index-number">{number}</span><div><p className="eyebrow">{eyebrow}</p><h2>{title}</h2><p>{children}</p></div></header>;
}

function Notice({ text }: { text: string }) { return text ? <div className="notice danger" role="alert">{text}</div> : null; }

function capability(caps: Capability[], name: string) { return caps.find((item) => item.capability === name); }

export function WorkspacePanel(props: Shared & { workspace: WorkspaceId; runs: Run[] }) {
  const shared = { projectId: props.projectId, capabilities: props.capabilities, revision: props.revision, onChanged: props.onChanged };
  switch (props.workspace) {
    case "idea": return <IdeaWorkspace {...shared} />;
    case "literature": return <LiteratureWorkspace {...shared} />;
    case "reading": return <ReadingWorkspace {...shared} />;
    case "synthesis": return <SynthesisWorkspace {...shared} />;
    case "report": return <ReportWorkspace {...shared} />;
    case "manuscript": return <ManuscriptWorkspace {...shared} />;
    case "review": return <ReviewWorkspace {...shared} />;
    case "files": return <FilesWorkspace {...shared} />;
    case "knowledge": return <KnowledgeWorkspace {...shared} />;
    case "settings": return <SettingsWorkspace {...shared} />;
    default: return <OverviewWorkspace {...shared} runs={props.runs} />;
  }
}

function OverviewWorkspace({ projectId, runs, revision, onChanged }: Shared & { runs: Run[] }) {
  const papers = useLoad(useCallback(() => api.papers(projectId), [projectId]), revision, [] as Paper[]);
  const evidence = useLoad(useCallback(() => api.evidence(projectId), [projectId]), revision, [] as Evidence[]);
  const reports = useLoad(useCallback(() => api.reports(projectId), [projectId]), revision, [] as VersionedArtifact[]);
  const [busy, setBusy] = useState(""); const [error, setError] = useState("");
  async function act(run: Run, action: "resume" | "cancel") {
    setBusy(run.run_id); setError("");
    try { await (action === "resume" ? api.resumeRun(run.run_id) : api.cancelRun(run.run_id)); await onChanged(); }
    catch (cause) { setError(errorMessage(cause)); } finally { setBusy(""); }
  }
  return <div className="workspace"><WorkspaceHeader number="00" eyebrow="PROJECT CONTROL" title="项目总览">运行状态、证据规模与可恢复阻塞都来自后端记录。</WorkspaceHeader>
    <div className="metric-grid"><div><strong>{papers.data.length}</strong><span>论文记录</span></div><div><strong>{evidence.data.length}</strong><span>证据条目</span></div><div><strong>{reports.data.length}</strong><span>报告版本</span></div><div><strong>{runs.length}</strong><span>运行记录</span></div></div>
    <Notice text={error || papers.error || evidence.error || reports.error} />
    <section className="ledger-panel"><h3>运行台账</h3>{runs.length === 0 ? <p className="muted">还没有长任务。</p> : runs.slice().reverse().map((run) => <article className="run-row" key={run.run_id}><div><code>{run.task_type}</code><strong>{run.status}</strong><p>{run.blocker || run.result_ref || "等待结果"}</p></div><div className="row-actions">
      <button className="button small" type="button" onClick={() => void act(run, "resume")} disabled={busy === run.run_id || !["blocked", "failed", "canceled"].includes(run.status)} title="仅 blocked、failed 或 canceled 运行可恢复"><RotateCcw size={14} />恢复</button>
      <button className="button small ghost" type="button" onClick={() => void act(run, "cancel")} disabled={busy === run.run_id || ["completed", "canceled"].includes(run.status)} title="已完成或已取消的运行不能再次取消">取消</button>
    </div></article>)}</section>
  </div>;
}

function IdeaWorkspace({ projectId, capabilities, revision, onChanged }: Shared) {
  const messages = useLoad(useCallback(() => api.ideaMessages(projectId), [projectId]), revision, [] as IdeaMessage[]);
  const briefs = useLoad(useCallback(() => api.briefs(projectId), [projectId]), revision, [] as Brief[]);
  const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  const llm = capability(capabilities, "llm"); const canReply = Boolean(llm?.configured);
  async function message(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const form = event.currentTarget; const data = new FormData(form);
    const reply = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "reply";
    setBusy(true); setError(""); try { await api.addIdeaMessage(projectId, String(data.get("content")), reply); form.reset(); await messages.load(); await onChanged(); }
    catch (cause) { setError(errorMessage(cause)); await messages.load(); } finally { setBusy(false); }
  }
  async function brief(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const form = event.currentTarget; const data = new FormData(form);
    setBusy(true); setError(""); try { await api.createBrief(projectId, { research_question: data.get("question"), scope: data.get("scope"), audience: data.get("audience") || "researcher", non_goals: [], constraints: [], stop_conditions: String(data.get("stop") || "").split("\n").filter(Boolean), confirmed: true }); form.reset(); await briefs.load(); }
    catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); }
  }
  return <div className="workspace"><WorkspaceHeader number="01" eyebrow="IDEA WORKSHOP" title="把想法收敛为可确认的 Brief">对话与 Brief 分开保存；没有模型时仍可记录你的想法与人工 Brief。</WorkspaceHeader><Notice text={error || messages.error || briefs.error} />
    <div className="two-column"><section className="ledger-panel"><h3>Idea 交流</h3><div className="dialogue-log">{messages.data.length === 0 && <p className="muted">没有静态示例。写下第一个研究想法。</p>}{messages.data.map((item) => <article className={`message ${item.role}`} key={item.message_id}><span>{item.role === "user" ? "研究者" : "研究助理"}</span><p>{item.content}</p></article>)}</div>
      <form className="inline-form" onSubmit={(event) => void message(event)}><textarea name="content" rows={4} required placeholder="描述问题、已知边界或需要澄清的判断……" /><div className="split-actions"><button className="button ghost" type="submit" name="action" value="save" disabled={busy}>仅保存</button><button className="button primary" type="submit" name="action" value="reply" disabled={busy || !canReply} title={canReply ? "保存并请求结构化回复" : llm?.reason || "未配置模型"}>{busy ? "处理中…" : "保存并交流"}</button></div></form></section>
      <section className="ledger-panel"><h3>Research Brief</h3>{briefs.data.map((item) => <article className="record" key={item.brief_id}><span>V{item.version} · {item.status}</span><h4>{item.research_question}</h4><p>{item.scope}</p></article>)}
        <form className="stack-form" onSubmit={(event) => void brief(event)}><label>研究问题<input name="question" required /></label><label>范围<textarea name="scope" rows={4} required /></label><label>目标读者<input name="audience" /></label><label>停止条件（每行一条）<textarea name="stop" rows={3} /></label><button className="button primary" type="submit" disabled={busy}><Check size={15} />确认新版本</button></form></section></div>
  </div>;
}

function LiteratureWorkspace({ projectId, capabilities, revision, onChanged }: Shared) {
  const papers = useLoad(useCallback(() => api.papers(projectId), [projectId]), revision, [] as Paper[]);
  const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  const network = capability(capabilities, "network_search"); const canSearch = Boolean(network?.configured);
  async function importPaper(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const form = event.currentTarget; const data = new FormData(form); setBusy(true); setError("");
    try { await api.importPaper(projectId, { title: data.get("title"), abstract: data.get("abstract"), doi: data.get("doi") || null, url: data.get("url") || null, authors: [], source: "user_import", license: data.get("license") || "metadata_only" }); form.reset(); await papers.load(); await onChanged(); }
    catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); }
  }
  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const data = new FormData(event.currentTarget); setBusy(true); setError("");
    try { await api.search(projectId, String(data.get("queries")).split("\n").filter(Boolean)); await papers.load(); await onChanged(); }
    catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); }
  }
  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const form = event.currentTarget; const data = new FormData(form); const file = data.get("file");
    if (!(file instanceof File) || file.size === 0) return; setBusy(true); setError("");
    try { await api.upload(projectId, file, String(data.get("license") || "user_authorized"), String(data.get("paper") || "")); form.reset(); await papers.load(); await onChanged(); }
    catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); }
  }
  return <div className="workspace"><WorkspaceHeader number="02" eyebrow="LITERATURE INTAKE" title="搜集、筛选与导入真实论文">检索不可用时不会伪造结果；元数据与授权文件导入始终独立可用。</WorkspaceHeader><Notice text={error || papers.error} />
    <div className="three-column"><form className="ledger-panel stack-form" onSubmit={(event) => void search(event)}><h3>网络检索</h3><label>检索式（每行一条）<textarea name="queries" rows={6} required /></label><button className="button primary" type="submit" disabled={busy || !canSearch} title={canSearch ? "执行真实连接器检索" : network?.reason || "网络检索未启用"}><Search size={15} />开始检索</button></form>
      <form className="ledger-panel stack-form" onSubmit={(event) => void importPaper(event)}><h3>导入元数据</h3><label>标题<input name="title" required /></label><label>摘要<textarea name="abstract" rows={3} /></label><label>DOI<input name="doi" /></label><label>来源 URL<input name="url" type="url" /></label><label>许可状态<select name="license"><option value="metadata_only">仅元数据</option><option value="open_access">开放获取</option><option value="user_authorized">用户授权</option></select></label><button className="button primary" type="submit" disabled={busy}>保存论文记录</button></form>
      <form className="ledger-panel stack-form" onSubmit={(event) => void upload(event)}><h3>绑定开放全文</h3><label>论文记录<select name="paper" required><option value="">选择要绑定的论文</option>{papers.data.map((paper) => <option key={paper.paper_id} value={paper.paper_id}>{paper.title}</option>)}</select></label><label>PDF / TXT / MD<input name="file" type="file" accept=".pdf,.txt,.md" required /></label><label>许可状态<select name="license"><option value="open_access">开放获取</option><option value="user_authorized">用户授权</option></select></label><button className="button primary" type="submit" disabled={busy || papers.data.length === 0} title={papers.data.length === 0 ? "请先保存论文元数据" : "解析正文并绑定到所选 PaperRecord"}><FileUp size={15} />解析并绑定全文</button></form></div>
    <section className="ledger-panel"><h3>论文台账 · {papers.data.length}</h3><div className="record-list">{papers.data.map((paper) => <article className="record" key={paper.paper_id}><div className="row-meta"><span>{paper.source}</span><span>{paper.license || "license unknown"}</span><span>{paper.document_status === "parsed" ? `全文已解析${paper.full_text_page_count ? ` · ${paper.full_text_page_count} 页` : ""}` : "仅元数据/摘要"}</span></div><h4>{paper.title}</h4><p>{paper.abstract || "仅保存了书目信息"}</p><code>{paper.doi || paper.url || paper.paper_id}</code></article>)}</div></section>
  </div>;
}

function ReadingWorkspace({ projectId, capabilities, revision, onChanged }: Shared) {
  const papers = useLoad(useCallback(() => api.papers(projectId), [projectId]), revision, [] as Paper[]);
  const cards = useLoad(useCallback(() => api.readingCards(projectId), [projectId]), revision, [] as ReadingCard[]);
  const [error, setError] = useState(""); const [busy, setBusy] = useState(false); const canGenerate = Boolean(capability(capabilities, "llm")?.configured);
  async function create(event: FormEvent<HTMLFormElement>) { event.preventDefault(); const data = new FormData(event.currentTarget); setBusy(true); setError(""); try { await api.createReadingCard(projectId, String(data.get("paper")), String(data.get("question"))); await cards.load(); await onChanged(); } catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); } }
  return <div className="workspace"><WorkspaceHeader number="03" eyebrow="SOURCE READING" title="从原文定位到 ReadingCard">阅读结论必须保留论文 ID、locator 和证据条目。</WorkspaceHeader><Notice text={error || papers.error || cards.error} />
    <form className="action-band" onSubmit={(event) => void create(event)}><label>论文<select name="paper" required><option value="">选择论文</option>{papers.data.map((paper) => <option key={paper.paper_id} value={paper.paper_id}>{paper.title}</option>)}</select></label><label>阅读问题<input name="question" required placeholder="这篇论文如何测量主要结局？" /></label><button className="button primary" type="submit" disabled={busy || !canGenerate || papers.data.length === 0} title={!canGenerate ? "模型未配置，不能生成阅读卡" : papers.data.length === 0 ? "请先导入论文" : "生成来源约束阅读卡"}><Play size={15} />生成阅读卡</button></form>
    <div className="record-list">{cards.data.map((card) => <article className="record evidence-card" key={card.card_id || card.reading_card_id}><span>Paper · {card.paper_id}</span><h4>{card.research_question}</h4><p><b>方法：</b>{card.method || "unknown"}</p><p><b>场景：</b>{card.data_or_setting || card.setting || "unknown"}</p>{card.findings?.map((item) => <p key={item}>• {item}</p>)}{card.locators?.length ? <p><b>原文定位：</b>{card.locators.join("、")}</p> : null}<div className="evidence-links">{card.evidence_ids?.map((id) => <a href={`#${id}`} key={id}>{id}</a>)}</div></article>)}</div>
  </div>;
}

function SynthesisWorkspace({ projectId, capabilities, revision, onChanged }: Shared) {
  const cards = useLoad(useCallback(() => api.readingCards(projectId), [projectId]), revision, [] as ReadingCard[]);
  const syntheses = useLoad(useCallback(() => api.syntheses(projectId), [projectId]), revision, [] as Synthesis[]);
  const [selected, setSelected] = useState<string[]>([]); const [error, setError] = useState(""); const [busy, setBusy] = useState(false); const canGenerate = Boolean(capability(capabilities, "llm")?.configured);
  async function create(event: FormEvent<HTMLFormElement>) { event.preventDefault(); const data = new FormData(event.currentTarget); setBusy(true); setError(""); try { await api.createSynthesis(projectId, String(data.get("title")), selected); await syntheses.load(); await onChanged(); } catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); } }
  return <div className="workspace"><WorkspaceHeader number="04" eyebrow="CLAIM ASSEMBLY" title="综合主题、冲突与研究空白">跨论文结论少于两个独立来源时会保留单来源标记。</WorkspaceHeader><Notice text={error || cards.error || syntheses.error} />
    <form className="action-band" onSubmit={(event) => void create(event)}><label>综合标题<input name="title" defaultValue="项目文献综合" required /></label><fieldset><legend>选择阅读卡</legend>{cards.data.map((card) => { const id = card.card_id || card.reading_card_id || ""; return <label className="check-row" key={id}><input type="checkbox" checked={selected.includes(id)} onChange={(event) => setSelected((value) => event.target.checked ? [...value, id] : value.filter((item) => item !== id))} />{card.research_question}</label>; })}</fieldset><button className="button primary" type="submit" disabled={busy || !canGenerate || selected.length === 0} title={!canGenerate ? "模型未配置" : selected.length === 0 ? "至少选择一张阅读卡" : "生成证据约束综合"}>生成综合</button></form>
    {syntheses.data.map((item) => <section className="ledger-panel" key={item.synthesis_id}><div className="section-heading"><h3>{item.title}</h3><code>{item.synthesis_id}</code></div><div className="claim-grid">{item.claims.map((claim) => <article className={`claim ${claim.single_source ? "single" : "multi"}`} key={claim.claim_id}><span>{claim.single_source ? "单来源判断" : `${claim.paper_ids.length} 个来源`}</span><p>{claim.text}</p><code>{claim.claim_id}</code></article>)}</div>{item.conflicts.length > 0 && <div className="notice warning"><AlertTriangle size={15} />冲突：{item.conflicts.join("；")}</div>}</section>)}
  </div>;
}

function ReportWorkspace({ projectId, capabilities, revision, onChanged }: Shared) {
  const syntheses = useLoad(useCallback(() => api.syntheses(projectId), [projectId]), revision, [] as Synthesis[]);
  const reports = useLoad(useCallback(() => api.reports(projectId), [projectId]), revision, [] as VersionedArtifact[]);
  const [error, setError] = useState(""); const [busy, setBusy] = useState(false); const canGenerate = Boolean(capability(capabilities, "llm")?.configured);
  async function create(event: FormEvent<HTMLFormElement>) { event.preventDefault(); const data = new FormData(event.currentTarget); setBusy(true); setError(""); try { await api.createReport(projectId, String(data.get("synthesis")), String(data.get("title"))); await reports.load(); await onChanged(); } catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); } }
  async function approve(item: VersionedArtifact, approved: boolean) { if (!item.report_id) return; setBusy(true); setError(""); try { await api.approveReport(item.report_id, approved, approved ? "人工确认报告可升级" : "退回修改"); await reports.load(); } catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); } }
  return <div className="workspace"><WorkspaceHeader number="05" eyebrow="RESEARCH REPORT" title="先形成可审阅的证据报告">报告通过人工确认后，论文写作 Gate 才会打开。</WorkspaceHeader><Notice text={error || syntheses.error || reports.error} />
    <form className="action-band" onSubmit={(event) => void create(event)}><label>综合版本<select name="synthesis" required><option value="">选择综合</option>{syntheses.data.map((item) => <option key={item.synthesis_id} value={item.synthesis_id}>{item.title}</option>)}</select></label><label>报告标题<input name="title" defaultValue="研究综合报告" required /></label><button className="button primary" type="submit" disabled={busy || !canGenerate || syntheses.data.length === 0} title={!canGenerate ? "模型未配置" : syntheses.data.length === 0 ? "请先生成综合" : "生成报告"}>生成报告</button></form>
    {reports.data.slice().reverse().map((item) => <article className="artifact" key={item.report_id}><div className="artifact-head"><div><span>REPORT V{item.version} · {item.status}</span><h3>{item.title}</h3></div><div className="row-actions"><button className="button small primary" type="button" disabled={busy || item.status === "accepted"} onClick={() => void approve(item, true)}>确认通过</button><button className="button small ghost" type="button" disabled={busy} onClick={() => void approve(item, false)}>退回</button></div></div>{Object.entries(item.sections).map(([key, value]) => <section key={key}><h4>{key.replaceAll("_", " ")}</h4><p>{value}</p></section>)}<div className="evidence-links">{item.claim_ids.map((id) => <a href={`/projects/${projectId}/knowledge?q=${id}`} key={id}>{id}</a>)}</div></article>)}
  </div>;
}

function ManuscriptWorkspace({ projectId, capabilities, revision, onChanged }: Shared) {
  const reports = useLoad(useCallback(() => api.reports(projectId), [projectId]), revision, [] as VersionedArtifact[]);
  const manuscripts = useLoad(useCallback(() => api.manuscripts(projectId), [projectId]), revision, [] as VersionedArtifact[]);
  const [selectedId, setSelectedId] = useState(""); const [error, setError] = useState(""); const [busy, setBusy] = useState(false); const canGenerate = Boolean(capability(capabilities, "llm")?.configured);
  async function create(event: FormEvent<HTMLFormElement>) { event.preventDefault(); const data = new FormData(event.currentTarget); setBusy(true); setError(""); try { await api.createManuscript(projectId, String(data.get("report")), String(data.get("venue"))); await manuscripts.load(); await onChanged(); } catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); } }
  const accepted = reports.data.filter((item) => item.status === "accepted");
  const selected = manuscripts.data.find((item) => item.manuscript_id === selectedId) ?? manuscripts.data.at(-1);
  return <div className="workspace"><WorkspaceHeader number="06" eyebrow="SCIENTIFIC WRITING" title="证据约束综述与版本化写作">任意主题直接建立项目情境并由 Writer 生成；工作记忆只服务当前任务，不是领域包或流程控制器。</WorkspaceHeader><Notice text={error || reports.error || manuscripts.error} />
    <ScientificReviewStudio projectId={projectId} capabilities={capabilities} revision={revision} onChanged={onChanged} />
    <div className="section-divider"><span>REPORT TO MANUSCRIPT</span><h3>从已确认研究报告升级为版本化论文稿</h3><p>这条原有链路继续保留，编辑只产生新版本，原稿与 claim 绑定不会被覆盖。</p></div>
    <form className="action-band" onSubmit={(event) => void create(event)}><label>已确认报告<select name="report" required><option value="">选择报告</option>{accepted.map((item) => <option key={item.report_id} value={item.report_id}>{item.title} · V{item.version}</option>)}</select></label><label>目标期刊<input name="venue" placeholder="Nature Communications" required /></label><button className="button primary" type="submit" disabled={busy || !canGenerate || accepted.length === 0} title={!canGenerate ? "模型未配置" : accepted.length === 0 ? "没有已确认报告" : "升级为论文稿"}>生成论文稿</button></form>
    {selected && <ManuscriptEditor key={selected.manuscript_id} item={selected} versions={manuscripts.data} busy={busy} onSelect={setSelectedId} onError={setError} onBusy={setBusy} onSaved={manuscripts.load} />}
  </div>;
}

function artifactJson<T>(artifact?: ScientificReviewArtifact): T | null {
  if (!artifact) return null;
  try { return JSON.parse(artifact.content) as T; } catch { return null; }
}

function ScientificReviewStudio({ projectId, capabilities, revision, onChanged }: Shared) {
  const reviews = useLoad(useCallback(() => api.scientificReviews(projectId), [projectId]), revision, [] as ScientificReviewRun[]);
  const [selectedId, setSelectedId] = useState("");
  const [artifacts, setArtifacts] = useState<Record<string, ScientificReviewArtifact>>({});
  const [busy, setBusy] = useState(false); const [error, setError] = useState("");
  const reviewCapability = capability(capabilities, "scientific_review");
  const canGenerate = reviewCapability ? reviewCapability.configured : Boolean(capability(capabilities, "llm")?.configured);
  const selected = reviews.data.find((item) => item.review_run_id === selectedId);

  const loadArtifacts = useCallback(async (run?: ScientificReviewRun) => {
    if (!run) { setArtifacts({}); return; }
    const keys = ["context_memory", "manuscript", "quality", "comparison"].filter((key) => run.artifacts[key]);
    const loaded = await Promise.all(keys.map(async (key) => [key, await api.scientificReviewArtifact(projectId, run.review_run_id, key)] as const));
    setArtifacts(Object.fromEntries(loaded));
  }, [projectId]);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const form = event.currentTarget; const data = new FormData(form);
    setBusy(true); setError(""); setArtifacts({});
    try {
      const run = await api.createScientificReview(projectId, {
        topic: String(data.get("topic")), objective: String(data.get("objective")),
        language: String(data.get("language")), audience: String(data.get("audience")),
        writing_constraints: String(data.get("constraints") || "").split("\n").map((item) => item.trim()).filter(Boolean),
        mode: String(data.get("mode")) as "context_only" | "generate_only" | "generate_and_compare" | "compare_only",
        corpus_relative_path: String(data.get("corpus")), baseline_relative_path: String(data.get("baseline")),
      });
      await reviews.load(); setSelectedId(run.review_run_id); await loadArtifacts(run); await onChanged();
      if (run.status === "failed") setError(run.error_message || "综述运行失败，请检查运行回执。");
    } catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); }
  }

  const context = artifactJson<ResearchContextMemory>(artifacts.context_memory);
  const grounding = (selected?.quality.grounding ?? {}) as Record<string, unknown>;
  const manuscriptQuality = (selected?.quality.manuscript ?? {}) as Record<string, unknown>;
  const metrics = (manuscriptQuality.metrics ?? {}) as Record<string, unknown>;
  const contextCoverage = manuscriptQuality.concept_coverage_ratio;
  return <section className="review-studio" aria-label="Scientific review 写作台">
    <div className="studio-heading"><div><p className="eyebrow">WRITER AGENT / CONTEXTUAL MEMORY</p><h3>任意主题科学综述</h3></div><span className={`status-pill ${canGenerate ? "active" : ""}`}>{canGenerate ? "configured" : "disabled"}</span></div>
    <Notice text={error || reviews.error} />
    {busy && <div className="notice warning" role="status"><Play size={15} />Writer 正在建立情境、生成正文并执行来源门禁。此请求可能需要数分钟，请勿重复提交。</div>}
    <form className="review-form" onSubmit={(event) => void create(event)}>
      <label className="span-2">研究主题<input name="topic" required minLength={3} placeholder="输入任意研究主题；无需选择领域包" /></label>
      <label className="span-2">写作目标<textarea name="objective" rows={2} defaultValue="形成基于指定证据语料的学术综述" required /></label>
      <label>语言<select name="language" defaultValue="zh-CN"><option value="zh-CN">中文</option><option value="en">English</option></select></label>
      <label>目标读者<input name="audience" defaultValue="相关领域科研读者" required /></label>
      <label>运行方式<select name="mode" defaultValue="generate_only"><option value="generate_only">生成综述（推荐）</option><option value="context_only">只建立工作记忆</option><option value="generate_and_compare">生成并与基准比较</option><option value="compare_only">仅比较现有稿件</option></select></label>
      <label className="span-2">写作约束<textarea name="constraints" rows={3} placeholder={'每行一条，例如：正文控制在 3000–4200 个非空白字符\n以机制关系为主，避免逐篇罗列'} /></label>
      <details className="advanced-fields span-2"><summary>项目内语料与基准路径</summary><div><label>证据语料<input name="corpus" defaultValue="02_literature/REVIEW_CORPUS.json" required /></label><label>比较基准<input name="baseline" defaultValue="05_writing/MANUSCRIPT_REVIEW.md" required /></label></div></details>
      <button className="button primary span-2" type="submit" disabled={busy || !canGenerate} title={!canGenerate ? "受管模型或 scientific-review 服务未配置" : "调用正式 Writer Agent 综述工作流"}>{busy ? "正在运行…" : "启动证据约束综述"}</button>
    </form>
    <div className="review-layout">
      <aside className="review-runs"><div className="section-heading"><h3>运行历史</h3><span>{reviews.data.length}</span></div>{reviews.data.length === 0 && <p className="muted">尚无 scientific-review 运行。</p>}{reviews.data.slice().reverse().map((run) => <button type="button" className={`review-run ${selected?.review_run_id === run.review_run_id ? "active" : ""}`} key={run.review_run_id} onClick={() => { setSelectedId(run.review_run_id); setArtifacts({}); setError(""); void loadArtifacts(run).catch((cause) => setError(errorMessage(cause))); }}><span>{run.status} · {run.mode}</span><strong>{run.topic || run.review_run_id}</strong><small>{run.model.model ? String(run.model.model) : "等待模型回执"}</small></button>)}</aside>
      <div className="review-detail">{!selected ? <div className="empty-review"><FileUp size={24} /><p>建立语料后即可从任意主题开始。</p></div> : <>
        <div className="run-summary"><div><span>STATUS</span><strong>{selected.status}</strong></div><div><span>SOURCES</span><strong>{String(grounding.distinct_sources ?? "—")}</strong></div><div><span>CITATIONS</span><strong>{String(grounding.citation_occurrences ?? metrics.citation_occurrences ?? "—")}</strong></div><div><span>CHARACTERS</span><strong>{String(metrics.content_characters ?? grounding.content_characters ?? "—")}</strong></div></div>
        {selected.error_message && <div className="notice danger">{selected.error_type}: {selected.error_message}</div>}
        {context && <section className="context-memory"><div className="section-heading"><h3>当前工作记忆</h3><span>不控制流程</span></div><h4>中心问题</h4><p>{context.central_question}</p><h4>工作论点</h4><p>{context.working_thesis}</p><h4>关键概念</h4><div className="concept-list">{context.concepts.map((item) => <span key={item.name}>{item.name}<small>{item.source_ids.join(" · ")}</small></span>)}</div><div className="context-grid"><div><h4>比较轴</h4><ul>{context.comparison_axes.map((item) => <li key={item}>{item}</li>)}</ul></div><div><h4>文章结构</h4><ol>{context.section_headings.map((item) => <li key={item}>{item}</li>)}</ol></div></div><h4>证据边界</h4><p>{context.evidence_boundary}</p></section>}
        {selected.quality.manuscript != null && <section className="quality-panel"><div className="section-heading"><h3>确定性质检</h3><span>{String(grounding.status ?? manuscriptQuality.status ?? "unknown")}</span></div><div className="quality-grid"><span>未知来源 <strong>{Array.isArray(grounding.unknown_source_ids) ? grounding.unknown_source_ids.length : "—"}</strong></span><span>语料外数字 <strong>{Array.isArray(grounding.outside_corpus_numbers) ? grounding.outside_corpus_numbers.length : "—"}</strong></span><span>占位符 <strong>{Array.isArray(grounding.placeholders) ? grounding.placeholders.length : "—"}</strong></span><span>过程泄漏 <strong>{Array.isArray(grounding.process_leaks) ? grounding.process_leaks.length : "—"}</strong></span></div><p className="diagnostic-note">情境术语精确覆盖率 {typeof contextCoverage === "number" ? `${Math.round(contextCoverage * 100)}%` : "—"}，仅作为诊断信号；稿件是否通过仍由来源、数字、占位符和过程泄漏等 grounding Gate 决定。</p></section>}
        {artifacts.manuscript && <article className="manuscript-preview"><div className="artifact-head"><div><span>SCIENTIFIC REVIEW</span><h3>{selected.topic || "生成稿件"}</h3></div><code>{artifacts.manuscript.relative_path}</code></div><pre>{artifacts.manuscript.content}</pre></article>}
        {artifacts.comparison && <article className="manuscript-preview"><div className="artifact-head"><div><span>BLIND COMPARISON</span><h3>与指定基准的质量比较</h3></div></div><pre>{artifacts.comparison.content}</pre></article>}
      </>}</div>
    </div>
  </section>;
}

function ManuscriptEditor({ item, versions, busy, onSelect, onError, onBusy, onSaved }: { item: VersionedArtifact; versions: VersionedArtifact[]; busy: boolean; onSelect: (id: string) => void; onError: (text: string) => void; onBusy: (value: boolean) => void; onSaved: () => Promise<void> }) {
  const [sections, setSections] = useState(item.sections); const [title, setTitle] = useState(item.title);
  async function save(event: FormEvent<HTMLFormElement>) { event.preventDefault(); if (!item.manuscript_id) return; const data = new FormData(event.currentTarget); onBusy(true); onError(""); try { await api.reviseManuscript(item.manuscript_id, title, sections, String(data.get("note"))); await onSaved(); } catch (cause) { onError(errorMessage(cause)); } finally { onBusy(false); } }
  return <form className="artifact editor" onSubmit={(event) => void save(event)}><div className="artifact-head"><div><span>MANUSCRIPT V{item.version} · {item.status}</span><input className="title-input" value={title} onChange={(event) => setTitle(event.target.value)} aria-label="稿件标题" /></div><select value={item.manuscript_id} onChange={(event) => onSelect(event.target.value)} aria-label="稿件版本">{versions.map((version) => <option key={version.manuscript_id} value={version.manuscript_id}>V{version.version}</option>)}</select></div>{Object.entries(sections).map(([key, value]) => <label className="section-editor" key={key}>{key}<textarea rows={Math.max(5, Math.ceil(value.length / 100))} value={value} onChange={(event) => setSections((items) => ({ ...items, [key]: event.target.value }))} /></label>)}<label>版本说明<input name="note" required placeholder="说明本次修改目标" /></label><button className="button primary" type="submit" disabled={busy || Object.keys(sections).length < 3}><Save size={15} />保存为新版本</button></form>;
}

function ReviewWorkspace({ projectId, revision, onChanged }: Shared) {
  const reports = useLoad(useCallback(() => api.reports(projectId), [projectId]), revision, [] as VersionedArtifact[]);
  const manuscripts = useLoad(useCallback(() => api.manuscripts(projectId), [projectId]), revision, [] as VersionedArtifact[]);
  const reviews = useLoad(useCallback(() => api.reviews(projectId), [projectId]), revision, [] as Review[]);
  const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  async function create(event: FormEvent<HTMLFormElement>) { event.preventDefault(); const data = new FormData(event.currentTarget); const raw = String(data.get("target")); const [type, id] = raw.split(":", 2); setBusy(true); setError(""); try { await api.createReview(projectId, type, id); await reviews.load(); await onChanged(); } catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); } }
  async function resolve(review: Review, findingId: string) { setBusy(true); setError(""); try { await api.resolveFinding(review.review_id, findingId, "resolved", "本地用户确认已处理"); await reviews.load(); } catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); } }
  async function finalize(review: Review) { if (review.target_type !== "manuscript") return; setBusy(true); setError(""); try { await api.approveManuscript(review.target_id, true, "人工确认审核通过版本为项目定稿"); await manuscripts.load(); await onChanged(); } catch (cause) { setError(errorMessage(cause)); } finally { setBusy(false); } }
  const targets = [...reports.data.map((item) => ({ type: "report", id: item.report_id, label: `报告 V${item.version}` })), ...manuscripts.data.map((item) => ({ type: "manuscript", id: item.manuscript_id, label: `稿件 V${item.version}` }))].filter((item) => item.id);
  return <div className="workspace"><WorkspaceHeader number="07" eyebrow="REVIEW LOOP" title="逐条 finding 与复审闭环">审核结论保存目标版本、回滚位置和处理状态。</WorkspaceHeader><Notice text={error || reports.error || manuscripts.error || reviews.error} />
    <form className="action-band" onSubmit={(event) => void create(event)}><label>审核目标<select name="target" required><option value="">选择版本</option>{targets.map((item) => <option key={`${item.type}:${item.id}`} value={`${item.type}:${item.id}`}>{item.label}</option>)}</select></label><button className="button primary" type="submit" disabled={busy || targets.length === 0}>执行确定性审核</button></form>
    {reviews.data.slice().reverse().map((review) => { const manuscript = manuscripts.data.find((item) => item.manuscript_id === review.target_id); return <article className="ledger-panel" key={review.review_id}><div className="section-heading"><h3>{review.target_type} · {review.verdict}</h3><code>{review.target_id}</code></div>{review.findings.length === 0 ? <div className="notice success"><Check size={15} />结构和 claim 绑定检查通过</div> : review.findings.map((finding) => <div className="finding" key={finding.finding_id}><div><span>{finding.severity} / {finding.category} / {finding.status}</span><p>{finding.message}</p></div><button className="button small" type="button" disabled={busy || finding.status === "resolved"} onClick={() => void resolve(review, finding.finding_id)}>标记已处理</button></div>)}{review.target_type === "manuscript" && review.verdict === "pass" && <button className="button primary" type="button" disabled={busy || manuscript?.status === "accepted"} onClick={() => void finalize(review)}>{manuscript?.status === "accepted" ? "已确认定稿" : "确认定稿"}</button>}</article>; })}
  </div>;
}

function FilesWorkspace({ projectId, revision }: Shared) {
  const files = useLoad(useCallback(() => api.files(projectId), [projectId]), revision, [] as ProjectFile[]);
  return <div className="workspace"><WorkspaceHeader number="08" eyebrow="PROJECT FILES" title="安全项目文件浏览">只显示当前项目根目录内的文件；导入动作在论文搜集工作区完成。</WorkspaceHeader><Notice text={files.error} /><section className="ledger-panel"><div className="file-table"><div className="table-head"><span>路径</span><span>大小</span><span>校验/状态</span></div>{files.data.map((file) => <div className="table-row" key={file.relative_path}><code>{file.relative_path}</code><span>{file.size ? `${Math.ceil(file.size / 1024)} KB` : "—"}</span><span>{file.checksum?.slice(0, 18) || file.license || "local"}</span></div>)}</div>{files.data.length === 0 && <p className="muted">项目目录中还没有可显示文件。</p>}</section></div>;
}

function KnowledgeWorkspace({ projectId, revision }: Shared) {
  const evidence = useLoad(useCallback(() => api.evidence(projectId), [projectId]), revision, [] as Evidence[]);
  const [hits, setHits] = useState<Array<{ kind: string; record_id: string; title: string; snippet: string }>>([]); const [error, setError] = useState("");
  async function search(event: FormEvent<HTMLFormElement>) { event.preventDefault(); const data = new FormData(event.currentTarget); try { setHits(await api.knowledge(projectId, String(data.get("q")))); setError(""); } catch (cause) { setError(errorMessage(cause)); } }
  return <div className="workspace"><WorkspaceHeader number="09" eyebrow="KNOWLEDGE & EVIDENCE" title="检索项目知识与证据回链">命中来自已持久化的阅读卡、综合、报告和稿件。</WorkspaceHeader><Notice text={error || evidence.error} /><form className="search-band" onSubmit={(event) => void search(event)}><input name="q" required placeholder="搜索术语、claim ID 或研究问题" /><button className="button primary" type="submit"><Search size={15} />搜索</button></form><div className="two-column"><section className="ledger-panel"><h3>知识命中</h3>{hits.map((hit) => <article className="record" key={`${hit.kind}:${hit.record_id}`}><span>{hit.kind}</span><h4>{hit.title}</h4><p>{hit.snippet}</p></article>)}</section><section className="ledger-panel"><h3>证据台账 · {evidence.data.length}</h3>{evidence.data.map((item) => <article className="record" id={item.evidence_id} key={item.evidence_id}><span>{item.grade} · {item.locator || "no locator"}</span><h4>{item.title}</h4><p>{item.claim}</p><code>{item.evidence_id}</code></article>)}</section></div></div>;
}

function SettingsWorkspace({ projectId, capabilities }: Shared) {
  const router = useRouter();
  const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  async function archive() { setBusy(true); setError(""); try { await api.updateProject(projectId, { status: "archived" }); router.push("/projects"); } catch (cause) { setError(errorMessage(cause)); setBusy(false); } }
  return <div className="workspace"><WorkspaceHeader number="10" eyebrow="CAPABILITY DIAGNOSTICS" title="设置、降级与健康说明">configured 不是 live；系统只报告当前能证明的能力状态。</WorkspaceHeader><Notice text={error} /><div className="capability-grid">{capabilities.map((item) => <article className={`capability-card ${item.state}`} key={item.capability}><span>{item.state}</span><h3>{item.capability}</h3><p>{item.reason}</p>{item.resolution && <small>{item.resolution}</small>}</article>)}</div><section className="danger-zone"><h3>项目生命周期</h3><p>归档不会删除本地文件、版本、证据或运行记录。</p><button className="button danger" type="button" disabled={busy} onClick={() => void archive()}>{busy ? "归档中…" : "归档项目"}</button></section></div>;
}
