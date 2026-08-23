"use client";

import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Bot,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  CircleDot,
  Clock3,
  FilePenLine,
  FileSearch,
  FlaskConical,
  FolderKanban,
  Gauge,
  GitBranch,
  Highlighter,
  Library,
  Link2,
  ListFilter,
  LoaderCircle,
  Menu,
  MessageSquareText,
  MoreHorizontal,
  PanelRightClose,
  PanelRightOpen,
  PenLine,
  Plus,
  Quote,
  RefreshCw,
  Save,
  Search,
  Send,
  Settings2,
  ShieldCheck,
  Sparkles,
  Tags,
  TextCursorInput,
  X,
} from "lucide-react";
import { FormEvent, useEffect, useMemo, useRef, useState } from "react";

import { api, ApiError, errorMessage } from "@/lib/api";
import {
  INITIAL_MESSAGES,
  INITIAL_SECTIONS,
  PREVIEW_PAPERS,
  REVIEW_FINDINGS,
  STAGES,
} from "@/lib/demo-data";
import type {
  BackendHealth,
  ConnectionState,
  ManuscriptResponse,
  ManuscriptSection,
  ReadingAnswer,
  ResearchMessage,
  ResearchRun,
  SeedPaper,
  StageId,
} from "@/lib/types";

const PROJECT_ID = "md-metal-ductile-damage-pilot";
const PROJECT_TITLE = "金属韧性损伤分子动力学机理分析";
const STORAGE_KEY = "autoresearch:ar006:manuscript-draft";

type Notice = { tone: "success" | "error" | "neutral"; text: string } | null;
type SaveState = "saved" | "saving" | "changed";

function nowTime() {
  return new Intl.DateTimeFormat("zh-CN", { hour: "2-digit", minute: "2-digit" }).format(
    new Date(),
  );
}

function shortId(value: string) {
  return value.length > 17 ? `${value.slice(0, 9)}…${value.slice(-5)}` : value;
}

function normalizeManuscript(manuscript: ManuscriptResponse): ManuscriptSection[] {
  return Object.entries(manuscript.sections).map(([key, body], index) => ({
    id: key,
    label: `${index + 1}. ${key}`,
    shortLabel: key,
    body,
    citations: manuscript.evidence_ids.length,
    gaps: manuscript.unresolved_gaps.length,
  }));
}

function connectionLabel(connection: ConnectionState, health: BackendHealth | null) {
  if (connection === "checking") return "正在检查 API";
  if (connection === "online") return `API ${health?.version ?? "已连接"}`;
  return "离线预览";
}

export function ResearchWorkbench() {
  const [activeStage, setActiveStage] = useState<StageId>("idea");
  const [connection, setConnection] = useState<ConnectionState>("checking");
  const [health, setHealth] = useState<BackendHealth | null>(null);
  const [messages, setMessages] = useState<ResearchMessage[]>(INITIAL_MESSAGES);
  const [ideaInput, setIdeaInput] = useState("");
  const [researchIdea, setResearchIdea] = useState(INITIAL_MESSAGES[0].body);
  const [papers, setPapers] = useState<SeedPaper[]>(PREVIEW_PAPERS);
  const [queuedPaperIds, setQueuedPaperIds] = useState<Set<string>>(new Set());
  const [paperQuery, setPaperQuery] = useState("");
  const [selectedPaperId, setSelectedPaperId] = useState(PREVIEW_PAPERS[0].paper_id);
  const [paperFilter, setPaperFilter] = useState<"all" | "queued" | "indexed">("all");
  const [showAddPaper, setShowAddPaper] = useState(false);
  const [newPaperTitle, setNewPaperTitle] = useState("");
  const [newPaperSource, setNewPaperSource] = useState("");
  const [readingQuestion, setReadingQuestion] = useState("");
  const [readingAnswers, setReadingAnswers] = useState<ReadingAnswer[]>([]);
  const [askingPaper, setAskingPaper] = useState(false);
  const [sections, setSections] = useState<ManuscriptSection[]>(INITIAL_SECTIONS);
  const [activeSectionId, setActiveSectionId] = useState(INITIAL_SECTIONS[0].id);
  const [saveState, setSaveState] = useState<SaveState>("saved");
  const [draftHydrated, setDraftHydrated] = useState(false);
  const [versionCount, setVersionCount] = useState(3);
  const [revisionInstruction, setRevisionInstruction] = useState("");
  const [revisionMode, setRevisionMode] = useState<"revise" | "polish">("revise");
  const [isRevising, setIsRevising] = useState(false);
  const [run, setRun] = useState<ResearchRun | null>(null);
  const [isStarting, setIsStarting] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);
  const [inspectorOpen, setInspectorOpen] = useState(true);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [mobileInspectorOpen, setMobileInspectorOpen] = useState(false);
  const noticeTimer = useRef<number | null>(null);

  const selectedPaper = papers.find((paper) => paper.paper_id === selectedPaperId) ?? papers[0];
  const activeSection =
    sections.find((section) => section.id === activeSectionId) ?? sections[0];
  const queuedPapers = papers.filter((paper) => queuedPaperIds.has(paper.paper_id));
  const eligibleSeedPapers = queuedPapers.filter((paper) => paper.evidenceGrade !== "E0");
  const filteredPapers = useMemo(() => {
    const query = paperQuery.trim().toLowerCase();
    return papers.filter((paper) => {
      const matchesQuery =
        !query ||
        paper.title.toLowerCase().includes(query) ||
        paper.topics.some((topic) => topic.toLowerCase().includes(query));
      const matchesFilter =
        paperFilter === "all" ||
        (paperFilter === "queued" && queuedPaperIds.has(paper.paper_id)) ||
        (paperFilter === "indexed" && paper.evidenceGrade !== "E0");
      return matchesQuery && matchesFilter;
    });
  }, [paperFilter, paperQuery, papers, queuedPaperIds]);

  const runEvidenceCount = run?.state.evidence_ids?.length ?? 0;
  const unresolvedGaps = sections.reduce((sum, section) => sum + section.gaps, 0);

  function showNotice(next: Exclude<Notice, null>) {
    setNotice(next);
    if (noticeTimer.current) window.clearTimeout(noticeTimer.current);
    noticeTimer.current = window.setTimeout(() => setNotice(null), 4200);
  }

  async function checkHealth() {
    try {
      const result = await api.health();
      setHealth(result);
      setConnection(result.ok ? "online" : "offline");
    } catch {
      setHealth(null);
      setConnection("offline");
    }
  }

  useEffect(() => {
    const healthTimer = window.setTimeout(() => void checkHealth(), 0);
    return () => {
      window.clearTimeout(healthTimer);
      if (noticeTimer.current) window.clearTimeout(noticeTimer.current);
    };
  }, []);

  useEffect(() => {
    const draftTimer = window.setTimeout(() => {
      try {
        const draft = window.localStorage.getItem(STORAGE_KEY);
        if (draft) {
          const parsed = JSON.parse(draft) as ManuscriptSection[];
          if (Array.isArray(parsed) && parsed.length) setSections(parsed);
        }
      } catch {
        // A malformed local draft is ignored; the checked-in preview remains available.
      } finally {
        setDraftHydrated(true);
      }
    }, 0);
    return () => window.clearTimeout(draftTimer);
  }, []);

  useEffect(() => {
    if (!draftHydrated) return;
    const timer = window.setTimeout(() => {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(sections));
      setSaveState("saved");
    }, 700);
    return () => window.clearTimeout(timer);
  }, [draftHydrated, sections]);

  function addIdeaMessage(event: FormEvent) {
    event.preventDefault();
    const body = ideaInput.trim();
    if (!body) return;
    setMessages((current) => [
      ...current,
      { id: `msg-${Date.now()}`, role: "researcher", author: "你", time: nowTime(), body },
      {
        id: `msg-system-${Date.now()}`,
        role: "system",
        author: "本地工作区",
        time: nowTime(),
        body: "这条补充已加入当前 idea 草稿。点击“启动研究链”后才会提交到受控工作流。",
      },
    ]);
    setResearchIdea((current) => `${current}\n${body}`);
    setIdeaInput("");
  }

  async function startResearch() {
    if (connection !== "online") {
      showNotice({ tone: "error", text: "API 未连接：请先启动 FastAPI，再提交研究任务。" });
      return;
    }
    setIsStarting(true);
    try {
      try {
        await api.createProject({ project_id: PROJECT_ID, title: PROJECT_TITLE, idea: researchIdea });
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 409)) throw error;
      }
      const nextRun = await api.startRun({
        project_id: PROJECT_ID,
        idea: researchIdea,
        seed_papers: eligibleSeedPapers,
      });
      setRun(nextRun);
      const existingIds = new Set(papers.map((paper) => paper.paper_id));
      const indexed = (nextRun.state.paper_ids ?? [])
        .filter((paperId) => !existingIds.has(paperId))
        .map<SeedPaper>((paperId) => ({
          paper_id: paperId,
          project_id: PROJECT_ID,
          title: `已入库题录 · ${shortId(paperId)}`,
          abstract: "题录已由 AutoResearch 写入 evidence store；当前 API 尚未提供题录列表读取，详细元数据保持未知。",
          authors: [],
          source: "AutoResearch evidence store",
          status: "indexed",
          evidenceGrade: "E1",
          topics: ["已入库", "元数据待读取"],
        }));
      if (indexed.length) {
        setPapers((current) => [...current, ...indexed]);
        setSelectedPaperId(indexed[0].paper_id);
      }
      if (nextRun.state.manuscript_id) {
        try {
          const manuscript = await api.getManuscript(nextRun.state.manuscript_id);
          setSections(normalizeManuscript(manuscript));
          setActiveSectionId(Object.keys(manuscript.sections)[0]);
        } catch {
          // The run result still remains valid even if the follow-up read fails.
        }
      }
      const isBlocked = nextRun.status === "blocked" || (nextRun.state.blockers?.length ?? 0) > 0;
      showNotice({
        tone: isBlocked ? "neutral" : "success",
        text: isBlocked ? "工作流已返回 blocked；阻塞原因已进入审核面板。" : "研究链已启动并返回运行记录。",
      });
    } catch (error) {
      showNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setIsStarting(false);
    }
  }

  function togglePaperQueue(paperId: string) {
    setQueuedPaperIds((current) => {
      const next = new Set(current);
      if (next.has(paperId)) next.delete(paperId);
      else next.add(paperId);
      return next;
    });
  }

  function addPaper(event: FormEvent) {
    event.preventDefault();
    if (!newPaperTitle.trim() || !newPaperSource.trim()) return;
    const paper: SeedPaper = {
      paper_id: `local-${Date.now()}`,
      project_id: PROJECT_ID,
      title: newPaperTitle.trim(),
      abstract: "用户录入的本地题录候选。正式作为证据前仍需后端核验来源与 locator。",
      authors: [],
      source: newPaperSource.trim(),
      status: "preview",
      evidenceGrade: "E0",
      topics: ["手工录入", "待核验"],
    };
    setPapers((current) => [paper, ...current]);
    setSelectedPaperId(paper.paper_id);
    setNewPaperTitle("");
    setNewPaperSource("");
    setShowAddPaper(false);
    showNotice({ tone: "neutral", text: "题录已加入本地候选，保持 E0，尚未写入证据库。" });
  }

  async function askSelectedPaper(event: FormEvent) {
    event.preventDefault();
    const question = readingQuestion.trim();
    if (!question || !selectedPaper) return;
    if (connection !== "online" || selectedPaper.evidenceGrade === "E0") {
      setReadingAnswers((current) => [
        ...current,
        {
          answer_id: `local-${Date.now()}`,
          paper_id: selectedPaper.paper_id,
          question,
          answer:
            selectedPaper.evidenceGrade === "E0"
              ? "问题未发送：这是一条 E0 预览题录，尚无可定位的论文证据。"
              : "问题未发送：AutoResearch API 当前不可达。",
          locators: [],
          evidence_ids: [],
          confidence: 0,
          unresolved: true,
        },
      ]);
      setReadingQuestion("");
      return;
    }
    setAskingPaper(true);
    try {
      const answer = await api.askPaper(selectedPaper.paper_id, question);
      setReadingAnswers((current) => [...current, answer]);
      setReadingQuestion("");
    } catch (error) {
      showNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setAskingPaper(false);
    }
  }

  function updateSection(body: string) {
    setSaveState("changed");
    setSections((current) =>
      current.map((section) => (section.id === activeSection.id ? { ...section, body } : section)),
    );
  }

  function createVersion() {
    window.localStorage.setItem(`${STORAGE_KEY}:v${versionCount + 1}`, JSON.stringify(sections));
    setVersionCount((current) => current + 1);
    showNotice({ tone: "success", text: "已创建浏览器本地版本快照；未写入服务端。" });
  }

  async function requestRevision() {
    const manuscriptId = run?.state.manuscript_id;
    if (!manuscriptId) {
      showNotice({ tone: "error", text: "当前没有服务端 manuscript ID，无法请求受控修订。" });
      return;
    }
    if (!revisionInstruction.trim()) {
      showNotice({ tone: "error", text: "请先填写修订要求。" });
      return;
    }
    setIsRevising(true);
    try {
      const manuscript = await api.reviseManuscript(
        manuscriptId,
        revisionInstruction.trim(),
        revisionMode,
      );
      setSections(normalizeManuscript(manuscript));
      setActiveSectionId(Object.keys(manuscript.sections)[0]);
      setRevisionInstruction("");
      setVersionCount((current) => current + 1);
      showNotice({ tone: "success", text: "已生成新稿件版本；release Gate 仍由后端决定。" });
    } catch (error) {
      showNotice({ tone: "error", text: errorMessage(error) });
    } finally {
      setIsRevising(false);
    }
  }

  function navigate(stage: StageId) {
    setActiveStage(stage);
    setMobileNavOpen(false);
  }

  return (
    <div className="app-shell">
      <aside className={`project-rail ${mobileNavOpen ? "project-rail--open" : ""}`}>
        <div className="brand-lockup">
          <div className="brand-mark" aria-hidden="true">
            <span>A</span>
            <i />
            <span>R</span>
          </div>
          <div>
            <strong>AutoResearch</strong>
            <small>Evidence workbench</small>
          </div>
          <button className="mobile-close icon-button" onClick={() => setMobileNavOpen(false)} aria-label="关闭导航">
            <X size={18} />
          </button>
        </div>

        <div className="workspace-switcher">
          <div className="workspace-avatar"><FlaskConical size={17} /></div>
          <div>
            <span>当前研究项目</span>
            <strong>金属韧性损伤</strong>
          </div>
          <ChevronDown size={15} />
        </div>

        <nav className="stage-nav" aria-label="研究阶段">
          <p className="nav-label">研究链</p>
          {STAGES.map((stage) => (
            <button
              key={stage.id}
              className={activeStage === stage.id ? "active" : ""}
              onClick={() => navigate(stage.id)}
              aria-current={activeStage === stage.id ? "page" : undefined}
            >
              <span className="stage-nav-index">{stage.index}</span>
              <span>
                <strong>{stage.label}</strong>
                <small>{stage.description}</small>
              </span>
              {stage.id === "review" && unresolvedGaps > 0 ? (
                <em>{unresolvedGaps}</em>
              ) : (
                <ChevronRight size={14} />
              )}
            </button>
          ))}
        </nav>

        <div className="rail-secondary">
          <button><FolderKanban size={16} /><span>项目文件</span></button>
          <button><GitBranch size={16} /><span>知识与证据</span></button>
          <button><Settings2 size={16} /><span>研究设置</span></button>
        </div>

        <div className="rail-status">
          <div className={`status-dot status-dot--${connection}`} />
          <div>
            <strong>{connectionLabel(connection, health)}</strong>
            <small>{connection === "offline" ? "预览数据不会提交" : "五 Agent 受控运行时"}</small>
          </div>
          <button className="icon-button" onClick={() => { setConnection("checking"); void checkHealth(); }} aria-label="重新检查 API">
            <RefreshCw size={14} className={connection === "checking" ? "spin" : ""} />
          </button>
        </div>
      </aside>

      <main className={`workbench ${inspectorOpen ? "workbench--inspector" : ""}`}>
        <header className="topbar">
          <button className="mobile-menu icon-button" onClick={() => setMobileNavOpen(true)} aria-label="打开导航">
            <Menu size={20} />
          </button>
          <div className="breadcrumb">
            <span>研究项目</span><ChevronRight size={13} /><strong>{PROJECT_TITLE}</strong>
          </div>
          <div className="topbar-actions">
            <div className="guarded-badge"><ShieldCheck size={14} /> 证据受控</div>
            <button className="icon-button" aria-label="更多操作"><MoreHorizontal size={18} /></button>
            <button
              className="icon-button inspector-toggle"
              onClick={() => setInspectorOpen((current) => !current)}
              aria-label={inspectorOpen ? "收起证据检查器" : "展开证据检查器"}
            >
              {inspectorOpen ? <PanelRightClose size={18} /> : <PanelRightOpen size={18} />}
            </button>
            <button className="avatar-button" aria-label="用户菜单">研</button>
          </div>
        </header>

        <EvidenceSpine activeStage={activeStage} run={run} onNavigate={navigate} />

        <div className="stage-workspace">
          {activeStage === "idea" && (
            <IdeaStudio
              messages={messages}
              input={ideaInput}
              onInput={setIdeaInput}
              onSubmit={addIdeaMessage}
              onStart={() => void startResearch()}
              starting={isStarting}
              run={run}
              connection={connection}
            />
          )}
          {activeStage === "library" && (
            <LibraryView
              papers={filteredPapers}
              total={papers.length}
              query={paperQuery}
              onQuery={setPaperQuery}
              filter={paperFilter}
              onFilter={setPaperFilter}
              queuedIds={queuedPaperIds}
              onToggleQueue={togglePaperQueue}
              selectedId={selectedPaperId}
              onSelect={setSelectedPaperId}
              onOpenAdd={() => setShowAddPaper(true)}
              eligibleCount={eligibleSeedPapers.length}
              onRead={() => setActiveStage("reader")}
            />
          )}
          {activeStage === "reader" && (
            <ReaderView
              papers={papers}
              selected={selectedPaper}
              onSelect={setSelectedPaperId}
              answers={readingAnswers.filter((answer) => answer.paper_id === selectedPaper?.paper_id)}
              question={readingQuestion}
              onQuestion={setReadingQuestion}
              onAsk={askSelectedPaper}
              asking={askingPaper}
              onWrite={() => setActiveStage("writer")}
            />
          )}
          {activeStage === "writer" && activeSection && (
            <WriterView
              sections={sections}
              active={activeSection}
              onSelect={setActiveSectionId}
              onChange={updateSection}
              saveState={saveState}
              versionCount={versionCount}
              onVersion={createVersion}
              revisionInstruction={revisionInstruction}
              onRevisionInstruction={setRevisionInstruction}
              revisionMode={revisionMode}
              onRevisionMode={setRevisionMode}
              onRequestRevision={() => void requestRevision()}
              revising={isRevising}
              hasServerManuscript={Boolean(run?.state.manuscript_id)}
            />
          )}
          {activeStage === "review" && (
            <ReviewView run={run} evidenceCount={runEvidenceCount} gapCount={unresolvedGaps} onRevise={() => setActiveStage("writer")} />
          )}
        </div>
      </main>

      {inspectorOpen && (
        <EvidenceInspector
          stage={activeStage}
          paper={selectedPaper}
          run={run}
          evidenceCount={runEvidenceCount}
          gapCount={unresolvedGaps}
          onClose={() => setInspectorOpen(false)}
          className="desktop-inspector"
        />
      )}

      <button className="mobile-evidence-button" onClick={() => setMobileInspectorOpen(true)}>
        <ShieldCheck size={16} /> 证据
        {unresolvedGaps > 0 && <span>{unresolvedGaps}</span>}
      </button>

      <nav className="mobile-stage-nav" aria-label="移动端研究阶段">
        {STAGES.map((stage) => (
          <button key={stage.id} className={activeStage === stage.id ? "active" : ""} onClick={() => navigate(stage.id)}>
            <StageIcon stage={stage.id} size={18} />
            <span>{stage.short}</span>
          </button>
        ))}
      </nav>

      {mobileInspectorOpen && (
        <div className="mobile-drawer-backdrop" onClick={() => setMobileInspectorOpen(false)}>
          <EvidenceInspector
            stage={activeStage}
            paper={selectedPaper}
            run={run}
            evidenceCount={runEvidenceCount}
            gapCount={unresolvedGaps}
            onClose={() => setMobileInspectorOpen(false)}
            className="mobile-inspector"
          />
        </div>
      )}

      {showAddPaper && (
        <div className="modal-backdrop" onClick={() => setShowAddPaper(false)}>
          <form className="paper-modal" onSubmit={addPaper} onClick={(event) => event.stopPropagation()}>
            <div className="modal-heading">
              <div><small>本地候选</small><h2>添加论文题录</h2></div>
              <button type="button" className="icon-button" onClick={() => setShowAddPaper(false)} aria-label="关闭"><X size={18} /></button>
            </div>
            <label>论文标题<input value={newPaperTitle} onChange={(event) => setNewPaperTitle(event.target.value)} placeholder="粘贴真实题录标题" autoFocus /></label>
            <label>来源或 DOI<input value={newPaperSource} onChange={(event) => setNewPaperSource(event.target.value)} placeholder="例如 DOI、OpenAlex URL 或用户授权来源" /></label>
            <div className="modal-boundary"><AlertCircle size={15} /><span>新题录先保存为 E0。本地录入不代表来源已核验或全文已授权。</span></div>
            <div className="modal-actions"><button type="button" className="button secondary" onClick={() => setShowAddPaper(false)}>取消</button><button className="button primary" type="submit">加入候选</button></div>
          </form>
        </div>
      )}

      {notice && <div className={`toast toast--${notice.tone}`} role="status">{notice.tone === "success" ? <CheckCircle2 size={17} /> : notice.tone === "error" ? <AlertCircle size={17} /> : <CircleDot size={17} />}<span>{notice.text}</span></div>}
    </div>
  );
}

function StageIcon({ stage, size = 16 }: { stage: StageId; size?: number }) {
  const props = { size, strokeWidth: 1.8 };
  if (stage === "idea") return <MessageSquareText {...props} />;
  if (stage === "library") return <Library {...props} />;
  if (stage === "reader") return <BookOpen {...props} />;
  if (stage === "writer") return <FilePenLine {...props} />;
  return <ShieldCheck {...props} />;
}

function EvidenceSpine({ activeStage, run, onNavigate }: { activeStage: StageId; run: ResearchRun | null; onNavigate: (stage: StageId) => void }) {
  const activeIndex = STAGES.findIndex((stage) => stage.id === activeStage);
  return (
    <section className="evidence-spine" aria-label="研究证据链">
      <div className="spine-title"><span>研究证据链</span><small>{run ? `RUN ${shortId(run.run_id)}` : "尚未启动 run"}</small></div>
      <div className="spine-track">
        <div className="spine-progress" style={{ width: `${Math.max(activeIndex, 0) * 25}%` }} />
        {STAGES.map((stage, index) => {
          const isActive = stage.id === activeStage;
          const isPast = index < activeIndex;
          const isBlocked = stage.id === "review" && Boolean(run?.state.blockers?.length);
          return (
            <button key={stage.id} className={`${isActive ? "active" : ""} ${isPast ? "past" : ""} ${isBlocked ? "blocked" : ""}`} onClick={() => onNavigate(stage.id)}>
              <span>{isPast ? <Check size={12} /> : isBlocked ? <AlertCircle size={12} /> : stage.index}</span>
              <strong>{stage.short}</strong>
            </button>
          );
        })}
      </div>
    </section>
  );
}

function IdeaStudio({ messages, input, onInput, onSubmit, onStart, starting, run, connection }: {
  messages: ResearchMessage[];
  input: string;
  onInput: (value: string) => void;
  onSubmit: (event: FormEvent) => void;
  onStart: () => void;
  starting: boolean;
  run: ResearchRun | null;
  connection: ConnectionState;
}) {
  return (
    <section className="idea-studio">
      <div className="stage-heading">
        <div><span className="eyebrow">Research intake</span><h1>把一个想法，变成可检验的问题</h1><p>先澄清未知项和停止条件，再把任务交给研究链。这里的对话不会自动成为证据。</p></div>
        <button className="button primary start-button" onClick={onStart} disabled={starting || connection !== "online"}>{starting ? <LoaderCircle size={16} className="spin" /> : <Sparkles size={16} />}启动研究链<ArrowRight size={15} /></button>
      </div>

      {run && <div className={`run-banner run-banner--${run.status}`}><div><Gauge size={17} /><span>运行 {shortId(run.run_id)}</span></div><strong>{run.status}</strong><small>{run.state.lifecycle_state ?? "状态未知"}</small></div>}

      <div className="conversation-ledger">
        <div className="conversation-date"><span>今天</span></div>
        {messages.map((message) => (
          <article key={message.id} className={`message message--${message.role}`}>
            <div className="message-avatar">{message.role === "researcher" ? "你" : message.role === "agent" ? <Bot size={17} /> : <Save size={15} />}</div>
            <div className="message-content"><header><strong>{message.author}</strong><time>{message.time}</time></header><p>{message.body}</p>{message.tags && <footer>{message.tags.map((tag) => <span key={tag}>{tag}</span>)}</footer>}</div>
          </article>
        ))}
      </div>

      <form className="idea-composer" onSubmit={onSubmit}>
        <textarea value={input} onChange={(event) => onInput(event.target.value)} placeholder="补充材料体系、目标期刊、时间范围或你不希望系统做的事…" aria-label="补充研究想法" />
        <div className="composer-footer"><span><TextCursorInput size={14} /> 本地 idea 草稿</span><button type="submit" disabled={!input.trim()}><Send size={16} />加入讨论</button></div>
      </form>
    </section>
  );
}

function LibraryView({ papers, total, query, onQuery, filter, onFilter, queuedIds, onToggleQueue, selectedId, onSelect, onOpenAdd, eligibleCount, onRead }: {
  papers: SeedPaper[];
  total: number;
  query: string;
  onQuery: (value: string) => void;
  filter: "all" | "queued" | "indexed";
  onFilter: (value: "all" | "queued" | "indexed") => void;
  queuedIds: Set<string>;
  onToggleQueue: (id: string) => void;
  selectedId: string;
  onSelect: (id: string) => void;
  onOpenAdd: () => void;
  eligibleCount: number;
  onRead: () => void;
}) {
  return (
    <section className="library-view">
      <div className="stage-heading compact"><div><span className="eyebrow">Literature desk</span><h1>论文搜集</h1><p>筛选题录、查看证据等级，并把可核验记录加入研究队列。</p></div><button className="button secondary" onClick={onOpenAdd}><Plus size={16} />添加题录</button></div>
      <div className="library-toolbar">
        <label className="search-field"><Search size={17} /><input value={query} onChange={(event) => onQuery(event.target.value)} placeholder="按标题、主题或方法筛选…" /></label>
        <div className="filter-tabs" aria-label="论文筛选">
          <button className={filter === "all" ? "active" : ""} onClick={() => onFilter("all")}>全部 <span>{total}</span></button>
          <button className={filter === "queued" ? "active" : ""} onClick={() => onFilter("queued")}>队列 <span>{queuedIds.size}</span></button>
          <button className={filter === "indexed" ? "active" : ""} onClick={() => onFilter("indexed")}>已入库</button>
        </div>
        <button className="icon-button filter-button" aria-label="高级筛选"><ListFilter size={17} /></button>
      </div>
      <div className="preview-boundary"><AlertCircle size={15} /><span>带“界面预览”的题录是 E0，仅用于验证前端交互；即使加入队列也不会提交给后端。当前有 {eligibleCount} 条可提交 seed paper。</span></div>
      {papers.length ? (
        <div className="paper-list">
          <div className="paper-list-head"><span>论文 / 来源</span><span>主题</span><span>证据</span><span>研究队列</span></div>
          {papers.map((paper) => (
            <article key={paper.paper_id} className={`paper-row ${selectedId === paper.paper_id ? "selected" : ""}`} onClick={() => onSelect(paper.paper_id)}>
              <div className="paper-title-cell"><span className="paper-kind"><FileSearch size={17} /></span><div><h3>{paper.title}</h3><p>{paper.authors.join("、") || "作者未知"} · {paper.year ?? "年份未知"} · {paper.source}</p></div></div>
              <div className="paper-topics">{paper.topics.slice(0, 2).map((topic) => <span key={topic}>{topic}</span>)}</div>
              <div><span className={`evidence-grade evidence-grade--${paper.evidenceGrade.toLowerCase()}`}>{paper.evidenceGrade}</span></div>
              <div className="queue-cell"><button className={queuedIds.has(paper.paper_id) ? "queued" : ""} onClick={(event) => { event.stopPropagation(); onToggleQueue(paper.paper_id); }}>{queuedIds.has(paper.paper_id) ? <><Check size={14} />已加入</> : <><Plus size={14} />加入</>}</button></div>
            </article>
          ))}
        </div>
      ) : (
        <div className="empty-state"><Search size={26} /><h3>没有符合条件的论文</h3><p>调整筛选词，或添加一条有来源的真实题录候选。</p><button className="button secondary" onClick={() => { onQuery(""); onFilter("all"); }}>清除筛选</button></div>
      )}
      <div className="stage-footer"><span>{queuedIds.size} 条在队列 · {eligibleCount} 条可提交</span><button className="button primary" onClick={onRead}>进入阅读台 <ArrowRight size={15} /></button></div>
    </section>
  );
}

function ReaderView({ papers, selected, onSelect, answers, question, onQuestion, onAsk, asking, onWrite }: {
  papers: SeedPaper[];
  selected: SeedPaper;
  onSelect: (id: string) => void;
  answers: ReadingAnswer[];
  question: string;
  onQuestion: (value: string) => void;
  onAsk: (event: FormEvent) => void;
  asking: boolean;
  onWrite: () => void;
}) {
  return (
    <section className="reader-view">
      <aside className="reader-library">
        <header><div><span className="eyebrow">Reading queue</span><h2>阅读队列</h2></div><span>{papers.length}</span></header>
        <label className="mini-search"><Search size={15} /><input placeholder="筛选当前队列" /></label>
        <div className="reader-paper-list">{papers.map((paper) => <button key={paper.paper_id} className={selected?.paper_id === paper.paper_id ? "active" : ""} onClick={() => onSelect(paper.paper_id)}><span className={`grade-dot grade-dot--${paper.evidenceGrade.toLowerCase()}`} /><span><strong>{paper.title.replace("检索候选｜", "")}</strong><small>{paper.source}</small></span></button>)}</div>
      </aside>
      <article className="reading-paper">
        <header className="reading-title"><div className="reading-meta"><span className={`evidence-grade evidence-grade--${selected.evidenceGrade.toLowerCase()}`}>{selected.evidenceGrade}</span><span>{selected.year ?? "年份未知"}</span><span>{selected.source}</span></div><h1>{selected.title}</h1><p>{selected.authors.join("、") || "作者信息未知"}</p></header>
        <div className="reading-tabs"><button className="active">精读</button><button>阅读卡</button><button>Claim map</button><button>笔记</button></div>
        <section className="paper-section"><span className="section-kicker">Abstract / status</span><p>{selected.abstract}</p></section>
        <section className="paper-section highlighted"><div className="highlight-rail"><Highlighter size={15} /></div><span className="section-kicker">证据边界</span><p>{selected.evidenceGrade === "E0" ? "当前记录没有来源 locator、全文 hash 或许可状态，不能从中提取科研主张。" : "题录已入 evidence store，但当前前端无法读取全文定位；问答服务会在材料不足时返回 unresolved。"}</p></section>
        <section className="reading-notes"><header><div><Quote size={16} /><strong>证据限定问答</strong></div><span>{answers.length} 条</span></header>{answers.map((answer) => <div key={answer.answer_id} className={`qa-answer ${answer.unresolved ? "unresolved" : ""}`}><strong>Q · {answer.question}</strong><p>{answer.answer}</p><footer>{answer.unresolved ? <span><AlertCircle size={13} /> unresolved</span> : <span><Link2 size={13} /> {answer.locators.join(" · ")}</span>}<em>{Math.round(answer.confidence * 100)}% confidence</em></footer></div>)}</section>
        <form className="reader-ask" onSubmit={onAsk}><input value={question} onChange={(event) => onQuestion(event.target.value)} placeholder="针对这篇论文提问；回答必须带 locator…" aria-label="针对论文提问" /><button type="submit" disabled={!question.trim() || asking}>{asking ? <LoaderCircle className="spin" size={17} /> : <Send size={17} />}</button></form>
        <div className="stage-footer in-paper"><span><BookOpen size={15} /> 阅读笔记不会自动成为稿件事实</span><button className="button primary" onClick={onWrite}>进入写作台 <ArrowRight size={15} /></button></div>
      </article>
    </section>
  );
}

function WriterView({ sections, active, onSelect, onChange, saveState, versionCount, onVersion, revisionInstruction, onRevisionInstruction, revisionMode, onRevisionMode, onRequestRevision, revising, hasServerManuscript }: {
  sections: ManuscriptSection[];
  active: ManuscriptSection;
  onSelect: (id: string) => void;
  onChange: (body: string) => void;
  saveState: SaveState;
  versionCount: number;
  onVersion: () => void;
  revisionInstruction: string;
  onRevisionInstruction: (value: string) => void;
  revisionMode: "revise" | "polish";
  onRevisionMode: (value: "revise" | "polish") => void;
  onRequestRevision: () => void;
  revising: boolean;
  hasServerManuscript: boolean;
}) {
  const characterCount = active.body.replace(/\s/g, "").length;
  return (
    <section className="writer-view">
      <aside className="outline-panel"><header><div><span className="eyebrow">Manuscript</span><h2>稿件结构</h2></div><button className="icon-button" aria-label="添加章节"><Plus size={16} /></button></header><div className="outline-list">{sections.map((section) => <button key={section.id} className={section.id === active.id ? "active" : ""} onClick={() => onSelect(section.id)}><span>{section.shortLabel}</span><small>{section.citations ? `${section.citations} 引用` : "无引用"}</small>{section.gaps > 0 && <em>{section.gaps}</em>}</button>)}</div><div className="outline-summary"><div><span>章节</span><strong>{sections.length}</strong></div><div><span>证据缺口</span><strong>{sections.reduce((sum, section) => sum + section.gaps, 0)}</strong></div></div></aside>
      <div className="editor-panel">
        <header className="editor-toolbar"><div className="editor-breadcrumb"><span>稿件 v{versionCount}</span><ChevronRight size={13} /><strong>{active.label}</strong></div><div className="editor-actions"><span className={`save-indicator save-indicator--${saveState}`}>{saveState === "saving" ? <LoaderCircle size={13} className="spin" /> : <Save size={13} />}{saveState === "saved" ? "已保存到浏览器" : saveState === "saving" ? "正在本地保存" : "有本地修改"}</span><button className="button secondary small" onClick={onVersion}><GitBranch size={14} />创建快照</button></div></header>
        <div className="editor-canvas"><div className="document-page"><input className="document-title" value={active.label} readOnly aria-label="章节标题" /><textarea className="document-body" value={active.body} onChange={(event) => onChange(event.target.value)} aria-label="论文正文编辑器" spellCheck="false" /><footer><span>{characterCount} 字</span><span>{active.citations} 条引用</span><span>{active.gaps} 个证据缺口</span></footer></div></div>
      </div>
      <aside className="revision-panel"><header><span className="eyebrow">Revision request</span><h2>实时修改</h2><p>本地直接编辑即时保存；受控修订会生成新稿件版本。</p></header><div className="revision-mode"><button className={revisionMode === "revise" ? "active" : ""} onClick={() => onRevisionMode("revise")}><PenLine size={15} />重写</button><button className={revisionMode === "polish" ? "active" : ""} onClick={() => onRevisionMode("polish")}><Sparkles size={15} />润色</button></div><label>修改要求<textarea value={revisionInstruction} onChange={(event) => onRevisionInstruction(event.target.value)} placeholder="例如：压缩摘要中重复的背景句，并保留证据边界…" /></label><div className={`server-revision-state ${hasServerManuscript ? "connected" : ""}`}>{hasServerManuscript ? <><CheckCircle2 size={14} />已绑定服务端稿件</> : <><AlertCircle size={14} />尚无服务端稿件 ID</>}</div><button className="button primary full" onClick={onRequestRevision} disabled={revising || !revisionInstruction.trim()}>{revising ? <LoaderCircle size={16} className="spin" /> : <Sparkles size={16} />}生成新版本</button><div className="revision-boundary"><ShieldCheck size={15} /><p>修订不会覆盖原稿，不会新增证据，且始终保持 <code>release_ready=false</code>，直到后端 Gate 放行。</p></div></aside>
    </section>
  );
}

function ReviewView({ run, evidenceCount, gapCount, onRevise }: { run: ResearchRun | null; evidenceCount: number; gapCount: number; onRevise: () => void }) {
  const blockers = run?.state.blockers ?? ["真实 MD 轨迹与来源 checksum 尚未提供", "许可全文与 claim locator 尚未导入"];
  return (
    <section className="review-view">
      <div className="stage-heading compact"><div><span className="eyebrow">Review & gates</span><h1>审核与定向修改</h1><p>每个问题都指向证据、回退目标和复验条件；界面不能直接改写 Gate。</p></div><button className="button primary" onClick={onRevise}><PenLine size={16} />返回稿件修改</button></div>
      <div className="review-overview"><div className="gate-card blocked"><span className="gate-seal"><ShieldCheck size={23} /></span><div><span>Manuscript release gate</span><h2>BLOCKED</h2><p>缺少真实结果与引用证据，不允许发布。</p></div></div><div className="review-stat"><span>有效证据</span><strong>{evidenceCount}</strong><small>来自当前 run</small></div><div className="review-stat"><span>未解缺口</span><strong>{gapCount}</strong><small>跨 {INITIAL_SECTIONS.length} 个章节</small></div><div className="review-stat"><span>审核问题</span><strong>{REVIEW_FINDINGS.length}</strong><small>1 阻断 · 2 主要</small></div></div>
      <div className="review-columns"><div className="findings-panel"><header><div><span className="eyebrow">Findings</span><h2>审核发现</h2></div><button className="icon-button"><ListFilter size={16} /></button></header>{REVIEW_FINDINGS.map((finding, index) => <article key={finding.id}><span className={`finding-level finding-level--${finding.level}`}>{finding.level}</span><div><h3>{finding.title}</h3><p>{finding.body}</p><footer><span>R{index + 1}</span><button>查看回退目标 <ArrowRight size={13} /></button></footer></div></article>)}</div><div className="blocker-panel"><header><span className="eyebrow">Deterministic blockers</span><h2>后端阻塞项</h2></header>{blockers.length ? blockers.map((blocker, index) => <div className="blocker-item" key={`${blocker}-${index}`}><span>{index + 1}</span><p>{blocker}</p></div>) : <div className="empty-compact"><CheckCircle2 size={20} /><span>当前 run 未返回 blocker</span></div>}<div className="audit-mini"><header><Clock3 size={15} /><strong>最近审计</strong></header><ol><li><span>稿件框架已生成</span><time>当前快照</time></li><li><span>synthetic 结果被 Gate 拦截</span><time>AR-005</time></li><li><span>等待真实 MD 证据</span><time>未解除</time></li></ol></div></div></div>
    </section>
  );
}

function EvidenceInspector({ stage, paper, run, evidenceCount, gapCount, onClose, className }: { stage: StageId; paper: SeedPaper; run: ResearchRun | null; evidenceCount: number; gapCount: number; onClose: () => void; className: string }) {
  return (
    <aside className={`evidence-inspector ${className}`} onClick={(event) => event.stopPropagation()}>
      <header><div><span className="eyebrow">Evidence inspector</span><h2>证据检查器</h2></div><button className="icon-button" onClick={onClose} aria-label="关闭证据检查器"><X size={17} /></button></header>
      <div className="inspector-scope"><span>当前上下文</span><strong>{STAGES.find((item) => item.id === stage)?.label}</strong><small>{run ? `Run ${shortId(run.run_id)}` : "界面预览 · 无活跃 run"}</small></div>
      <section className="inspector-section"><header><strong>Gate 状态</strong><span className="status-chip blocked">BLOCKED</span></header><div className="gate-detail"><ShieldCheck size={20} /><div><strong>结果证据不足</strong><p>真实 MD、来源校验和独立复验未完成。</p></div></div></section>
      <section className="inspector-section"><header><strong>覆盖概览</strong><span>{evidenceCount + gapCount} 项</span></header><div className="coverage-row"><span>已绑定证据</span><div><i style={{ width: `${Math.min(100, evidenceCount * 12)}%` }} /></div><strong>{evidenceCount}</strong></div><div className="coverage-row warning"><span>未解缺口</span><div><i style={{ width: `${Math.min(100, gapCount * 6)}%` }} /></div><strong>{gapCount}</strong></div></section>
      <section className="inspector-section"><header><strong>当前论文</strong><span className={`evidence-grade evidence-grade--${paper.evidenceGrade.toLowerCase()}`}>{paper.evidenceGrade}</span></header><div className="inspector-paper"><FileSearch size={17} /><div><strong>{paper.title.replace("检索候选｜", "")}</strong><p>{paper.source}</p></div></div>{paper.evidenceGrade === "E0" && <div className="inline-warning"><AlertCircle size={14} />预览题录不能支持 claim</div>}</section>
      <section className="inspector-section"><header><strong>运行边界</strong></header><ul className="boundary-list"><li><CheckCircle2 size={14} />五 Agent 身份固定</li><li><CheckCircle2 size={14} />Gate 由后端确定</li><li><AlertCircle size={14} />未验证真实论文结论</li><li><AlertCircle size={14} />未允许外部发布</li></ul></section>
      <button className="inspector-action"><Link2 size={15} />查看完整证据链 <ArrowRight size={14} /></button>
    </aside>
  );
}
