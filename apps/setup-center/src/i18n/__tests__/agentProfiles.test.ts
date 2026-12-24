import { describe, expect, it } from "vitest";
import { localizeAgentProfile, matchesAgentProfile } from "../agentProfiles";

const preset = {
  id: "default",
  name: "\u5c0f\u79cb",
  description: "\u901a\u7528\u52a9\u624b",
  name_i18n: { en: "Akita", zh: "\u5c0f\u79cb" },
  description_i18n: { en: "General-purpose assistant", zh: "\u901a\u7528\u52a9\u624b" },
  icon: "dog",
};

describe("chat agent profile localization", () => {
  it("localizes English and fallback locales without changing the original", () => {
    for (const locale of ["en", "en-US", "es-AR", undefined]) {
      const result = localizeAgentProfile(preset, locale);
      expect(result.name).toBe("Akita");
      expect(result.description).toBe("General-purpose assistant");
      expect(result.id).toBe(preset.id);
      expect(result.icon).toBe("dog");
    }
    expect(preset.name).toBe("\u5c0f\u79cb");
  });

  it("restores Chinese labels when switching languages", () => {
    const result = localizeAgentProfile(preset, "zh-CN");
    expect(result.name).toBe(preset.name_i18n.zh);
    expect(result.description).toBe(preset.description_i18n.zh);
  });

  it("preserves untranslated custom names and descriptions", () => {
    const custom = { id: "custom", name: "My Agent", description: "Private notes" };
    expect(localizeAgentProfile(custom, "zh")).toMatchObject(custom);
    expect(localizeAgentProfile(custom, "en")).toMatchObject(custom);
  });

  it("matches stable IDs and names in both locales", () => {
    const result = localizeAgentProfile(preset, "en");
    for (const query of ["DEFAULT", "akita", "\u5c0f\u79cb"]) {
      expect(matchesAgentProfile(result, query)).toBe(true);
    }
    expect(matchesAgentProfile(result, "missing")).toBe(false);
  });
});
