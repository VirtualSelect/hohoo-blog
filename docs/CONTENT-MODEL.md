# Huhohoo Content Model

## 2026-11-13 · 跟随主干精简后的内容

八套主题复用主干`028d208`精简后的内容、译文、学习路线与退役跳转。页面不为保持旧数量而恢复退役条目；首页四方向依旧通过稳定ID解析当前语言已发表文章。主干新增的段落检索、来源引用和阅读状态保留，外部Radar归属不变。新增「信号环」仅是可交互概念装饰，不进入文章、学习进度、实验、项目或检索索引，不产生任何实验数据。

## 八套主题的共享内容（2026-11-13更新）

A研究空间（`space`）、B清晰阅读（`clear`）、C主干手记（`classic`）、D插画花园（`garden`）、E光影随记（`photo`）、F几何构成（`construct`）、G知识地图（`map`）、H章节书册（`chapters`）共用一个内容树及阅读状态。主题只改变版式与视觉，不进入内容索引，不改文章身份、发布日期、收藏或学习进度，也不产生新的内容成果。未采纳的旧`journal/gallery`偏好分别兼容到`garden/photo`。

首页共享精选区默认从 LLM 方向进入；四方向查询、旧 `question` 参数与路线锚点继续复用现有协议。精选阅读按稳定 Doc ID 关联已有已发表文章，返回原本的本地化 `href`，不能用无前缀 URL 匹配三语条目。缺少内容时显示空状态，不补造标题、日期或成果；近作继续经 `writingEntries` 过滤，项目来自同一内容索引。

C / 研究手记复用主干已有的 MuJoCo 二维力控实验封面：`/media/practice/planar-gain.svg` 保留实际轨迹、原始标签与来源说明，链接 `/docs/embodied-ai/mujoco-planar-pd`，不重新绘制数据，也不代表新增仿真或实验结论。四方向简介与顺序仍来自 `data/learning-paths.json`，入口分别进入 `/learning?track=ai-apps`、`/learning?track=llm`、`/learning?track=embodied-ai`、`/learning?track=rag`；使用现有本地化链接处理，不另建路线或内容副本。

D—H重新组织已有文章、项目及实验入口，保留正文中的原始图表与证据。G地图从四方向与`selectedHomeArticle`当前语言条目建立显式路线入口关系；连线不表示文章之间推断的先修关系，缺少入口时显示整理中。所有节点保留普通链接与键盘控件，手机展示分层列表。H章节签复用同一方向状态。花园与摄影风格图均为生成装饰，不冒充真实环境或实验；原概念稿中的示例日期、文案与连线不得复制到内容数据。A/B的地形、文档和缓存图继续作为概念示意，外部Radar与原创内容保持边界。最新验收见 [八主题记录](../reports/EIGHT-THEMES-20261113.md)；旧阶段报告继续保留为历史。

## 文章质量与清理（2026-11-12）

不以固定篇数、检查数或新页面数量驱动内容生产。新文章应回答具体问题，给出可检查的解释、来源或代码，明确失败与适用边界，并具有相对既有文章的独立价值。只有计划、准备脚本或测试通过，不能包装成已经取得研究结果；计划留在现有共创待办。

同一实验的递进补充优先整合到已有文章；独有负结果与原始证据保留，不因删减正文而改写历史。没有具体模型/设备/版本与运行记录时，不使用暗示设备实测的标题。AI辅助披露和人工审核状态据实保留。

用户明确要求删除低价值内容时，同步处理译文、先修关系、项目入口、搜索、RSS与站点地图。旧地址只有兼容跳转，不以空壳文章继续占据索引。备份放在仓库外；真实代码和原始证据不随重复文章一并删除。

## 页面数据的最小投影（2026-11-08，本地）

原始 JSON 与生成的完整内容索引继续作为构建期事实源，浏览器仅读取当前页面所需字段。雷达/周报使用当前信号的 `related` 加公共搜索建议；现存 `radar-digest` 的完整元数据保留在自己的地址，不与自动生成周报混同。

`radarArchive.weeks` 为同一批聚合信号的周次目录，不复制资讯记录。`reading` 使用 `dailyItems` 的全部聚合前 ID 与当前语言标题/摘要，只投影清单展示字段，不携带 coverage、全文或其他语言。技术方向入口接收本分类最新三条；首页不携带未使用的资讯副本。搜索仍按需请求原有完整索引。

文案源不删除，页面只剥离无消费者的退役 `theme.*` 与其他路由的 `journey.*`。通用标签、所有 Journey 页文案、搜索路线标签及原有语言回退保留。

## RSS 正文按需读取（2026-11-08，本地待预览）

AIHOT 原始记录可带 `feedContentStatus: full|summary-only`、可选 `sourceArticleUrl` 和 `feedContent`。后者格式为 `aihot-rss-text-v1`，保存 `language`、`capturedAt` 和纯文本 `paragraphs`；不混入 `summary`，不重设 `publishedAt/collectedAt`。没有正文不推导原报道内容。

`projectSignal` 去掉正文（包括 coverage 内正文），构建为跨语言共用的一份内容哈希 JSON；发现索引仅携带 `feedContentUrl`。只有雷达聚焦阅读挂载正文组件时请求，正文使用来源语言并明确标记。摘要、搜索、RSS 和归档页面不重复嵌入全文。正文不执行 HTML，外链仅保留无凭证的 HTTPS 原报道地址。

## 雷达单源与模块（2026-11-07，最新本地预览）

`data/news/items.json` 只保留 AIHOT 记录；其他来源配置停用。`?section=milestones` 表示同一档案的发布类索引，默认是精选动态；`radar-flow.mjs` 的标题规则返回模型、工具或具身更新，不维护第二份条目或生成原创观点。筛选 query 与 `#signal-*` 兼容，聚焦阅读的 J/K 只更换现有记录。周回顾复用 `/radar/weekly`，按同一清理后的数据重建。

历史备份保存在仓库外，不进入生产 public 或构建输出。移除孤立日报时优先保留已知旧地址的重定向；其他文章、实验及证据不删。

## 最新整合预览（2026-11-07）

首页默认展示具身方向的已有 MuJoCo 记录，旧 `track/question` 参数继续定位对应推荐；不自动轮播。四方向简介与链接复用 `data/learning-paths.json`，不另存文章计数。首页图像指向已有实验证据，不代表新增运行。学习与文章的搜索、主线、折叠专题和 URL 规则继续沿用下文的入口收敛约定。

雷达的两栏布局与折叠辅助筛选只改变展示，不修改来源、条目、采集流程或配额。启用来源或时间排序筛选时辅助区自动展开；浏览器返回仍恢复原参数与选中资讯。

## 研究观测站导航（2026-11-07，本地分支）

最新入口收敛：首页只提供一个代表问题的文章推荐，实验控件仍在实践页。学习页无参数及 `track=all` 均表示方向选择概览，不表示铺开所有路线；`track=<domain>` 显示该方向。`view=questions` 表示按已发表具体问题进入；旧步骤锚点优先定位步骤。搜索采用当前语言的已发表元数据与既有学习目标，计划只在展开区查阅。文章页 `q=` 按标题和摘要匹配，保留原方向/类型参数；无筛选时默认六篇近作，`view=list` 恢复其余时间列表。

首页 `ResearchPortal`、实践页的预测互动与四篇代表正文共用 `research-cases.ts` 的问题解释，以及构建生成的 `question-evidence.json` 中的已有记录与固定代码链接。RAG 配置示例明确标为教学演示；不把浏览器演示当成新实验。

学习页的章节、步骤、先修与按问题进入的 `entryQuestions` 均来自 `data/learning-paths.json`，后者只关联已有已发表 step。标题与链接取当前语言内容索引。`?track=ai-apps|llm|embodied-ai|rag` 聚焦单方向；显式 `track=all` 查看全部路线。旧 `#track-*` / `#plans-*` / `#step-*` 优先选择相应方向，保留锚点定位与浏览器返回；首页旧 `?question=*` 继续兼容。经验与问题选择只提供阅读建议，不产生能力评估或新的进度记录。

文章目录先提供系列阅读入口；原生折叠的完整时间列表以 `view=list` 保存展开状态。打开文章后返回目录可以恢复列表，不新增本地存储。方向与类型筛选仍使用既有 URL 状态，筛选时直接展示全部匹配结果。

雷达工作台复用现有来源条目、档案分块、`localizedNews` 与 `ReadingActions`。`inbox=unread|saved`、`order=oldest` 与原 `q/domain/source` 组合，保留语言路径和无关参数；默认值不写入 URL。`#signal-<20位ID>` 保留旧阅读深链接。选择不自动标记已读，阅读状态仍使用既有 `huhohoo.reading.v2`，不创建第二套收藏记录。

全文档案尚未加载时不将局部筛选数量当作全部结果。阅读中的条目被标记已读后可以离开队列但保留面板，明确说明其已不在当前结果内。原文、聚合和收录日期、摘要语言、核验状态继续复用原来源展示；没有摘要时不生成替代摘要。

## 阅读入口收敛（2026-11-07，本地待审阅）

- `/learning` 面向读者，`/journey` 说明作者长期项目计划。`/research` 兼容原地址，复用学习页实现。主导航与搜索快捷入口进入 `/learning`。
- `data/learning-paths.json` 的 `steps` 保留完整文章、稳定 ID 和原先顺序；新增 `chapters` 定义短主线，每章的 `title`、`goal` 为简中/英文/繁中数组，`steps` 只引用已有已发表 step ID，不复制文章标题。
- 主线用于推荐阅读，不替代文章的先修或固定代码版本。未列入主线的已发表步骤进入专题选读；无 `doc` 的计划继续独立显示。进度分母仍是全部已发表文章。
- 正文的建议下一篇与学习页共用 `reading-paths.mjs`：主线按章节前进，专题只使用明确的 `followUps`；末篇不自动跳往不相关的文章。正文的相关资源和原始系列位置放入同一个折叠区。
- 收藏清单从当前语言的文章索引读取标题、地址、时长和领域；计划使用三语计划标题。不推测旧收藏的时间，也不把计划算作已发表成果。
- `/reading`的视图状态使用`status=inbox|reading|done|all`、`type=all|radar|paper|learning|note`、`topic=all|<当前路线domain>`和`sort=newest|oldest|shortest`（2026-11-12，本地待审阅）。默认分别为inbox/all/all/newest，默认值在控件更新时从网址省略；未知值按字段回默认值，首次读取不强制重定向。更新/重置只处理这四项，保留其他查询参数与hash；每次选择进入浏览历史，不新增localStorage键。
- 清单复用`UrlStateSync`恢复刷新、前进/返回和Next.js同页导航；语言切换沿用外壳已有语言网址规则。静态SSR不读取个人收藏或query视图，浏览器挂载后读取本地状态和网址，不将默认SSR视图描述为已恢复。分享网址只分享筛选，不分享收藏或便签。重置后焦点回状态控件，按时长排序的缺失时长说明只在该模式展示。
- 首页近期文章按现有文章索引展示最新三篇；实践页从 `data/editorial.json` 的 `featuredProjects`、`featuredLabs` 取精选，完整目录保留在项目与实验页。

## 首页问题现场（2026-11-07，本地待审阅）

首页以四个已发表研究问题连接文章、固定代码、证据与阅读路线。`QuestionStudio` 管理问题选择和预测反馈，`QuestionScenes` 展示条件与结果；不另建文章、实验档案或研究成果计数。

`apps/web/lib/question-evidence.mjs` 在构建时从 Java 幂等重试、缓存开销、MuJoCo 二维力控及引用契约文章中提取表格与固定提交链接，生成轻量 `question-evidence.json`。缺少表格、无效数值、重复条件或非固定来源使生成失败，不使用虚构回退值，也不手工维护第二份实验结果。

Java、缓存和控制器界面展示归档结果切片，不执行 HTTP、模型或物理仿真。RAG 使用原文章明确标记的原创合成配置，只核对一个字段的范围、版本和值；不是完整 Java 契约或自由文本事实核查。圆点仅表示最大超调，不插值生成运动轨迹。三种语言翻译说明，固定证据与原始数值共用同一来源。

`?question=java|cache|robot|rag` 可分享当前问题，浏览器返回与刷新恢复问题选择；具体条件、预测和揭晓状态只在当前页面内保留，不跟踪、不新增本地存储。不启用 JavaScript 时仍可读取核心问题并访问正文、代码和记录。

## 研究手记的共享索引（2026-11-07，已确认采用）

`ResearchIndex` 从当前语言的现有内容索引读取各方向已发表 Doc 数量，只统计 `type=doc` 且 `status=published` 的条目；不统计计划、不另存计数。首页链接学习锚点，文章页复用原筛选更新方法及 query string，不引入第二套筛选状态。学习页仍沿用原有紧凑方向导航。

`FieldworkCover` 引用既有 MuJoCo 二维控制文章和实际轨迹 SVG，不创建新的 Lab、数据或实验结论。图中的原始标签保留，并提供三语来源说明。`QuestionStudio` 的嵌入布局只改变信息层级与展示，问题、证据提取、URL 恢复和无 JavaScript 阅读入口保持原协议。

## RAG 分类（2026-10-09）

长期内容 `domain` 新增 `rag`；AI Radar 的来源分类独立维护，本轮不改变采集分类。RAG 收录检索与引用证据主题，文章路径不因分类变化而迁移：`/docs/ai-apps/java-retrieval-evidence` 与 `/docs/ai-apps/java-grounded-claims` 继续有效。专题入口 `/docs/rag`、路线 `/learning#track-rag`。

路线数据统一在 `data/learning-paths.json`：已发布步骤引用真实 `doc`；未发布步骤无 `doc`，可提供 `plan.before/question/deliverable/validation` 三语数组与 `previousStep`，不进入文章列表或 RSS，不纳入已发表进度分母。`synthesisDoc` 可显式引用既有路径，不要求路径前缀等于当前分类。专题相关项目优先复用文章 `related` 关系。


## 2026-10-06 · 阅读路线与复现入口

- `data/learning-paths.json` 是三条阅读路线的顺序来源。已发布节点只保存 `doc`、稳定 `id`、三语 `outcome`、`prerequisites` 与可选 `followUps`，标题、类型、日期与阅读时长从文章元数据生成；未发表节点单独展示。
- `lib/content/learning-paths.cjs` 将路线关系合入内容与学习索引、正文元数据。保留原有 step ID 和浏览器进度，不将阅读完成当成作者研究完成。
- `synthesis` 指向该方向的已有阶段结论；首页、专题和学习页复用 `SeriesEntry`。`reviewNotice` 只记录已核实的带日期勘误与入口，不替代原始实验结果或修改发表日期。
- `data/reproduction.json` 按文章 ID 保存仓库和 40 位固定提交。检出型记录保存安装文件、运行和审计脚本，使用可折叠复现指引。下载型记录通过 `bundle` 指向完整复现包，并跳转当前语言正文的 `#reproduce`，由正文说明如何使用配套提交和复现包。
- 复现指引的PowerShell命令由 `apps/web/lib/reproduction-script.mjs` 从上述记录生成：新目录含提交短号，目录已存在或任一原生命令失败即停止，不自动清理或切换旧工作目录。脚本块内的临时变量与检查函数不泄漏到调用者；后续独立命令需重新指定解释器。正文历史片段保留，不将命令控制流验证称为重新完成实验。
- 复现指引只保留一层展开，代码块复用正文的字体、背景、相对定位和手机内边距。复制按钮在提示已复制/失败时保留键盘焦点；实际复制仍来自完整代码文本，不将折叠高度当作复制范围。
- 阶段结果、当前关注的实验和完整里程碑分别维护。VL01 已有教学实验结果，但 `learning` 状态和 M4/M5 完成条件保持原语义。


## 研究证据与精选入口（2026-09-29）

- 本地文章录像可提供真实 `width` / `height`（1–4096 正整数，必须成对）；缺失或非法时回退 960×640。按需原生播放、`preload=none`，不自动播放。双画面回放仍属于原始轨迹的展示产物，不计作新增实验。
- `data/editorial.json` 引用真实内容 ID；首页精选无需依赖数组前两项，也不改变文章日期。可选 `featuredMedia` 按内容 ID 保存已有素材的 `src/width/height/alt/altEn/altTw`，避免更换精选文章后仍显示另一篇的证据图；没有对应素材时隐藏图片。
- `data/practice/mujoco.json` 是固定版本 CSV 的展示投影，含来源 commit、标准化换行后的 CSV SHA256、50Hz 高度记录与阶段首条观测；数值显示保留四位小数。原始证据仍在独立具身仓库，通过 `scripts/build-practice-evidence.mjs <repo>` 重建。
- 已执行 Lab 可提供 `method/result/observations/conclusion/limitations/reproduce` 及 `En/Tw` 对应字段。翻译仍由 localization manifest 管理，未翻译正文继续隐藏。`inconclusive` 沿用既有状态，表示有记录但尚不能给出研究结论；不计作完成，关联的已发布复盘文章可进入 Timeline。
- VL01 的具体回合组可作为独立 Lab 记录，不自动把 Journey 学习计划改为 completed；L1 记录请求可用性与回答正确性，不混用分母。

## 文章阅读目的（2026-09-22）

Docs / Blog 可选 `article_kind`：`tutorial`（实战教程）、`case-study`（工程案例）、`mechanism`（机制拆解）、`retrospective`（实验复盘）、`essay`（随笔）；兼容 Notes / Papers 的 `note`、`paper`。这是阅读目的，不新增学习方向，也不替代 `type`。旧 Doc 默认 tutorial，Blog 默认 essay；新文章必须显式填写。统一索引字段为 `articleKind`，展示和筛选复用 `src/utils/writing-kinds.cjs`。

文章页使用 `kind` + `domain` 可分享筛选，保留旧 `type` 查询兼容。没有内容的分类默认不展示；没有真实实验结果时不建立“实验复盘”文章。技术拆解需附一手来源、版本或核对日期、可核对例子和限制，不能计为已完成实验。三篇新稿已于 2026-09-22 获作者确认发布，随主干部署上线。

翻译使用现有 manifest 的源文和译文 SHA256，AI 译文保持 `AI_TRANSLATED`，不得标记为人工审校。发布状态只控制当前构建内的可见性，不代表已经部署到生产。

## 本地学习背包与证据入口（2026-09-19）

- `huhohoo.practice.v1:docs/ai-apps/java-first-llm`：`{version:1,completed:string[]}`，仅 environment/request/parse/history 四项访客自检，不是作者进度或自动验证。
- 学习收藏沿用`huhohoo.learning.v1`、稳定step ID及`{version:1,items,saved,lastOpened?}`，新增可选`savedAt:{[savedStepId]:dateString}`（2026-11-12，本地待审阅）。只在新收藏操作时记录浏览器时钟；阅读/完成不更新时间，取消收藏删除对应时间，重新收藏产生新时间。旧记录、旧键迁移不从`updatedAt`或当前时间推测收藏日期。解析时忽略无效日期或未收藏ID的日期，保留合法收藏。
- 清单按日期排序使用实际时间值，避免不同时区写法的字符串顺序错误；无有效日期的条目在最新/最早两种排序中都放在最后，同刻或均无日期时按当前语言标题排序。按阅读时长排序仍独立使用时长。日期只在客户端读取本地状态后显示，使用页面语言和设备时区；它不是发表日期或服务端核验时间。
- 背包文件：`{version:1,kind:"huhohoo-backpack",records:{[storageKey]:rawJsonString}}`，最大 2 MB / 1000 份记录。白名单仅 reading.v2 / learning.v1 / reflection.v1 与上述 practice.v1。未知版本、字段和非法记录拒绝导入，不静默降级。已有阅读和学习旧键迁移沿用原 hook；备份格式未来升级须新增显式迁移。
- 当前背包校验允许学习记录省略`savedAt`，若提供则每个键必须为已收藏的安全ID、每个值必须为可解析日期；资讯v2的必需时间映射规则保持原样。新增时间字段作为原始记录一并导出和还原，不合并推造缺失日期。旧备份可以导入当前实现；含新增字段的备份不能保证导入尚未更新的旧站点，其严格字段白名单会拒绝。旧网页重写学习记录时也可能丢掉它不识别的可选日期，不能承诺新旧版本之间完整保留日期。
- 导入冲突按整份记录处理，默认保留本地；覆盖为读者显式选择。执行前再次校验预览快照。存储失败尝试回滚，回滚失败明确提示；不宣称浏览器存储具有事务保证或跨设备自动同步。
- `data/article-history.json`：以无语言前缀 route 为键，记录真实 date / commit / 三语言 summary。包含已核实的首次发表，以及有实际提交依据的 Java 首篇后续阅读、MuJoCo 计时边界、持久化整轮问答修订；不由 `updated` 推测完整修订历史。日期不是部署时间或再次核验时间，无记录的文章隐藏此模块。
- `data/radar-practice.json`：显式 signalId / 三语言 question / 本站 href / 三语言 label。它是维护者可编辑的阅读问题，不是 HOOHOO'S TAKE、论文复现结果或自动生成的结论；来源记录不改动。

## Journey 计划模型

虚拟实验注册表位于 `data/journey-labs.json`，通过 engine / milestones / project 关联，不复制成正式 Lab 成果。状态 planning / learning / completed / future；completed 要求真实日期、result 与 evidence，规划状态不允许成果字段。模型类型与验证位于 `apps/web/lib/journey.mjs`，显示文案使用 journey.* 翻译键。主项目目标架构和实验闭环保存在 Journey 模型，未知当前周和当前实验为 null。

`data/journey.json` 为独立的作者学习计划，schema version 1；模型字段及维护流程见 [JOURNEY.md](JOURNEY.md)。计划不进入原创文章索引或 Timeline；已有文章通过引用关联。作者状态和访客本地阅读状态保持独立。


## 实践文章初稿与代码入口

- 实践初稿可使用 `unlisted: true`、`status: learning`：生成可审阅路由，但不进入已发布内容索引、学习路线索引和 sitemap。不填写虚构的发布日期；正式发布时移除 unlisted，补充真实日期、阅读时长与 learning_step。
- Project 可选 `resources: [{label,labelEn,description,descriptionEn,href}]`，用于稳定版本的 Demo 目录和明确标注初稿的配套文章。正文由文章维护，完整代码由独立仓库维护。
- `hohoo-ai-lab` 作为一个 building 项目，三个 Demo 是项目内阶段，不拆成三个项目，不标记为 production。

## 第二阶段实现约定（2026-09-11）

以下是当前实现的增量字段，优先于后文概念示例；不要求回填未知历史值。

- 导航目录：`data/navigation.cjs`；页面入口、Navbar/Footer、搜索快捷导航共用。
- 通用可选字段：`provenance`（author / ai-summary / source-excerpt / paper-abstract / auto-translation / experiment-result）、`lastVerified`、`contentStatus`（current / may-be-outdated / historical）。缺失时隐藏，更新时间不等于核验时间。
- 实验：沿用既有 `planning` 存储值，UI 显示 PLANNED；支持 running / completed / inconclusive / archived。`design.zh/en` 包含 hypothesis、variables.independent/controlled/dependent、dataset、baseline、metrics、successCriteria、risks、reproduce。设计是提案，不是实验结论。
- `experimentLog: [{date,title}]` 仅保存实际发生的执行记录。result / observations / conclusion / limitations 分开；没有结果就不填。
- Project：`architecture: string[]` 使用 CSS 图；可选 screenshots（src/alt/width/height）、decisions（id/title/decision/context/alternatives/why/tradeoffs）、metrics（label/value/evidence）。没有真实证据则不显示。
- `data/build-log.json` 从真实 Git 提交整理：project / commit / date / title。供 Project 与 Changelog 复用；不是部署日志，不编造版本号。
- Paper：number、version（当前从已存 URL 的版本读取）、authors、venue、code、projectPage、readingStatus。`comparison` 可保存 method / task / architecture / retrieval / training / evaluation / code；未实现复杂比较界面。
- Paper 的 `myNotes` 仅供人工填写：author 必须为 Hohoo，readingStatus 必须为 read；learned / surprised / disagree / openQuestions 可选。访客的本地已读状态不能让作者笔记自动出现。
- Reading Inbox：`huhohoo.reading.v2`，`{version:2,saved,read,reading,savedAt}`。从 `hohoo-news-reading-v1` 迁移，保留旧键；没有历史 savedAt 不补造。学习状态仍使用 `huhohoo.learning.v1`，Inbox 通过适配器合并展示。选题尚未发布不能在 Inbox 冒充已读文章。
- Search：构建时生成精简 title/description/type/topic/tags/href/status 索引，当前 Next.js 页面通过 SiteContext 提供给搜索组件。支持 type:paper / type:lab / topic:embodied（embodied-ai 别名）。搜索覆盖标题、摘要与标签，不宣称全文检索。空查询的最近文章与首页复用 writingEntries，只展示真实已发布内容。
- Radar 页面状态使用 q / domain / source URL 参数；未知筛选值回退到全部。列表来源最近收录时间取真实 collectedAt，时间轴仍使用 publishedAt，不冒充工作流运行时间。
- Notes 仍仅发布 status=published 的真实内容。草稿使用现有 `docs/templates/note.md`，不自动创建 Hohoo 已发布笔记。


## 1. Purpose

本文件定义 huhohoo.com 的长期内容类型、Metadata、Front Matter 与内容关系规范。

目标不是一开始建立复杂 CMS，而是让 Markdown / MDX 内容能够：

- 被索引；
- 被搜索；
- 被首页复用；
- 形成学习路线；
- 建立 Related / Prerequisite；
- 进入 Timeline；
- 最终可以被 Ask Hohoo 检索。

原则：

> **Simple schema, rich relationships.**

---

# 2. Content Types

长期内容类型：

```text
doc
blog
note
project
lab
paper
resource
glossary
radar-item
radar-digest
```

其中 Glossary 推荐主要作为“索引数据”，不要为每个 Term 创建大篇重复内容。

---

# 3. Common Fields

所有新内容尽量支持以下公共字段。

> 实际字段需结合 `lib/content` 与 Next.js 内容加载器；旧内容不要求一次迁移。

```yaml
title: string
description: string
slug: string # optional when framework derives it
date: YYYY-MM-DD
updated: YYYY-MM-DD # optional
status: string
domain: string
tags:
  - string
readingTime: number # optional; only when truly managed manually
related:
  - content-id
prerequisites:
  - content-id
```

## 3.1 `title`

必须清楚具体。

推荐：

```text
Spring AI Tool Calling
理解 Embedding：从向量到语义检索
RAG Chunk Size 实验
```

避免：

```text
一些思考
学习笔记
测试
```

## 3.2 `description`

1～2 句摘要，用于：

- SEO；
- Card/List；
- Search；
- Ask Hohoo 内容摘要。

不要与正文第一段机械重复。

## 3.3 `date` / `updated`

- `date`：首次正式发布；
- `updated`：有实质内容更新时修改；
- 小型拼写修复无需制造“更新”。

## 3.4 `domain`

建议稳定枚举：

```text
ai-apps
llm
embodied-ai
engineering
meta
```

可以按实际内容增加，但不要同义词泛滥。

错误示例：

```text
llm
large-language-model
large-model
大模型
```

这些不应同时作为 domain。

## 3.5 `tags`

Tag 用于横向主题。

示例：

```text
rag
agent
spring-ai
java
embedding
transformer
vlm
vla
mcp
```

每篇建议 2～5 个，不追求数量。

---

# 4. Content ID

为了建立跨内容关系，建议为新内容提供稳定 ID。

格式：

```text
<type>:<slug>
```

例如：

```text
note:embedding
note:kv-cache
doc:rag-from-scratch
lab:rag-chunk-size
project:ask-hohoo
paper:attention-is-all-you-need
```

优点：

- 路由未来变化时关系不必依赖 URL；
- Ask Hohoo Citation 更稳定；
- Knowledge Map 更容易生成。

如果当前架构中直接使用 slug 更简单，可以第一阶段只使用 slug，但必须保持唯一和稳定。

---

# 5. Relationship Model

推荐关系：

```yaml
prerequisites:
  - note:embedding
  - note:vector-database

related:
  - lab:rag-chunk-size
  - project:ask-hohoo
```

后续如需求真实出现，可增加语义更明确的关系：

```yaml
projects:
  - project:ask-hohoo
labs:
  - lab:rag-chunk-size
papers:
  - paper:...
```

第一阶段不要把关系 schema 设计得过于复杂。

---

# 6. Status Model

## General

```text
planning
learning
building
experiment
published
archived
```

## Project

```text
planning
building
experiment
production
archived
```

## Lab

```text
planning
running
completed
archived
```

## Paper

```text
to-read
reading
read
```

代码中的 UI Label 可以转换为：

```text
building → Building
completed → Completed
```

内容中只存语义值，不存颜色。

---

# 7. Docs

## Purpose

系统化教程与学习路线核心内容。

建议 Front Matter：

```yaml
---
id: rag-from-scratch
title: RAG From Scratch
description: 从检索、上下文构建到生成，理解 RAG 的完整工作流程。
domain: ai-apps
difficulty: intermediate
status: published
tags:
  - rag
  - retrieval
prerequisites:
  - note:embedding
  - note:vector-database
related:
  - lab:rag-chunk-size
  - project:ask-hohoo
---
```

### Difficulty

稳定使用：

```text
beginner
intermediate
advanced
```

避免：

```text
easy
basic
starter
medium
hard
```

多套并存。

---

# 8. Notes

## Purpose

原子知识，通常围绕一个概念或一个具体问题。

建议长度：

```text
约 300～800 字（不是硬限制）
```

结构建议：

```text
一句话
WHY
HOW
WHEN IT MATTERS
RELATED
```

Front Matter：

```yaml
---
id: note:kv-cache
title: KV Cache
description: KV Cache 通过缓存历史 Token 的 Key/Value，减少自回归生成中的重复计算。
domain: llm
status: published
tags:
  - inference
  - transformer
aliases:
  - Key-Value Cache
related:
  - note:attention
  - note:context-window
---
```

## `aliases`

用于：

- Glossary Search；
- Ask Hohoo Retrieval；
- 同义词匹配。

不要把 Tag 当 Alias 使用。

---

# 9. Glossary

Glossary 的职责：

> 快速查词 + 指向权威站内内容。

建议每个 term 数据：

```ts
{
  term: 'RAG',
  fullName: 'Retrieval-Augmented Generation',
  description: '检索增强生成：先检索相关外部知识，再将其提供给模型生成回答。',
  domain: 'ai-apps',
  aliases: ['检索增强生成'],
  target: 'doc:rag-from-scratch'
}
```

规则：

- description 保持 1～2 句；
- 长解释写 Note / Docs；
- target 优先链接到站内最佳内容；
- 不复制整篇 Note。

---

# 10. Projects

## Purpose

展示“真实做出了什么”。

Project Detail 不应只是 README 镜像。

推荐 Front Matter：

```yaml
---
id: project:ask-hohoo
title: Ask Hohoo
description: 基于 huhohoo.com 已发布内容构建的个人知识库 AI 助手。
date: 2026-09-01
updated: 2026-09-11
status: building
domain: ai-apps
tags:
  - rag
  - spring-ai
  - java
stack:
  - Java
  - Spring AI
  - PostgreSQL
repo: null
demo: null
featured: true
related:
  - doc:rag-from-scratch
  - note:embedding
labs:
  - lab:rag-chunk-size
---
```

## Optional Fields

```yaml
repo: https://...
demo: https://...
featured: true
cover: /img/...
```

只有真实存在时才填写。

## Detail Structure

```text
Overview
Problem
Goal
Architecture
Tech Stack
Decisions
Challenges
Metrics
Lessons
Related
```

### Metrics

Metrics 必须是实测数据。

推荐结构：

```yaml
metrics:
  latencyP50Ms: 820
  latencyP95Ms: 1600
```

不要使用：

```yaml
successRate: 99%
```

除非确实有定义、样本和测量方式。

如果 metrics 复杂，优先写在正文，而不是把 Front Matter 变成数据库。

---

# 11. Labs

## Purpose

Lab 的核心是：

> 一个明确问题 + 一套可复现方法 + 证据 + 有边界的结论。

Front Matter：

```yaml
---
id: lab:rag-chunk-size
title: RAG Chunk Size 实验
description: 比较不同 Chunk Size 对当前知识库检索结果的影响。
date: 2026-09-10
status: running
domain: ai-apps
question: 不同 Chunk Size 如何影响当前数据集上的检索质量？
tags:
  - rag
  - evaluation
  - chunking
related:
  - doc:rag-from-scratch
  - project:ask-hohoo
---
```

不要在实验完成前填写 `completed`。

## Detail Structure

```text
Question
Hypothesis
Setup
Method
Result
Observations
Conclusion
Limitations
Reproduce
Related
```

## Setup

正文中记录：

- Model Version；
- Embedding Model；
- Dataset；
- Parameters；
- Database；
- Hardware（相关时）；
- Date。

## Observation vs Conclusion

必须区分。

示例：

```text
Observation:
在当前 50 条测试问题中，400-token chunk 的 Recall@5 高于 800-token chunk。

Conclusion:
只能说明当前数据集和配置下 400-token 更适合，不代表所有 RAG 系统都应该使用 400。
```

---

# 12. Papers

## Purpose

论文阅读重点是“自己的理解”，不做全文翻译。

Front Matter：

```yaml
---
id: paper:attention-is-all-you-need
title: Attention Is All You Need
description: Transformer 奠基论文阅读记录。
year: 2017
status: read
domain: llm
authors:
  - Ashish Vaswani
  - Noam Shazeer
paperUrl: https://arxiv.org/abs/1706.03762
tags:
  - transformer
  - attention
related:
  - note:attention
---
```

## Detail Structure

```text
Why I Read It
Problem
Core Idea
Architecture
Experiment
Result
Limitation
My Take
Related
```

`My Take` 是这个内容类型的重要价值。

---

# 13. Resources

## Purpose

精选，不求全。

推荐数据结构：

```yaml
id: resource:spring-ai
title: Spring AI
type: framework
description: Spring 生态中的 AI 应用开发框架。
url: https://spring.io/projects/spring-ai
domain: ai-apps
tags:
  - java
  - spring-ai
recommendedFor:
  - Java Developer
  - Spring Developer
why: 与 Spring 体系集成自然，适合作为 Java 开发者进入 AI 应用开发的入口。
related:
  - doc:spring-ai-intro
```

### Type

建议稳定枚举：

```text
course
book
paper
tool
framework
model
blog
github
embodied-ai
```

如果未来出现新类型再增加。

每条必须有 `why` 或等价说明，避免变成网址收藏夹。

---

# 14. Blog

Blog 用于：

- 开发总结；
- 阶段复盘；
- 观点；
- 工具实践；
- 个人随笔。

Blog 不需要被 Learning Path 强行约束。

但可以通过 metadata 关联：

```yaml
related:
  - project:ask-hohoo
  - lab:rag-chunk-size
```

---

# 15. Timeline Event Model

Timeline 可以从内容自动生成，也可以保留少量显式事件。

推荐事件类型：

```text
article
note
lab
project
paper
radar-digest
```

自动生成时：

- 发布时间使用内容 `date`；
- Project 状态变更如果没有真实历史记录，不要反推伪造事件；
- 同一天内容按明确规则排序；
- 单条 `radar-item` 默认不进入 Timeline；
- Daily / Weekly Digest 可作为 `radar-digest` 进入 Timeline。

示意：

```ts
{
  date: '2026-09-11',
  type: 'lab',
  title: 'RAG Chunk Size Experiment',
  href: '/labs/rag-chunk-size'
}
```

---

---

# 15A. AI Radar Content Model

Radar 是外部信息的“信号层”，与 Blog / Note / Doc 分开。

## Source Registry

建议：

```ts
interface RadarSource {
  id: string;
  name: string;
  type: 'official' | 'paper' | 'media' | 'community' | 'release';
  homepage?: string;
  trustLevel: 'primary' | 'high' | 'medium' | 'signal';
  topics: string[];
  enabled: boolean;
  fetchStrategy: 'api' | 'rss' | 'html';
  interval?: string;
  parserVersion?: string;
}
```

Source ID 必须稳定。

## Radar Item

建议核心字段：

```ts
interface RadarItem {
  id: string;
  slug: string;
  title: string;
  originalTitle?: string;

  summary?: string;
  whyItMatters?: string;
  hohoosTake?: string; // only if manually authored

  sourceId: string;
  sourceType: RadarSource['type'];
  sourceUrl: string;
  canonicalUrl?: string;
  authors?: string[];

  publishedAt?: string;
  fetchedAt: string;

  domain: string;
  topics: string[];
  tags: string[];
  language?: string;

  contentHash?: string;
  semanticHash?: string;
  clusterId?: string;

  radarScore?: number;
  relevanceScore?: number;
  authorityScore?: number;
  noveltyScore?: number;
  impactScore?: number;
  trendScore?: number;
  freshnessScore?: number;
  personalRelevanceScore?: number;
  confidence?: number;

  status:
    | 'fetched'
    | 'normalized'
    | 'duplicate'
    | 'rejected'
    | 'review'
    | 'approved'
    | 'published'
    | 'archived';

  related?: string[];

  aiGenerated?: boolean;
  aiModel?: string;
  promptVersion?: string;
  parserVersion?: string;

  createdAt: string;
  updatedAt: string;
}
```

### `hohoosTake`

禁止由自动摘要流程填充。只有用户本人实际撰写/确认后才能存在。

### `publishedAt` vs `fetchedAt`

必须分开：

- `publishedAt`：来源原始发布时间；
- `fetchedAt`：Radar 首次发现/抓取时间。

如果来源没有可信发布时间，可以只保留 `fetchedAt`，不得猜测。

## Event Cluster

同一事件多来源聚合：

```ts
interface RadarCluster {
  id: string;
  canonicalTitle: string;
  summary?: string;
  primaryItemId: string;
  itemIds: string[];
  topics: string[];
  firstSeenAt: string;
  lastSeenAt: string;
  importance?: number;
}
```

Primary Item 优先选择：

1. 官方 Primary Source；
2. 原始论文 / 官方仓库；
3. 高可信来源；
4. 其他覆盖。

## Radar Score

概念上拆分：

```text
Relevance
Authority
Novelty
Impact
Trend
Freshness
Personal Relevance
```

具体权重应放配置，不写进内容文件。

UI 只在真实需要时展示结果，不需要把内部所有分数暴露给用户。

## Radar Topic Domain

一级推荐稳定枚举：

```text
models
agents
ai-coding
rag
multimodal
embodied-ai
research
infra
product
open-source
```

公司、模型、框架名称进入 tags。

## AI Summary Contract

AI 处理层应优先输出结构化字段：

```ts
interface RadarSummaryOutput {
  normalizedTitle: string;
  summary: string;
  whyItMatters?: string;
  domain: string;
  topics: string[];
  tags: string[];
  confidence: number;
}
```

LLM 不得决定发布目标、运行 Shell、读取 Secret 或修改系统配置。

## Radar Digest

```ts
interface RadarDigest {
  id: string;
  type: 'daily' | 'weekly';
  periodStart: string;
  periodEnd: string;
  itemIds: string[];
  sections: {
    topic: string;
    itemIds: string[];
    summary?: string;
  }[];
  status: 'draft' | 'published' | 'archived';
  publishedAt?: string;
}
```

Digest 可以进入 Timeline。单条 Item 默认不进入。

## Paper Signal → Papers

Radar 中发现论文后，允许显式转为：

```text
paper:<slug>
```

转换时保留来源关系，例如：

```yaml
related:
  - radar:<signal-id>
```

但 Paper Note 仍需要用户真实阅读内容，不能直接把 AI 摘要冒充为阅读笔记。

## Related Knowledge

Radar 可以显式关联：

```text
doc:*
note:*
lab:*
project:*
paper:*
```

建议关系语义：

```text
related
informed-by
follow-up
```

第一阶段仍可统一使用 `related`，不要过早复杂化。

---

# 16. Learning Path Model

推荐每个 Learning Item：

```ts
{
  id: 'doc:rag-from-scratch',
  track: 'build',
  order: 4,
  difficulty: 'intermediate',
  prerequisites: ['note:embedding'],
  content: 'doc:rag-from-scratch'
}
```

Track：

```text
build
understand
explore
```

映射：

```text
build      → AI Applications
understand → LLM
explore    → Embodied AI
```

学习状态属于**用户本地状态**，不要写入内容文件：

```text
not-started
reading
completed
saved
```

---

# 17. Local Progress Schema

推荐：

```ts
interface LearningProgressV1 {
  version: 1;
  items: Record<string, {
    status: 'reading' | 'completed';
    updatedAt: string;
  }>;
  saved: string[];
  lastOpened?: string;
}
```

Storage Key：

```text
huhohoo.learning.v1
```

升级 schema 时：

- 新建 `v2`；或
- 提供 migration；
- 不假设旧 localStorage 永远合法。

---

# 18. Related Content Resolution

Related 的解析顺序建议：

1. 显式 `related`；
2. `prerequisites`；
3. 同主题 metadata；
4. 最后才做自动推荐。

不要仅凭同 Tag 随机推荐三个内容。

Related UI 需要显示内容类型：

```text
NOTE
Embedding

LAB
Chunk Size Experiment

PROJECT
Ask Hohoo
```

---

# 19. Knowledge Map Data

第一阶段可由内容关系转换：

```ts
Node {
  id
  type
  title
  domain
  href
}

Edge {
  source
  target
  relation: 'prerequisite' | 'related' | 'used-by' | 'informed-by'
}
```

不要在 Knowledge Map 单独维护内容标题和 description 的第二份副本。

图谱数据应该从内容 registry / metadata 派生。

---

# 20. Ask Hohoo Indexing Contract

为了未来 RAG，每个可索引内容建议最终能导出：

```ts
interface SearchDocument {
  id: string;
  type: ContentType | 'radar-item' | 'radar-digest';
  title: string;
  description?: string;
  url: string;
  domain?: string;
  tags: string[];
  text: string;
  updated?: string;
  publishedAt?: string;
  sourceUrl?: string;
  sourceType?: string;
  freshness?: 'evergreen' | 'current';
}
```

Chunk 后每块至少保留：

```ts
interface SearchChunk {
  chunkId: string;
  documentId: string;
  text: string;
  headingPath?: string[];
  url: string;
  title: string;
}
```

这样 Citation 可以映射回：

```text
Document → Heading → URL
```

不要把向量数据库 ID 作为用户可见 Citation。

Ask Hohoo 默认索引长期 Published Knowledge。Radar 建议使用独立索引/namespace 或至少保留 `freshness=current`，只有涉及最新动态的问题再参与检索，避免短期资讯覆盖长期知识。

---

# 21. Search Contract

站内 Search 最终应能返回：

```text
Docs
Blog
Notes
Projects
Labs
Papers
Resources (optional)
Radar
```

每个 Result 至少需要：

```text
type
title
description/url
```

Search UI 不应暴露底层内容目录结构。

---

# 22. Filename / Slug Naming

建议：

```text
kebab-case
```

例如：

```text
rag-from-scratch.mdx
kv-cache.mdx
rag-chunk-size.mdx
ask-hohoo.mdx
```

避免：

```text
RAG最终版2.mdx
学习笔记-new.mdx
test1.md
```

Slug 一旦公开，尽量保持稳定。

---

# 23. Content Directory

实际目录以当前项目能力为准。

如果需要新增内容目录，可考虑：

```text
content/
├── notes/
├── projects/
├── labs/
├── papers/
├── resources/
└── radar/ # only if radar is file-backed; DB/API-backed is also acceptable
```

或者继续使用现有内容数据层，按内容类型聚合。

**不要仅因为本文件示意而立即重构目录。**

Codex 必须先评估：

- 当前内容插件；
- 路由；
- Sidebar；
- Search；
- Build；
- Front Matter 解析方式。

然后选最小改造方案。

---

# 24. Validation Rules

开发内容 registry / parser 时必须检查：

- ID 唯一；
- Slug 不冲突；
- `related` 目标存在；
- `prerequisites` 目标存在；
- 状态值有效；
- Domain 值有效；
- 日期格式有效；
- 外链格式有效；
- `featured` 不应导致首页空白错误；
- Radar `sourceId` 必须存在；
- Radar `sourceUrl` 必须有效；
- `hohoosTake` 不得由自动处理流程生成；
- `publishedAt` 与 `fetchedAt` 不得混淆；
- Radar Item 的 AI Summary 必须可追溯到来源。

如果现有架构适合，可以增加轻量类型校验；不要为几个 Markdown 文件自建复杂 schema 服务。

---

# 25. Content Creation Templates

## New Note

```yaml
---
id: note:<slug>
title: <Title>
description: <One sentence>
domain: llm
status: published
tags: []
related: []
---
```

正文：

```md
## 一句话

## 为什么重要

## 如何工作

## 什么时候需要关注

## Related
```

## New Project

```yaml
---
id: project:<slug>
title: <Title>
description: <Problem / outcome>
date: YYYY-MM-DD
status: building
domain: ai-apps
tags: []
stack: []
repo: null
demo: null
featured: false
related: []
labs: []
---
```

## New Lab

```yaml
---
id: lab:<slug>
title: <Title>
description: <Experiment summary>
date: YYYY-MM-DD
status: planning
domain: ai-apps
question: <Question>
tags: []
related: []
---
```

## New Radar Item（通常由 Pipeline 生成，不建议手写）

```yaml
---
id: radar:<id>
title: <Normalized title>
sourceId: <source>
sourceUrl: <url>
publishedAt: YYYY-MM-DDTHH:mm:ssZ
fetchedAt: YYYY-MM-DDTHH:mm:ssZ
domain: models
topics: []
tags: []
status: published
aiGenerated: true
related: []
---
```

`hohoosTake` 不属于自动模板。

## New Paper

```yaml
---
id: paper:<slug>
title: <Paper title>
description: <Why it matters>
year: 2026
status: to-read
domain: llm
authors: []
paperUrl: <URL>
tags: []
related: []
---
```

---

# 26. Content Review Checklist

发布新内容前：

- [ ] 类型选对了吗？应该是 Note 还是 Doc？Lab 还是 Project？
- [ ] Title 是否具体？
- [ ] Description 是否可独立理解？
- [ ] Domain 是否使用已有枚举？
- [ ] Tags 是否精简？
- [ ] Related 是否真实相关？
- [ ] Prerequisite 是否真的需要先学？
- [ ] 是否存在虚假数据？
- [ ] Lab 是否区分 Observation / Conclusion？
- [ ] Project 是否说明 Problem / Decision / Lesson？
- [ ] Paper 是否包含自己的理解，而不是长篇翻译？
- [ ] Resource 是否解释 Why I Recommend？
- [ ] URL / slug 是否适合长期保持？
- [ ] Radar 是否显示 Primary Source？
- [ ] Radar AI Summary 是否和人工观点分开？
- [ ] 同一事件是否已经聚类/去重？
- [ ] Radar Item 是否误进了 Blog / Note / Timeline？

## 2026-09 Locale 与翻译 metadata

正文保持既有原生目录；`data/localization.json` 只维护源及译文版本关系。状态与字段、revision 计算和缺失回退见 `docs/I18N.md`。统一 Articles 只聚合当前语言 published 的 doc/note/paper/blog；Radar 信号、论文摘要导读和 planned 内容不进入原创发布流。

## Next.js 内容适配（2026-09-12）

apps/web/scripts/content.mjs 从同一内容源生成三语言路由、文章 HTML/目录、内容与学习索引、Radar 和 RSS。复用原内容校验、翻译清单和 Radar 来源/去重规则，不改变内容状态或自动生成文章。正文 HTML 经白名单清理，仓库现有 TopicLanding / NewsDigest 显式映射为组件；外部 RSS 不作为 MDX 执行。

## 阅读偏好与证据展示（2026-09-20）

本机阅读宽度保存于 `huhohoo.reader.v1`：`{version:1,width:"standard"|"wide"}`。无记录、损坏或未知版本回退标准宽度；存储失败仅在本次访问生效。该偏好不进入作者内容、统计或跨设备同步。

项目界面预览不产生新的内容记录；运行摘录、首页摘句、教程实践对照复用已发布 Java 教程中的真实记录，不能独立标为新实验或新结论。项目过程导航来自既有 sections，截图仅从既有 screenshots 元数据生成。

## 对话记忆实验室证据（2026-09-22）

`apps/web/lib/memory-lab.mjs` 保存作者提供的三轮控制台摘录与当次 Token 用量。来源为已发布 Java 首篇；UI 保留原始中文，并翻译说明文字。消息列表按控制台记录还原，不能标成完整网络请求。

裁剪模式从同一历史按原顺序选择消息；当前问题始终保留，事实检查仅针对固定记录中的 Java 字符串。不预测答案，不显示历史 Token 作为裁剪请求的估算。导出的 v1 请求封套带 `execution: not-executed`；没有模型调用、存储或用户标识。不进入正式 Lab 结果索引。

## Notes 正文与来源（2026-09-22）

`data/notes.json` 使用 published 条目形成可阅读笔记，分支审阅与上线分开。每篇 sections 为 heading / headingEn / headingTw 与 zh / en / tw；sources 使用 href / label / labelEn / labelTw；related 继续使用真实内容 ID。

`editorialOrigin: ai-assisted-reference` 必须展示 AI 协助资料整理说明，不等于作者个人实测或已人工审阅观点。notes.json 的三语言共存，现有 manifest 以同一文件的 SHA256 跟踪完整性，任意修改后须重新检查对应译文再同步 revision。非中文只在翻译状态为 AI_TRANSLATED 或 REVIEWED 时显示正文，缺失译文沿用原提示。

## 教学交互目录

apps/web/lib/workshop-catalog.mjs 为工作台问题、三语言任务说明、领域、标签和关联入口的单一来源。type:workshop 只进入搜索，不进入原创文章/研究成果索引。URL 使用 /build?tool=<id>#workbench，兼容原有三个 desk 锚点。failure-lab.mjs 是确定性的本地状态机，模拟数据与真实 memory-lab 运行摘录分开。

## 实践文章与原始证据（2026-09-28）

正文以固定Git提交关联独立工程与真实记录。实验由AI在授权下执行时，应明示执行者、环境和证据边界，不声称作者已复现或审校。失败、超时与离线fixture分开；过程影片来自实际运行。

Markdown原生video只允许 `/media/practice/<kebab-name>.mp4`，poster只允许同目录PNG/WebP；构建时固定controls、preload=none、playsinline及宽高，拒绝外部播放器和自动播放属性。无声视频提供相邻文字替代及原始证据链接。项目正文仅在翻译manifest可用时展示对应译文，三语段落与资源使用现有sections/resources字段维护。

## 正文段落检索与引用（2026-11-12）

`sectionSearchUrl` 指向当前语言按需读取的哈希JSON。条目保留 `id/documentId/title/heading/href/type/topic/text/contentHash`，从同一已清理文章正文与实际h2/h3锚点派生，不另维护正文副本。范围限已发表教程与随笔，排除缺失语言回退、入口、计划、资讯、代码块和表格。

搜索暂存（2026-11-12，本地待审阅）只用当前文档的浏览器内存，仅保留一份带locale标识的非空`query/mode`，最多180字符及`titles|passages`两种范围。不写入localStorage、sessionStorage、Cookie、网址或服务端，不形成历史列表，不进入背包备份；刷新或独立打开页面即从空状态开始。关闭、站内软导航后重开可继续当前搜索；“清空”移除草稿并重置关键词和范围。现有语言下拉使用完整页面导航，因此切换语言也清除暂存，不承诺跨语言恢复。SSR包装函数不读写访客草稿，搜索按locale重新挂载，避免向不同语言显示旧关键词。

含原生details的正文增加可选`context`，值为原summary文本，嵌套时按外到内以换行连接；`text`以`context + 换行`开头，后接解答正文。问题与答案不合并到折叠区外或其他题目，长答案每块重复原题，包含原题后的总长仍最多900字符；上下文本身超出预算则明确报错，避免循环或静默删除。标题只显示、不独立充当解答，代码/表格/脚本仍排除。浏览器校验前缀一致后，单列原题与答案短摘录，复制引用仍保留完整`text`并对其计算指纹；旧无context条目继续兼容。它不改变冻结v1样本、问题与排序算法。

段落ID由文档ID与 `SHA-256(href + 换行 + text)` 前20位组成；`contentHash` 为完整文本的SHA-256。无关文章不得导致编号变化。引用保留完整文本、出处、索引快照和指纹；快照不承诺永久保留，指纹不能证明事实或引用支持。浏览器问题不发送到模型，词项候选不得标成生成答案。

完整摘录核对（2026-11-12，本地待审阅）：每条正文候选可展开查看索引中原有的完整`text`，保留折叠练习原题、换行、关键词高亮及原文小节链接。短预览继续截取，不把完整索引块称作完整文章或额外上下文；展开内容不调用模型、不重新请求或拼接邻块，不改变候选次序、文本、ID或引用指纹。复制引用仍使用同一完整文本。展开状态只属于当前结果视图，不保存为访客记录。

评估语料与公开索引分开：`tests/fixtures/section-search-corpus-v1.json`保存原513块，按原`corpusHash`校验，不随正文更新覆盖。默认评估复跑该语料，`--live`使用当前语料写入独立的`section-search-evaluation-current.json`，不覆盖历史结果或伪称新的独立评测。新问题、算法和标注条件应另外版本化；解释评估问题的RAG文章仍排除在评估证据之外。

MDX组件导入仅能在代码围栏外移除。Java、JavaScript等示例的导入是可执行代码的一部分，必须完整保留到渲染正文与复制结果。

## 文章代码复制回退（2026-11-12，本地待确认）

正文复制使用渲染代码块的完整 `textContent`，视觉折叠不截断复制内容。自动写入剪贴板失败时，`CodeCopyDialog` 只读显示同一份完整代码并自动选中，交给读者使用系统复制操作；不绕过浏览器权限、不上传代码、不新增存储。原生对话框支持关闭和 Escape，返回当前代码按钮焦点；切换文章或语言时清空回退状态。自动复制成功时保持原有反馈，不显示额外面板。

## 失效地址的阅读恢复（2026-11-12，本地待确认）

全局404保留原生404状态、`noindex`与现有品牌样式，标题为`404 · Hohoo`。搜索采用GET表单，把`q`交给现有`/articles`查询解析，不建立第二份索引或建议服务。浏览器挂载后沿现有语言前缀提交；全局404为单份静态HTML，未运行JavaScript时仍是中文及默认文章入口，不将其描述成按请求服务端翻译。文章筛选与排序继续沿用原URL协议。

`writing.empty`统一说明“没有找到匹配的已发表文章”，建议调整关键词或清除条件，不将关键词无匹配归因为语言缺失、文章未发表或研究方向错误。

## 历史教程的本地整合补充（2026-11-12）

Java日志与连接取消教程保留原发表日期、固定提交与旧崩溃证据，在更新日期下追加三语整合参考。未提交的配套代码不得伪造固定GitHub链接；应明确本地分支、所需代码和旧提交不包含的新目录。离线HTTP fixture、预置历史、新增提交、受控时钟和实际模型调用分别描述，不能合并为成功率或标为完整在线产品。

连接取消补充区分提交资格、Socket归属、读取退出与远端工作。继续门下的100ms观察只描述固定交接，不记作延迟分布或SLA；独立finally信号与线程结束检查不能用Future状态代替。复用解析器的修订版与旧实验固定版分别链接，不改写旧测量。

## 文章内的主线与专题位置（2026-11-12）

路线位置从`data/learning-paths.json`的chapters与当前语言已发表learning-index派生：主线显示当前位置/可读主线总步数，专题只显示选读身份。文末主线相邻文章及下一篇使用相同顺序；专题继续使用明确的followUps，不把steps数组相邻条目当先修或下一步。先修关系仍单独展示，主线推荐不替代它。

位置编号不改原文标题中的系列编号，不迁移稳定step ID，也不表示作者研究完成度。未发表或不可用条目不获得阅读序号。手机上的位置标签整体换行，避免分母与分子拆开。
