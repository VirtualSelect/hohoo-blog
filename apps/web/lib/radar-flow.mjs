import { radarDay } from "../../../src/utils/radar-date.mjs";

export function signalDays(items) {
  const days = new Map();
  for (const item of items) {
    const day = radarDay(item.publishedAt);
    if (!days.has(day)) days.set(day, []);
    days.get(day).push(item);
  }
  return [...days].map(([day, signals]) => ({ day, signals }));
}

export function adjacentSignal(items, id, direction) {
  const index = items.findIndex((item) => item.id === id);
  if (index === -1) return direction === 1 ? items[0] : undefined;
  return items[index + direction];
}

export function firstUnreadSignal(items, read) {
  const ids = new Set(read);
  return items.find((item) => !ids.has(item.id)) || items[0];
}

export function readRadarSection(search) {
  const section = new URLSearchParams(search).get("section");
  return ["milestones", "practice"].includes(section) ? section : "news";
}

// Editorial corrections affect only the release index. A null entry opts out.
// Use the source headline in every language so a translation cannot move an event.
const corrections = new Map([
  ["861a2377f06b8b6c26c9", "embodied"], // FlowDPG for robot learning
  ["d26b26e4ce8f4727cc2c", "tool"], // Claude Ship, PR review software
  ["136aaed201f0960d89b7", null], // retrospective on the Claude Docs rollout
]);

export function milestoneType(item) {
  if (corrections.has(item.id)) return corrections.get(item.id);
  // A model mentioned in a comparison or an agent evaluated by a benchmark
  // is not the product being released. Require both in the opening clause.
  const title = (item.originalTitle || item.title || "").trim();
  const subject = title.split(/[，。；：！？,;:!?]/, 1)[0];
  if (
    /融资|估值|股价|诉讼|传闻|据传|即将|计划|政策|法案|游说|分析称|复盘|教程|指南|报告|论文|评测|评估|基准|警告|遭滥用|无需更新|如何|更新个人|训练方案|fundrais|valuation|lawsuit|rumou?r|\b(?:bill|policy|report|guide|tutorial|benchmark|study|paper|analysis)\b/i.test(
      subject,
    )
  )
    return null;
  const release =
    /发布|推出|上线|升级|更新|\b(?:releases?|released|launch(?:es|ed)?|updates?|updated)\b/i.test(
      subject,
    );
  const opens =
    /开源$|开源了|\bopen[- ]sources\b|(?<![用的在])开源.{1,60}(?:模型|工具|代码|框架|权重|库|Agent|Skill|SDK)/i.test(
      subject,
    );
  if (!release && !opens) return null;
  if (/机器人|具身|robot|embodied/i.test(subject)) return "embodied";
  if (
    /模型|\bmodels?\b/i.test(subject) &&
    !/模型(?:生态|工具|平台|框架|评测|市场|路由)/.test(subject)
  )
    return "model";
  if (
    /工具|SDK|CLI|Codex|Claude Code|Cursor|框架|MCP|Agent|智能体|OpenClaw|Copilot|平台|API|运行时|审计命令|插件|\btools?\b/i.test(
      subject,
    )
  )
    return "tool";
  if (
    /(?:GPT|Gemini|Claude (?:Sonnet|Opus|Haiku|Fable)|Qwen|Llama|DeepSeek|Ling|GLM|Kimi K|MiniMax M)[- .]?v?\d/i.test(
      subject,
    )
  )
    return "model";
  return null;
}
