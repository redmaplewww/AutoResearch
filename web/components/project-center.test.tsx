import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProjectCenter } from "@/components/project-center";
import { api } from "@/lib/api";

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { projects: vi.fn(), capabilities: vi.fn() } };
});

describe("ProjectCenter", () => {
  beforeEach(() => {
    vi.mocked(api.projects).mockResolvedValue([
      { project_id: "real-project", title: "真实项目", status: "active" },
    ]);
    vi.mocked(api.capabilities).mockResolvedValue([
      { capability: "llm", state: "unavailable", configured: false, available: false, reason: "未配置" },
    ]);
  });

  it("renders persisted projects and an honest capability state", async () => {
    render(<ProjectCenter />);
    expect(await screen.findByText("真实项目")).toBeInTheDocument();
    expect(screen.getByText("unavailable")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /创建项目/ })).toHaveAttribute("href", "/projects/new");
  });
});
