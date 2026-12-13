import test from "node:test";
import assert from "node:assert/strict";
import {
  signalDays,
  adjacentSignal,
  firstUnreadSignal,
  milestoneType,
  readRadarSection,
} from "../lib/radar-flow.mjs";

const signals = [
  { id: "a", publishedAt: "2026-11-06T17:00:00Z" },
  { id: "b", publishedAt: "2026-11-06T15:00:00Z" },
  { id: "c", publishedAt: "2026-11-06T14:00:00Z" },
];
test("classify the released product, not words in the background or translation", () => {
  for (const title of [
    "分析称 Anthropic 资助与政策游说指向 TRACE Act 发起议员，或冲击开源模型生态",
    "Meta 发布 PSIVal 基准，评测智能体长周期达成个人目标的能力",
    "OpenAI 发布 ChatGPT 与 Codex 单次查询水电消耗研究报告",
    "OpenRouter 发布使用工具调用的教程",
    "Policy report on open source models released",
    "开源模型生态持续增长",
    "Claude Code 团队发布实用指南讲解 PR 审查",
    "OpenClaw 无需更新即可使用新模型",
    "用开源智能体工具追踪服务状态",
  ])
    assert.equal(milestoneType({ title }), null, title);
  for (const title of [
    "Upstage 发布 Solar Mini 4.5 智能体模型，34B 总参数激活 3B",
    "面壁智能开源 MiniCPM5-15B-A2.5B 端侧 Agent 基础模型",
    "DeepSeek-V3.1 正式发布：支持混合推理架构，Agent 能力显著提升",
  ]) {
    assert.equal(milestoneType({ title }), "model", title);
    assert.equal(
      milestoneType({ originalTitle: title, title: "Agent launch" }),
      "model",
    );
  }
  assert.equal(
    milestoneType({
      title: "Claude Code v2.1.280 发布，新增 Claude Opus 5.5 为默认 Opus 模型",
    }),
    "tool",
  );
  assert.equal(
    milestoneType({
      id: "861a2377f06b8b6c26c9",
      title: "Skild AI 发布 FlowDPG",
    }),
    "embodied",
  );
});
test("release milestones exclude general analysis and speculative business news", () => {
  assert.equal(milestoneType({ title: "多模态模型正式发布" }), "model");
  assert.equal(
    milestoneType({ title: "Claude Code 推出工具调用更新" }),
    "tool",
  );
  assert.equal(milestoneType({ title: "具身机器人控制代码开源" }), "embodied");
  for (const title of [
    "公司融资并发布估值",
    "据传 GPT 将开源",
    "分析模型推理的工作方式",
    "AI 每日市场观察",
  ])
    assert.equal(milestoneType({ title }), null);
  assert.equal(readRadarSection("?section=milestones"), "milestones");
  assert.equal(readRadarSection("?section=unknown"), "news");
});
test("signal days use source time in UTC+8 and preserve selected order", () => {
  assert.deepEqual(
    signalDays(signals).map(({ day, signals }) => [
      day,
      signals.map((i) => i.id),
    ]),
    [
      ["2026-11-07", ["a"]],
      ["2026-11-06", ["b", "c"]],
    ],
  );
  assert.deepEqual(
    signalDays([...signals].reverse()).map((d) => d.day),
    ["2026-11-06", "2026-11-07"],
  );
});
test("cruise stops at boundaries and can continue after a selected item leaves unread results", () => {
  assert.equal(adjacentSignal(signals, "a", -1), undefined);
  assert.equal(adjacentSignal(signals, "c", 1), undefined);
  assert.equal(adjacentSignal(signals, "b", -1)?.id, "a");
  assert.equal(
    adjacentSignal(
      signals.filter((i) => i.id !== "b"),
      "b",
      1,
    )?.id,
    "a",
  );
  assert.equal(adjacentSignal([], "a", 1), undefined);
});
test("cruise starts with an unread item without marking or mutating anything", () => {
  const read = ["a", "b"];
  assert.equal(firstUnreadSignal(signals, read)?.id, "c");
  assert.equal(firstUnreadSignal(signals, ["a", "b", "c"])?.id, "a");
  assert.equal(firstUnreadSignal([], [])?.id, undefined);
  assert.deepEqual(read, ["a", "b"]);
});
