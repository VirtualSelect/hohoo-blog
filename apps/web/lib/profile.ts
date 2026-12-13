// The project, article and signature all resolve against the locale's index.
// Keep the selection separate from publication facts (title, date and status).
export const profileWorks = [
  {
    projectId: "project:hohoo-ai-lab",
    articleId: "doc:ai-apps/java-streaming-boundary",
    kind: "stream",
    label: "AI APPLICATIONS",
    question: [
      "流式回答断了，半句答案该不该进入历史？",
      "Should a half-finished reply enter the chat history?",
      "串流中斷了，半句回答該不該存進對話紀錄？",
    ],
  },
  {
    projectId: "project:hohoo-embodied-agent",
    articleId: "doc:embodied-ai/mujoco-sustained-stopping",
    kind: "motion",
    label: "SIMULATION",
    question: [
      "已经停稳的滑块，为什么又加速了？",
      "Why did the slider speed up again after stopping?",
      "已經停穩的滑塊，為什麼又加速了？",
    ],
  },
  {
    projectId: "project:hohoo-blog",
    articleId: "doc:rag/blog-passage-search",
    kind: "search",
    label: "WEB & RETRIEVAL",
    question: [
      "博客里搜到一句话，为什么还不能当作答案？",
      "When does a matching passage fail to answer the question?",
      "部落格裡搜到一句話，為什麼還不能當作答案？",
    ],
  },
] as const;

export const postcardId = "blog:a-new-milestone";

export const profileFocus = "AI Applications / Embodied AI";

export const profileMotto = {
  en: "Turn curiosity into something useful.",
  "zh-CN": "让好奇心，变成作品。",
  "zh-TW": "讓好奇心，變成作品。",
};

export const profileMetadata = {
  "zh-CN": {
    title: "Hohoo 的个人主页",
    description: `${profileMotto["zh-CN"]} Hohoo 的 AI 应用、具身智能实验和学习笔记。`,
  },
  "zh-TW": {
    title: "Hohoo 的個人首頁",
    description: `${profileMotto["zh-TW"]} Hohoo 的 AI 應用、具身智慧實驗和學習筆記。`,
  },
  en: {
    title: "Hohoo · AI applications and embodied AI",
    description: `${profileMotto.en} Explore Hohoo’s AI applications, embodied AI experiments and learning notes.`,
  },
};
