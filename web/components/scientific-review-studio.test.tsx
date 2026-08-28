import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { WorkspacePanel } from "@/components/workspace-panel";
import { api } from "@/lib/api";

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    api: {
      ...actual.api,
      reports: vi.fn(),
      manuscripts: vi.fn(),
      scientificReviews: vi.fn(),
      createScientificReview: vi.fn(),
      scientificReviewArtifact: vi.fn(),
    },
  };
});

describe("ScientificReviewStudio", () => {
  beforeEach(() => {
    vi.mocked(api.reports).mockResolvedValue([]);
    vi.mocked(api.manuscripts).mockResolvedValue([]);
    vi.mocked(api.scientificReviews).mockResolvedValue([]);
    vi.mocked(api.createScientificReview).mockResolvedValue({
      review_run_id: "reviewrun_test",
      project_id: "project-one",
      mode: "generate_only",
      topic: "可迁移主题",
      status: "completed",
      requested_at: "2026-08-28T00:00:00Z",
      artifacts: {},
      quality: {},
      model: { model: "glm-test" },
    });
  });

  it("starts an arbitrary-topic review without a domain selector", async () => {
    const user = userEvent.setup();
    render(<WorkspacePanel
      projectId="project-one"
      workspace="manuscript"
      capabilities={[{
        capability: "scientific_review", state: "configured", configured: true,
        available: null, reason: "configured",
      }]}
      runs={[]}
      revision={0}
      onChanged={vi.fn().mockResolvedValue(undefined)}
    />);

    expect(await screen.findByRole("heading", { name: "任意主题科学综述" })).toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: /领域/ })).not.toBeInTheDocument();
    await user.type(screen.getByLabelText("研究主题"), "可迁移主题");
    await user.click(screen.getByRole("button", { name: "启动证据约束综述" }));

    await waitFor(() => expect(api.createScientificReview).toHaveBeenCalledWith(
      "project-one",
      expect.objectContaining({
        topic: "可迁移主题",
        mode: "generate_only",
        corpus_relative_path: "02_literature/REVIEW_CORPUS.json",
      }),
    ));
  });
});
