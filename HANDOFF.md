# 交接说明 · 2026-12-30

> 给明天的自己，或另一台电脑上的 AI 助手：先读这份，再读 [使用说明](README.md)。准备发布或长期维护时看 [发布、使用与维护指南](GUIDE.md)。用户已于 2026-12-31 要求并授权上线；目前使用 GitHub Pages 免费地址，尚未绑定自定义域名。

## 一句话背景

用户想要一个类似 [blog.seekdoor.me](https://blog.seekdoor.me/) 的个人网站：既是公开记录文章和图片的网络空间，也是自己会反复回看的“个人财富宝库”，并希望展示给更多人。用户要求**先简单、快速做出试验样品，关键部分询问意见，一点一点来**。

2026-12-29 晚第一版样品已交付。2026-12-30 用户提出并完成了第一轮内容结构调整：站点改名，并新增「说说」「关于世界的另一种可能」两个栏目。2026-12-31 已通过 GitHub Pages 正式上线到免费地址。

用户已表示满意，想先在本地使用一段时间感受节奏，并保留以后升级更新的可能性。2026-12-30 晚补充了 `GUIDE.md`（发布、使用与维护指南）和一份**尚未启用**的 GitHub Pages 自动部署配置 `.github/workflows/deploy-pages.yml`；没有上传任何内容，没有创建或登录任何账号，没有上线。

## 2026-12-31 已上线（重要）

- **公开网址**：<https://myelsa-2023.github.io/Christiiina_website_v1.0/>
- **GitHub 仓库**：<https://github.com/MyElsa-2023/Christiiina_website_v1.0>（公开仓库，`main` 分支）
- **实际项目根目录**：`D:\DeepSeekWorkspace_list\DeepSeekWorkspace1_26.12.29\my-site`（`.git` 已整理到 `my-site` 根目录；之前误建的嵌套副本 `my-site\Christiiina_website_v1.0` 已核对一致后删除，不要再找它）。
- **发布方式**：GitHub Actions。仓库已推送 `.github/workflows/deploy-pages.yml`；GitHub 仓库 Settings → Pages → Build and deployment → Source 已设为 **GitHub Actions**。工作流会在推送到 `main` 时自动执行 `python site.py build` 并把 `dist/` 发布到 Pages。
- **历史记录**：`022e162 Initial commit`（GitHub Desktop 建仓库时只含 `.gitattributes`）→ `085bdeb 发布网站 v1.0：初始公开版本`（55 个网站文件）→ `646dee3 设置正式公开地址并重新生成站点`（`base_url` 与重新生成的 `dist/`）。第一次 Actions 运行失败是因为 Pages 尚未启用；启用 Pages 后第二次运行（run 52895563833）build 与 deploy 全部成功。
- **已做的公网验证（2026-12-31）**：首页、文章、说说、影像、鉴赏列表、两篇鉴赏详情、关于页、`feed.xml`、`sitemap.xml`、`robots.txt`、CSS/JS 与图片均返回 HTTP 200；线上 canonical、og:url 已指向真实 GitHub Pages 地址。
- **日常更新方式**：只编辑 `my-site/content/`（或 `assets/`、`site.py`）→ 本地运行 `preview.cmd` 检查 → 运行 `build.cmd` 重新生成 `dist/` → 在 GitHub Desktop（当前打开的就是 `my-site` 仓库）填写 Summary → Commit to main → Push origin → 等待 GitHub Actions 自动部署。不要直接改线上或 `dist/` 作为原稿。
- **尚未完成 / 仍可继续**：`content/site.json` 的 `author` 仍是占位署名；`demo_notice` 仍开启（顶部样品提示条还在）；所有示例内容仍是示例；尚未绑定自定义域名，也尚未设置自定义 404 页。若绑定域名，需同时更新 `base_url` 并重新构建、提交、推送。

## 本轮（2026-12-30）已完成

- 站名由「拾光集 / SLOW ARCHIVE」改为 **「某一般路过的灵质空间 / LINGZHI SPACE」**。
  - 已同步到 `content/site.json` 的 `name`、`latin`、`description`，以及 `content/about.md` 中提到旧站名的一句。
  - 页头、页脚、标题、RSS、结构化数据里的站名都由 `site.json` 自动生成。
- 新增 **「说说」** 栏目（`notes.html`）。
  - 定位：兼有文字和图片的短记录流，用来代替日志空间。
  - 数据在 `content/notes.json`：每条有 `id`、`date`、可选 `time`、`text`（支持常用 Markdown）、0~多张 `images`、可选 `tags`。
  - 页面为按日期/时间倒序的时间线卡片；图片接入现有灯箱；每条有固定锚点 `notes.html#note-<id>`。
  - 首页新增「说说」区块，自动展示最新两条。
- 新增 **「关于世界的另一种可能」** 鉴赏栏目（`world.html`）。
  - 定位：动漫与影视作品的鉴赏评论。
  - 原稿在 `content/reviews/*.md`，front matter 在文章字段基础上增加必填 `work`（作品名）和 `kind`（动画/电影/剧集等类型）。
  - 列表页支持按类型筛选、搜索作品名/标题/摘要/标签、清除筛选；每篇有独立详情页 `world/<slug>.html`，带目录、标签、上一篇/下一篇。
  - 首页新增该栏目推荐区，自动展示最新两篇。
- 导航、页脚都已加入两个新栏目；关于页的站点名片统计改为「文章 / 说说 / 影像 / 鉴赏 / 始于」，并补了两条栏目说明；RSS 同时收录文章与鉴赏；sitemap 加入 `notes.html`、`world.html` 与全部鉴赏详情页。
- 原有 3 篇文章、6 张示例插画和整体视觉风格未改动；仅对关于页做了与新栏目一致的最小更新。
- 新增示例内容（均为演示用，之后可替换）：
  - `content/notes.json`：4 条说说，覆盖纯文字、单图、双图三种形式。
  - `content/reviews/001-frieren-goodbye.md`（动画《葬送的芙莉莲》）、`content/reviews/002-perfect-days.md`（电影《完美的日子》）。
- 样式在 `assets/styles.css` 末尾新增扩展段；响应式页头在 ≤900px 改为两行（品牌+主题按钮一行，导航一行），≤420px 微调字号；已测试 360px 下导航仍单行且不溢出。

## 当前文件位置

当前工作目录：`D:\DeepSeekWorkspace_list\DeepSeekWorkspace1_26.12.29`

```text
DeepSeekWorkspace1_26.12.29/
└─ my-site/                    完整的可继续编辑项目
   ├─ preview.cmd              重新生成并打开本地预览
   ├─ build.cmd                只重新生成 dist/
   ├─ site.py                  生成器（零第三方依赖）
   ├─ content/                 所有文章、说说、鉴赏、图片、站点设置
   │  ├─ site.json
   │  ├─ about.md
   │  ├─ gallery.json
   │  ├─ notes.json            新增：说说
   │  ├─ posts/                3 篇示例文章
   │  ├─ reviews/              新增：2 篇示例鉴赏
   │  └─ images/               6 张示例 SVG 插画
   ├─ assets/                  styles.css、app.js、favicon.svg
   ├─ dist/                    已生成、可直接部署的静态网站
   ├─ screenshots/             当前样品的桌面/手机预览截图
   ├─ README.md                使用说明
   └─ HANDOFF.md               本文件
```

备份 zip 是昨晚的旧版本，未包含本轮改动；如需打包，请重新压缩当前的 `my-site`。

## 现在怎么打开

- 当前会话已启动本地预览：<http://127.0.0.1:4173/>（仅监听本机）。
- 若预览已停止，双击 `my-site/preview.cmd` 即可重新生成并启动；也可以运行 `python site.py preview --port 4173`。
- 只想重新生成、不启动预览：运行 `build.cmd` 或 `python site.py build`。要求 Python 3.9+。
- 如果只想立刻浏览，直接打开 `dist/index.html` 也可以（交互脚本不依赖服务器）。

## 本轮验证记录（2026-12-30）

- 生成成功：3 篇文章、4 条说说、2 篇鉴赏、6 张影像。
- 所有页面与资源本地访问返回 200：首页、文章、说说、影像、鉴赏列表、两篇鉴赏详情、关于、RSS、sitemap、CSS/JS、图片。
- 无头 Edge 实测通过：
  - 鉴赏页按「动画」「电影」筛选、搜索作品名「芙莉莲」、无结果空状态与清除筛选；
  - 文章页搜索与标签筛选（原有功能回归正常）；
  - 说说页 4 条卡片、3 个图片灯箱触发器，灯箱打开/下一张/关闭正常；
  - 影像页筛选与重置正常；
  - 主题切换并可记忆（light → dark → light）；
  - 1440 / 1024 / 900 / 768 / 390 / 360 六个宽度下，7 类页面均无横向溢出，导航链接都在视口内。
- 浅色/深色桌面与手机截图已人工查看；首页、说说、鉴赏列表、鉴赏详情、关于页版式正常。

## 占位符与未完成事项

- `content/site.json` 的 `base_url` 已设置为实际使用的 GitHub Pages 地址 `https://myelsa-2023.github.io/Christiiina_website_v1.0`；以后绑定自定义域名时需改为新域名并重新生成、提交、推送，否则 RSS、sitemap、canonical 和分享链接仍会指向旧地址。
- `content/site.json` 的 `demo_notice` 仍开启，顶部样品提示条存在；替换完示例内容后改成空字符串 `""`。
- `author` 仍是占位署名「一位正在整理生活的人」；站名已定，但作者名/昵称、简介、头像等尚未提供。
- 文章、说说、鉴赏（含作品评论正文）、影像、关于页都是示例内容；鉴赏用的封面仍是现有 SVG 插画，不是真实作品海报（注意版权，替换真实内容时建议用自己拍摄/制作的图片或合法引用）。
- 尚未公网部署；没有域名、部署平台配置或账号授权。
- 尚未实现：评论/留言、访问统计、订阅邮件、网页后台、图片压缩/水印/EXIF 清理、多语言、文章分页、自定义 404 页、说说单独详情页与分页、说说/鉴赏的 RSS 分频道。
- 生成器目前仍要求至少保留一篇文章；`notes.json` 可以为空数组，`reviews/` 可以为空目录。

## 已询问用户、仍待确认的问题

1. **署名与简介**：站名「某一般路过的灵质空间」已定；作者名/昵称、一两句简介、是否保留现在的匿名署名？
2. **风格与定位**：暖纸色/宋体/陶土橙继续保留，还是随着更有趣的站名调整？网站整体更偏哪种定位？
3. **上线**：之后是否发布公网？有无想用的域名或 GitHub / Vercel / Cloudflare 等平台？提醒用户暂时不需要提供密码或密钥。

## 下一步建议

1. 先听用户对本站新栏目（说说、鉴赏）的反馈：字段、展示方式、是否需要说说/鉴赏分页或独立 RSS、鉴赏是否需要评分/作品年份/海报等。
2. 内容改动优先修改 `content/` 下的 `site.json`、`notes.json`、`reviews/`、`posts/`、`gallery.json`、`about.md` 与 `images/`；改完运行 `build.cmd` 或 `preview.cmd`。
3. 若用户确认，再替换示例内容与作者信息；替换真实照片后检查图片比例、封面裁切和分享图格式（社交分享更适合 JPG/PNG/WebP）。
4. 若要上线，先确认域名与平台，再配置部署；部署后检查 canonical、RSS、sitemap、404、图片加载和手机端。**未得到用户明确指令前不要部署。**
5. 评论、统计、后台等新功能等关键问题确定后逐项再加，保持“简单、无外部依赖、内容归自己”的方向。

## 技术备忘

- 写作格式：Markdown；支持标题、段落、粗体/斜体、删除线、链接、图片、引用、有序/无序列表、行内代码、代码块、分隔线；暂不支持表格、嵌套列表与直接写 HTML。
- 文章 front matter 字段：`title`、`slug`、`date`（YYYY-MM-DD）、`category`、`tags`、可选 `cover`、`summary`、`pinned`、`draft`。
- 鉴赏 front matter 字段：`title`、`slug`、`date`、`kind`、`work`、`tags`、可选 `cover`、`summary`、`draft`。
- 说说：`content/notes.json` 的 `items`，字段 `id`、`date`、可选 `time`、`text`、可选 `images`（路径字符串或 `{src, caption, alt}` 对象）、可选 `tags`。
- 生成器命令：`python site.py build`；本地预览：`python site.py preview --port 4173`。
- 生成器会先清空 `dist/` 再重建；不要直接改 `dist/`。
- 鉴赏类型 `kind` 同时自动加入该篇 `tags`（排在最前），并生成列表页筛选项；文章标签仍指向 `archive.html?tag=...`，鉴赏标签目前只展示、不跳转。
- `feed.xml` 合并文章与鉴赏，最多 30 条；`sitemap.xml` 包含静态页、文章、鉴赏详情。
- 样式扩展都集中在 `assets/styles.css` 末尾的「栏目扩展」段；头部长站名适配也在其中。

## 环境备注（这台电脑）

- 会话工作区路径：`D:\DeepSeekWorkspace_list\DeepSeekWorkspace1_26.12.29`；原电脑路径为 `C:\Users\20373\DeepSeekWorkspace1`。
- 本机保留了 DeepSeek Harness 自带 Python，`preview.cmd` / `build.cmd` 会优先使用它。
- 本地预览仍只是本机静态服务器；真正上线由 GitHub Actions 在推送 `main` 后构建并发布到 GitHub Pages。
- GitHub Desktop 已登录账号 `MyElsa-2023`，当前仓库为 `my-site`。SSH/账号等敏感信息不要写入项目文件。
