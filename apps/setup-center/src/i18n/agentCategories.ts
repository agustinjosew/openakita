type CategoryLabel = {
  id: string;
  label: string;
  builtin: boolean;
};

const BUILTIN_CATEGORY_KEYS: Record<string, string> = {
  general: "categoryGeneral",
  content: "categoryContent",
  enterprise: "categoryEnterprise",
  education: "categoryEducation",
  productivity: "categoryProductivity",
  devops: "categoryDevops",
};

/** Resolve built-in categories through i18n while preserving user-defined labels. */
export function resolveAgentCategoryLabel(
  categoryId: string,
  categories: readonly CategoryLabel[],
  translate: (key: string) => string,
): string {
  if (!categoryId) return translate("agentManager.categoryAll");

  const category = categories.find((item) => item.id === categoryId);
  if (category && !category.builtin) return category.label;

  if (Object.prototype.hasOwnProperty.call(BUILTIN_CATEGORY_KEYS, categoryId)) {
    return translate(`agentManager.${BUILTIN_CATEGORY_KEYS[categoryId]}`);
  }

  return category?.label ?? categoryId;
}
