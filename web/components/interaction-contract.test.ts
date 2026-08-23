import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const sources = [
  "project-center.tsx",
  "new-project.tsx",
  "project-shell.tsx",
  "workspace-panel.tsx",
].map((file) => readFileSync(resolve(process.cwd(), "components", file), "utf8"));

describe("visible interaction contract", () => {
  it("gives every button an explicit semantic type", () => {
    const buttons = sources.flatMap((source) => source.match(/<button\b[^>]*>/g) ?? []);
    expect(buttons.length).toBeGreaterThan(10);
    expect(buttons.filter((button) => !/type="(?:button|submit)"/.test(button))).toEqual([]);
  });

  it("binds every non-submit button to a real handler", () => {
    const buttons = sources.flatMap((source) => source.match(/<button\b[^>]*>/g) ?? []);
    const inert = buttons.filter(
      (button) => /type="button"/.test(button) && !/onClick=/.test(button),
    );
    expect(inert).toEqual([]);
  });

  it("does not import prototype demo fixtures", () => {
    expect(sources.join("\n")).not.toMatch(/demo-data|ResearchWorkbench/);
  });
});
