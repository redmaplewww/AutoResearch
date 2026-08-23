import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ResearchWorkbench } from "@/components/research-workbench";

describe("ResearchWorkbench", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            ok: true,
            version: "0.2.0.dev0",
            agents: ["orchestrator", "paper_search", "paper_reader", "writer", "reviewer"],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("moves through the research stages and exposes an actionable empty state", async () => {
    const user = userEvent.setup();
    render(<ResearchWorkbench />);

    await user.click(screen.getByRole("button", { name: /02.*论文搜集.*检索/ }));
    expect(screen.getByRole("heading", { name: "论文搜集" })).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText("按标题、主题或方法筛选…"), "不存在的检索词");
    expect(screen.getByText("没有符合条件的论文")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "清除筛选" })).toBeEnabled();
  });

  it("keeps E0 paper questions unresolved instead of inventing an answer", async () => {
    const user = userEvent.setup();
    render(<ResearchWorkbench />);

    await user.click(screen.getByRole("button", { name: /03.*论文阅读.*定位证据/ }));
    const question = screen.getByLabelText("针对论文提问");
    await user.type(question, "这篇论文支持什么事件顺序？");
    fireEvent.submit(question.closest("form")!);

    expect(await screen.findByText(/问题未发送：这是一条 E0 预览题录/)).toBeInTheDocument();
    expect(screen.getByText("unresolved")).toBeInTheDocument();
  });

  it("autosaves live manuscript edits only to browser storage", async () => {
    const user = userEvent.setup();
    render(<ResearchWorkbench />);

    await user.click(screen.getByRole("button", { name: /04.*论文写作.*章节草稿/ }));
    const editor = screen.getByLabelText("论文正文编辑器");
    await user.clear(editor);
    await user.type(editor, "这是一次本地实时修改。" );

    await waitFor(
      () => {
        const saved = window.localStorage.getItem("autoresearch:ar006:manuscript-draft");
        expect(saved).toContain("这是一次本地实时修改");
      },
      { timeout: 1800 },
    );
    expect(screen.getByText("已保存到浏览器")).toBeInTheDocument();
  });
});
