import { describe, expect, it } from "vitest";

import i18n from "../index";

describe("global language fallback", () => {
  it("falls back to English for an unsupported locale", () => {
    expect(i18n.getFixedT("es")("agentManager.categoryGeneral")).toBe("General");
  });

  it("keeps the explicit Chinese locale available", () => {
    expect(i18n.getFixedT("zh")("agentManager.categoryGeneral")).toBe("通用基础");
  });
});
