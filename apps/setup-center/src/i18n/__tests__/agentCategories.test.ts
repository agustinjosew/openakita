import { describe, expect, it } from "vitest";

import i18n from "../index";
import { resolveAgentCategoryLabel } from "../agentCategories";

const builtins = [
  { id: "general", label: "通用基础", builtin: true },
  { id: "content", label: "内容创作", builtin: true },
  { id: "enterprise", label: "企业办公", builtin: true },
  { id: "education", label: "教育辅助", builtin: true },
  { id: "productivity", label: "生活效率", builtin: true },
  { id: "devops", label: "开发运维", builtin: true },
];

describe("agent category localization", () => {
  it("uses English translations instead of backend labels", () => {
    const t = i18n.getFixedT("en");
    expect(builtins.map(({ id }) =>
      resolveAgentCategoryLabel(id, builtins, (key) => t(key)),
    )).toEqual(["General", "Content", "Enterprise", "Education", "Productivity", "DevOps"]);
  });

  it("preserves Chinese translations when Chinese is selected", () => {
    const t = i18n.getFixedT("zh");
    expect(builtins.map(({ id }) =>
      resolveAgentCategoryLabel(id, builtins, (key) => t(key)),
    )).toEqual(builtins.map(({ label }) => label));
  });

  it("preserves custom category labels and unknown category IDs", () => {
    const t = i18n.getFixedT("en");
    const resolve = (id: string) => resolveAgentCategoryLabel(
      id, [{ id: "general", label: "My category", builtin: false }], (key) => t(key),
    );
    expect(resolve("general")).toBe("My category");
    expect(resolve("unknown")).toBe("unknown");
    expect(resolve("__proto__")).toBe("__proto__");
    expect(resolve("")).toBe("All");
    expect(resolve("devops")).toBe("DevOps");
  });
});
