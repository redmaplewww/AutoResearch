"use client";

import { Archive, ArrowRight, FlaskConical, Plus, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import type { Capability, Project } from "@/lib/types";

export function ProjectCenter() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [capabilities, setCapabilities] = useState<Capability[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [items, caps] = await Promise.all([api.projects(), api.capabilities()]);
      setProjects(items);
      setCapabilities(caps);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { queueMicrotask(() => void load()); }, []);

  return (
    <main className="center-page">
      <header className="masthead">
        <div className="brand-mark"><FlaskConical size={21} /></div>
        <div><p className="eyebrow">LOCAL RESEARCH LEDGER</p><h1>AutoResearch</h1></div>
        <Link className="button primary" href="/projects/new"><Plus size={16} />创建项目</Link>
      </header>
      <section className="hero-slab">
        <div><span className="index-number">00</span><p className="eyebrow">PROJECT CENTER</p>
          <h2>从想法到可回溯的研究稿件</h2>
          <p>每个生成动作都必须穿过来源、证据和人工确认。模型不可用时，项目与本地资料仍可工作。</p>
        </div>
        <div className="capability-strip" aria-label="能力状态">
          {capabilities.map((cap) => (
            <div key={cap.capability} className={`capability ${cap.state}`} title={cap.reason}>
              <span>{cap.capability.replace("_", " ")}</span><strong>{cap.state}</strong>
            </div>
          ))}
        </div>
      </section>
      <section className="section-block">
        <div className="section-heading"><div><p className="eyebrow">ACTIVE LEDGERS</p><h2>研究项目</h2></div>
          <button className="button ghost" type="button" onClick={() => void load()} disabled={loading}>
            <RefreshCw size={15} />{loading ? "读取中" : "刷新"}
          </button>
        </div>
        {error && <div className="notice danger" role="alert">{error}</div>}
        {!loading && !error && projects.length === 0 && (
          <div className="empty-state"><Archive size={30} /><h3>还没有项目</h3><p>创建项目后，Idea、论文与版本都会写入本地存储。</p>
            <Link className="button primary" href="/projects/new">创建第一个项目</Link></div>
        )}
        <div className="project-grid">
          {projects.map((project, index) => (
            <article className="project-row" key={project.project_id}>
              <span className="row-index">{String(index + 1).padStart(2, "0")}</span>
              <div><div className="row-meta"><span>{project.status}</span><code>{project.project_id}</code></div>
                <h3>{project.title}</h3><p>{project.description || project.idea || "尚未填写项目说明"}</p></div>
              <Link className="icon-link" href={`/projects/${project.project_id}`} aria-label={`打开 ${project.title}`}><ArrowRight size={20} /></Link>
            </article>
          ))}
        </div>
      </section>
    </main>
  );
}
