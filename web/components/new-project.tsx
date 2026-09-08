"use client";

import { ArrowLeft, ArrowRight } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { api, errorMessage } from "@/lib/api";

export function NewProject() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError("");
    const data = new FormData(event.currentTarget);
    try {
      const project = await api.createProject({
        project_id: data.get("project_id"), title: data.get("title"),
        description: data.get("description"), target_output: "research_report",
      });
      router.push(`/projects/${project.project_id}/idea`);
    } catch (cause) { setError(errorMessage(cause)); setBusy(false); }
  }

  return <main className="form-page">
    <Link className="back-link" href="/projects"><ArrowLeft size={15} />项目中心</Link>
    <div className="form-intro"><span className="index-number">01</span><p className="eyebrow">NEW RESEARCH LEDGER</p>
      <h1>创建研究项目</h1><p>此处只建立项目边界，不会自动生成研究结论。</p></div>
    <form className="paper-form" onSubmit={submit}>
      <label>项目标识<input name="project_id" pattern="[a-z0-9][a-z0-9_-]{1,63}" placeholder="fracture-toughness-2026" required /><small>仅小写字母、数字、连字符和下划线</small></label>
      <label>项目名称<input name="title" maxLength={200} placeholder="金属韧性断裂证据综述" required /></label>
      <label>初始说明<textarea name="description" rows={6} maxLength={5000} placeholder="要研究什么、面向谁、当前有哪些边界……" /></label>
      {error && <div className="notice danger" role="alert">{error}</div>}
      <button className="button primary wide" type="submit" disabled={busy}>{busy ? "正在建立台账…" : "创建并进入 Idea 工作坊"}<ArrowRight size={16} /></button>
    </form>
  </main>;
}
