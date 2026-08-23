"use client";

import {
  Archive, BookOpen, Brain, ChevronRight, FilePenLine, Files, FlaskConical,
  FolderSearch, Gauge, GitCompareArrows, Home, Library, MessageSquareText,
  RefreshCw, Search, Settings2, ShieldCheck,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { WorkspacePanel } from "@/components/workspace-panel";
import { api, errorMessage } from "@/lib/api";
import type { Capability, Project, Run, WorkspaceId } from "@/lib/types";

const navigation: Array<{ id: WorkspaceId; label: string; icon: typeof Home }> = [
  { id: "overview", label: "项目总览", icon: Home },
  { id: "idea", label: "Idea 工作坊", icon: MessageSquareText },
  { id: "literature", label: "论文搜集", icon: Library },
  { id: "reading", label: "论文阅读", icon: BookOpen },
  { id: "synthesis", label: "综合与知识", icon: Brain },
  { id: "report", label: "研究报告", icon: FolderSearch },
  { id: "manuscript", label: "论文写作", icon: FilePenLine },
  { id: "review", label: "审核修改", icon: GitCompareArrows },
  { id: "files", label: "项目文件", icon: Files },
  { id: "knowledge", label: "知识与证据", icon: Search },
  { id: "settings", label: "设置与诊断", icon: Settings2 },
];

const trace: Array<{ id: WorkspaceId; label: string }> = [
  { id: "idea", label: "Brief" }, { id: "literature", label: "Sources" },
  { id: "reading", label: "Cards" }, { id: "synthesis", label: "Claims" },
  { id: "report", label: "Report" }, { id: "manuscript", label: "Draft" },
  { id: "review", label: "Review" },
];

export function ProjectShell({ projectId, workspace }: { projectId: string; workspace: WorkspaceId }) {
  const [project, setProject] = useState<Project | null>(null);
  const [capabilities, setCapabilities] = useState<Capability[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);

  const refresh = useCallback(async () => {
    setError("");
    try {
      const [projectValue, capabilityValues, runValues] = await Promise.all([
        api.project(projectId), api.capabilities(), api.runs(projectId),
      ]);
      setProject(projectValue); setCapabilities(capabilityValues); setRuns(runValues);
      setRevision((value) => value + 1);
    } catch (cause) { setError(errorMessage(cause)); }
  }, [projectId]);

  useEffect(() => { queueMicrotask(() => void refresh()); }, [refresh]);

  const retried = new Set(runs.filter((run) => run.status === "completed").map((run) => run.retry_of));
  const blocked = [...runs].reverse().find(
    (run) => ["blocked", "failed"].includes(run.status) && !retried.has(run.run_id),
  );

  return <main className="app-shell">
    <aside className="sidebar">
      <Link className="brand" href="/projects"><span><FlaskConical size={19} /></span><div><b>AutoResearch</b><small>evidence workbench</small></div></Link>
      <nav aria-label="项目工作区">{navigation.map(({ id, label, icon: Icon }) => (
        <Link key={id} className={`nav-item ${workspace === id ? "active" : ""}`} href={`/projects/${projectId}/${id}`}>
          <Icon size={16} /><span>{label}</span>{workspace === id && <ChevronRight size={14} />}
        </Link>
      ))}</nav>
      <div className="sidebar-foot"><Link href={`/projects/${projectId}/settings`}><Gauge size={15} />能力诊断</Link><Link href="/projects"><Archive size={15} />所有项目</Link></div>
    </aside>
    <section className="project-main">
      <header className="project-header">
        <div><p className="eyebrow">PROJECT / {projectId}</p><h1>{project?.title ?? "读取项目…"}</h1></div>
        <div className="header-actions"><span className={`status-pill ${project?.status ?? "loading"}`}>{project?.status ?? "loading"}</span>
          <button className="icon-button" type="button" onClick={() => void refresh()} title="刷新项目数据"><RefreshCw size={16} /></button></div>
      </header>
      <div className="evidence-trace" aria-label="可点击证据轨迹">
        <ShieldCheck size={16} /><span className="trace-title">EVIDENCE TRACE</span>
        {trace.map((item, index) => <span className="trace-step" key={item.id}>
          {index > 0 && <ChevronRight size={12} />}
          <Link className={workspace === item.id ? "active" : ""} href={`/projects/${projectId}/${item.id}`}>{item.label}</Link>
        </span>)}
      </div>
      {blocked && <div className="blocker-bar"><div><strong>{blocked.task_type} 已阻塞</strong><span>{blocked.blocker || "运行未通过质量门"}</span></div>
        <Link className="button small" href={`/projects/${projectId}/overview`}>进入审核面板</Link></div>}
      {error && <div className="notice danger" role="alert">{error}</div>}
      <WorkspacePanel projectId={projectId} workspace={workspace} capabilities={capabilities} runs={runs} revision={revision} onChanged={refresh} />
    </section>
  </main>;
}
