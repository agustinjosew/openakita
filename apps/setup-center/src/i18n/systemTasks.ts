/** Display-only localization of untouched, built-in scheduler labels. */
type TaskDisplaySource = {
  id: string;
  name: string;
  prompt?: string | null;
  reminder_message?: string | null;
  deletable: boolean;
};

type Translate = (key: string) => string;

const SYSTEM_TASK_KEYS: Record<string, string> = {
  system_memory_nudge: "memoryNudge",
  system_daily_memory: "dailyMemory",
  system_daily_selfcheck: "dailySelfcheck",
  system_proactive_heartbeat: "proactiveHeartbeat",
  system_workspace_backup: "workspaceBackup",
};

export function localizeSystemTask(task: TaskDisplaySource, t: Translate, original: Translate) {
  const content = task.reminder_message || task.prompt || "";
  const prefix = Object.prototype.hasOwnProperty.call(SYSTEM_TASK_KEYS, task.id) ? SYSTEM_TASK_KEYS[task.id] : undefined;
  if (task.deletable || !prefix) return { name: task.name, content };
  const nameKey = "scheduler." + prefix + "Name";
  const promptKey = "scheduler." + prefix + "Prompt";
  return {
    name: task.name === original(nameKey) ? t(nameKey) : task.name,
    content: !task.reminder_message && content === original(promptKey) ? t(promptKey) : content,
  };
}
