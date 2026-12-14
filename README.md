# Hohoo's AI Lab 🌐

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Node](https://img.shields.io/badge/node-26.8.2-brightgreen.svg)](.node-version)
[![Next.js](https://img.shields.io/badge/Next.js-App%20Router-black.svg)](https://nextjs.org/)
[![Deploy with Vercel](https://img.shields.io/badge/deploy%20with-vercel-black?logo=vercel)](https://vercel.com/new/clone?repository-url=https://github.com/VirtualSelect/hohoo-blog)

> 一个开箱即用的三语言 AI 技术博客模板 —— Next.js App Router + TypeScript + MDX + 自动化资讯采集管线。
>
> A trilingual tech-blog starter: Next.js App Router, TypeScript, MDX content, and an automated AI-news pipeline.

## ✨ 特性

- 🌍 **三语言 i18n** 支持简中、英文和繁中 URL，可用 `npm run i18n:check` 手动检查译文状态。
- 🤖 **AI 资讯自动采集** 通过 GitHub Actions 定时筛选、校验、构建和发布。模型翻译默认关闭，详见 [NEWS.md](NEWS.md)。
- 📝 **MDX 内容系统**：技术教程、随笔、学习路线、阅读时间轴，草稿与已发布严格区分
- 🔍 **全文搜索 + 技术雷达（Radar）**：开箱即用的内容发现页
- ✅ **CI 校验** 覆盖格式、类型、单元测试、资讯数据、生产构建及静态资源体积。
- 🚀 **Vercel 一键部署**：`vercel.json` 已配好

## 🚀 快速开始

**方式一：用模板创建（推荐）**

1. 点击本仓库右上角 **Use this template** → 创建你的新仓库
2. 克隆到本地，按 `.node-version` 安装 Node.js（26.8.2）
3. 安装并启动：

```sh
npm ci
npm ci --prefix apps/web
npm start
```

4. 打开 http://localhost:4181 🎉

**方式二：直接克隆**

```sh
git clone https://github.com/VirtualSelect/hohoo-blog.git my-blog
cd my-blog
npm ci && npm ci --prefix apps/web && npm start
```

## 🧩 换成你自己的内容（ checklist ）

- [ ] `blog/`、`docs/`：换成你的文章（支持 MDX）
- [ ] `i18n/{locale}/`：更新各语言译文；`code.json`：界面文案
- [ ] `data/`：项目、实验、路线、Radar 数据换成你的
- [ ] `static/`：换 logo 和图片资源
- [ ] `apps/web/app` 与 `apps/web/components/Shell.tsx`：站点标题、SEO 和导航文案
- [ ] GitHub About 里的 homepage 换成你的域名

## 当前架构

1. **路由与导航** 由 `apps/web/app/[[...segments]]/page.tsx` 和 `apps/web/components/Shell.tsx` 管理。三语根路径显示个人主页，「进入博客」打开当前语言的 `/explore`，`/blog` 保留随笔归档。旧链接和语言切换见 [国际化说明](docs/I18N.md)。
2. **构建与阅读** 由 `apps/web/scripts/content.mjs` 汇总正文、关联数据、搜索索引和已归档的 Radar 条目，按语言生成静态内容。交互装置和较大的资讯正文按需加载，八套主题共享内容与路由。详见 [设计规范](docs/DESIGN-SYSTEM.md)。
3. **资讯采集** 独立运行。来源由 `config/news-sources.json` 管理，采集、筛选和去重后写入 `data/news/items.json`，再校验并构建页面。访问 Radar 不触发外部抓取或模型请求。

2026 年 9 月的 [架构审查](reports/ARCHITECTURE-AUDIT.md) 仅记录当时的 Docusaurus 双语版本。

### 技术栈

| 层 | 技术 |
|---|---|
| 框架 | Next.js（App Router） |
| 语言 | TypeScript（严格模式，渐进迁移中）+ JS/JSX 共存 |
| 内容 | MDX，`lib/content` 提供框架无关的内容/RSS 工具 |
| 样式 | CSS 变量主题（`--hh-*`），共享阅读样式 |
| 自动化 | GitHub Actions（资讯采集 `ai-news.yml`、CI 校验 `validate.yml`） |
| 部署 | Vercel |

## 📁 项目结构

```
apps/web/           # Next.js 应用：路由、SEO、组件、运行时
  app/              # 路由与页面
  components/       # 首页、导航、搜索、Radar、阅读器
  runtime/          # 站点上下文、翻译、链接
lib/content         # 框架无关的内容、学习索引、RSS 工具
blog/ docs/         # 随笔与技术教程（MDX）
i18n/{locale}/      # 三语言译文
data/               # 项目、实验、路线、Radar 数据
scripts/news/       # 资讯采集 / 渲染 / 翻译脚本
scripts/i18n/       # 翻译完整性检查
tests/              # 资讯管线测试
```

## ✍️ 写文章

在 `blog/` 或 `docs/` 下新建 `.mdx` 文件，frontmatter 里写标题、日期、语言即可发布。
草稿不要伪装成已发布内容——学习状态与收藏只保存在浏览器本地，不污染仓库。

## 🤖 自动化资讯管线

```sh
npm run news:collect    # 联网采集预览，默认不写正式数据
npm run news:render     # 从正式数据同步日报
npm run news:check      # 校验正式数据和日报一致性
```

触发条件和发布范围见 [ai-news.yml](.github/workflows/ai-news.yml)。手动启用的 `npm run news:translate` 会对所有缺少双语译文的条目调用模型，并在整批成功后写回正式数据。运行前请核对条数和费用，详见[可选翻译说明](NEWS.md#后续可选翻译)。

## ✅ 本地校验

```sh
npm run format:check
npm run typecheck
npm run test:web
npm run test:news
npm run news:check
npm run build
```

CI 的完整命令见 [validate.yml](.github/workflows/validate.yml)。涉及译文时另外运行 `npm run i18n:check`。Windows 旧终端 Node 路径未更新时，先运行 `. ./scripts/use-node.ps1`。

## 🚢 部署

Fork 后在 Vercel 导入本仓库即可部署（已含 `vercel.json`）。
Docusaurus 历史代码保留在 Git 记录中可查，无需维护第二套构建。

运行 `npm run build` 后可用 `npm run storage:check --prefix apps/web` 复查体积。报告按十进制 MB 汇总本地未压缩的预渲染文件、客户端静态资源和 `public`。其中日报与周报单列，已经计入总量。云端历史部署的实际占用需另行核实。

生产构建与 CI 的默认总预算为 175 MB，超过 95% 会提示，超出预算会令构建失败。可通过 `STORAGE_STATIC_BUDGET_MB` 配置。日报与周报合计超过 35 MB 时仅提醒复查。雷达沿用原采集和发布节奏，分片与搜索策略见 [AI Radar](docs/AI-RADAR.md)。独立的星空项目按[自身依赖变化](apps/astra-hero/README.md)判断是否构建。

## 📄 License

[MIT](LICENSE) —— 可自由使用、修改、商用，保留版权声明即可。
