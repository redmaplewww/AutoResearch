import { ProjectShell } from "@/components/project-shell";
import type { WorkspaceId } from "@/lib/types";

const valid = new Set<WorkspaceId>([
  "overview", "idea", "literature", "reading", "synthesis", "report",
  "manuscript", "review", "files", "knowledge", "settings",
]);

export default async function ProjectPage({
  params,
}: {
  params: Promise<{ projectId: string; workspace?: string[] }>;
}) {
  const resolved = await params;
  const selected = (resolved.workspace?.[0] ?? "overview") as WorkspaceId;
  return (
    <ProjectShell
      projectId={resolved.projectId}
      workspace={valid.has(selected) ? selected : "overview"}
    />
  );
}
