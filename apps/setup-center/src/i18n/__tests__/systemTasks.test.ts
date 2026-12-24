import { describe, expect, it } from "vitest";
import { localizeSystemTask } from "../systemTasks";
import en from "../en.json";
import zh from "../zh.json";

const english = (key: string) => en.scheduler[key.split(".")[1] as keyof typeof en.scheduler] as string;
const original = (key: string) => zh.scheduler[key.split(".")[1] as keyof typeof zh.scheduler] as string;

describe("system scheduler localization", () => {
  const builtins = [
    ["system_memory_nudge", "memoryNudge"],
    ["system_daily_memory", "dailyMemory"],
    ["system_daily_selfcheck", "dailySelfcheck"],
    ["system_proactive_heartbeat", "proactiveHeartbeat"],
    ["system_workspace_backup", "workspaceBackup"],
  ];

  it.each(builtins)("localizes untouched %s without mutating the task", (id, prefix) => {
    const nameKey = "scheduler." + prefix + "Name";
    const promptKey = "scheduler." + prefix + "Prompt";
    const task = Object.freeze({ id, name: original(nameKey), prompt: original(promptKey), deletable: false });
    expect(localizeSystemTask(task, english, original)).toEqual({ name: english(nameKey), content: english(promptKey) });
    expect(localizeSystemTask(task, original, original)).toEqual({ name: task.name, content: task.prompt });
  });

  it("preserves user edits, reminders and user-created tasks", () => {
    const task = { id: "system_memory_nudge", name: "My task", prompt: "My instruction", deletable: false };
    expect(localizeSystemTask(task, english, original)).toEqual({ name: task.name, content: task.prompt });
    const reminder = { ...task, reminder_message: "My reminder" };
    expect(localizeSystemTask(reminder, english, original).content).toBe("My reminder");
    const custom = { ...task, deletable: true, name: original("scheduler.memoryNudgeName") };
    expect(localizeSystemTask(custom, english, original).name).toBe(custom.name);
  });
});
