# AI 资讯采集与自动发布

## 当前流程

[采集工作流](.github/workflows/ai-news.yml) 每小时的第 17、47 分钟提供定时触发机会。若最近一次成功采集步骤距今不足 115 分钟，本次定时任务跳过采集。无法查询历史时继续尝试。GitHub 调度可能延迟，实际时间以运行记录为准。

1. [来源配置](config/news-sources.json) 目前只启用 AIHOT。先请求全文 RSS，遇到可回退的故障时再尝试简版，401、403、429 不切换端点。其他来源保留注册信息以识别历史数据。
2. 默认回看 48 小时。手动运行可用 `window_hours` 或本地 `NEWS_WINDOW_HOURS` 指定 1 至 336 小时。每天按 UTC 收录日最多新增 10 条，北京时间 08:00 重置。额度分时释放，AIHOT 共用当天剩余额度。
3. [相关性规则](scripts/news/relevance.mjs) 结合技术证据和主题筛选，再去重和限量。已有条目保留原始收录时间。聚合源的发布时间取自 Feed，原始公告日期仅在核实后另记。不得推断作者观点。
4. 模型摘要默认关闭。校验资讯与日报并完成三语构建后，工作流只允许提交 `data/news/items.json` 和 `src/pages/news/daily/*.md`。无变更时不提交，校验或构建失败时不发布。

## 发布与暂停

仓库变量 `NEWS_ENABLED=false` 可暂停。手动运行或向 `main` 推送匹配工作流路径的改动（包括采集脚本和资讯测试）也会触发采集，不受定时任务的 115 分钟间隔限制。推送遇到临时网络故障时仅重试相同的已验证提交，最多尝试三次。非快进或权限错误直接停止，不拉取、变基或强推。

Actions 的运行摘要和保留 30 天的 `news-run-report` 记录来源状态、候选数量、排除原因与最终选中条目。正常零新增、跳过采集、来源失败和发布失败需分别判断。不要合入包含旧版完整资讯数据的过期草稿。

## 本地检查

按仓库 `.node-version` 设置 Node.js。根目录执行 `npm ci` 与 `npm ci --prefix apps/web`。

| 命令 | 作用 |
| --- | --- |
| `npm run test:news` | 用离线样例检查采集、摘要、时窗、发布和失败回退 |
| `npm run news:collect` | 联网采集，写入 `.cache-loader/news-preview` 及本地诊断文件 |
| `npm run news:collect -- --write` | 联网采集并写入正式数据和日报 |
| `npm run news:render` | 从正式数据同步日报 |
| `npm run news:check` | 只读校验正式数据与日报一致性 |
| `npm run news:reject -- <id>` | 移除指定记录并将 URL 加入屏蔽列表 |
| `npm run build` | 构建三语言站点并检查静态体积预算 |

`.cache-loader/news-report.json` 是本地诊断报告，`.cache-loader/news-pr.md` 是兼容旧文件名的运行摘要。运行 `node scripts/news/report.mjs` 可查看现有报告。

## RSS 与收藏

`/subscribe` 提供原创 `/blog/rss.xml` 和资讯 `/news/rss.xml`，各语言使用对应前缀。资讯 RSS 保留已发布归档的来源摘录和链接。资讯和论文可收藏到 `/reading`，数据只保存在当前浏览器，存储不可用时回退内存。

## 后续可选翻译

自动工作流固定关闭模型摘要。`npm run news:translate` 会逐条翻译缺失双语内容的正式记录，可能产生费用。仅在明确授权并核对处理范围后使用。设置 `NEWS_SUMMARIZE=true`、完整 HTTPS 端点 `NEWS_LLM_URL`、`NEWS_LLM_MODEL` 和私密环境变量 `NEWS_LLM_API_KEY`。禁止将密钥写入仓库。

- 路径以 `/responses` 或 `/responses/` 结尾时使用 Responses 请求体和输出解析，其他端点沿用 Chat Completions。配置为 `gpt-6.3-astra` 或其日期版本时，脚本请求低推理强度，省略采样参数并将输出上限设为 900 tokens。离线测试只验证请求和解析逻辑，启用前需确认所用服务支持相应模型和参数。
- 仅将标题和短摘录作为不可信数据发送。有来源摘录时，中英两种摘要清洗后都须含可见文字。无摘录时，两种摘要都须为空。翻译入口和 `npm run news:check` 使用相同规则。拒答、截断或只返回进度的响应不能标记为翻译成功。
- 成功后记录原摘录、`promptVersion`、`aiModel` 和 `aiModelSource`。优先记录响应报告的模型，缺失时明确标记来源为配置。新采集记录保留来源配置中的 `parserVersion`，历史记录不补猜。
- 采集阶段转换失败会记录错误并保留来源摘录。单独运行翻译命令时，全部成功后才写回，随后执行 `npm run news:render`、`npm run news:check` 和人工复核。

## 来源说明

沿用 [AIHOT 接入说明](https://aihot.news/agent?tab=rss) 和已有 actor 配置。仅在 RSS 自带正文时保留清洗后的文本与归属，页面按需加载，不额外抓取原报道补全文。公开转载或持续再分发须核对来源许可。历史清理记录见 `archive/news`，论文说明见 [PAPERS.md](PAPERS.md)。
