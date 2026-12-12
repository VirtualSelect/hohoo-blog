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

export const profileMetadata = {
  "zh-CN": {
    title: "Hohoo 的个人主页",
    description:
      "我写 Java，也写下没跑通的事。看我的 AI 应用、MuJoCo 仿真实验和博客检索项目，读一封花园来信。",
  },
  "zh-TW": {
    title: "Hohoo 的個人首頁",
    description:
      "我寫 Java，也記下沒跑通的事。看看我的 AI 應用、MuJoCo 模擬實驗和部落格搜尋專案，讀一封花園來信。",
  },
  en: {
    title: "Hohoo · Developer and AI explorer",
    description:
      "I write Java and document what goes wrong. Explore my AI applications, MuJoCo simulations and blog search project, then read a postcard from the garden.",
  },
};
