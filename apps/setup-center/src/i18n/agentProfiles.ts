/** Localize display fields without changing profile IDs or stored values. */
type ProfileLabels = {
  id: string;
  name: string;
  description: string;
  name_i18n?: Record<string, string>;
  description_i18n?: Record<string, string>;
};

export function localizeAgentProfile<T extends ProfileLabels>(
  profile: T,
  language?: string,
): T & { searchNames: string[] } {
  const lang = language?.toLowerCase().startsWith("zh") ? "zh" : "en";
  return {
    ...profile,
    name: profile.name_i18n?.[lang] || profile.name,
    description: profile.description_i18n?.[lang] || profile.description,
    searchNames: [profile.name, ...Object.values(profile.name_i18n || {})],
  };
}

export function matchesAgentProfile(
  profile: Pick<ProfileLabels, "id" | "name"> & { searchNames: string[] },
  query: string,
): boolean {
  const q = query.toLowerCase();
  return [profile.id, profile.name, ...profile.searchNames]
    .some((name) => name.toLowerCase().includes(q));
}
