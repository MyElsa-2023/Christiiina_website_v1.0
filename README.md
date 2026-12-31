# 某一般路过的灵质空间 · 样品与使用说明

这是一个不依赖第三方库的静态个人网站样品：文章、说说、影像、动漫与影视鉴赏以及站点信息都保存在本地的 `content/` 目录里，运行一个小脚本就能生成完整的公开网站。

**线上地址（2026-12-31 起）**：<https://myelsa-2023.github.io/Christiiina_website_v1.0/>

站名已经改为「某一般路过的灵质空间」。目前的三篇文章、四条说说、两篇鉴赏、六张图和「关于」页内容仍是示例，等确定真正的内容后可以逐个替换。

隔天继续或换电脑前，先看 [交接说明](HANDOFF.md)：里面记录了当前进度、占位符、待确认问题和下一步建议。

准备发布、绑定域名或长期维护时，请看 [发布、使用与维护指南](GUIDE.md)。

## 预览一眼

![首页桌面端预览](screenshots/home-desktop.png)

![手机首屏预览](screenshots/home-mobile.png)

更多截图：[说说](screenshots/notes-desktop.png) · [关于世界的另一种可能](screenshots/world-desktop.png) · [影像页](screenshots/gallery-desktop.png) · [文章内页](screenshots/article-desktop.png)

## 先看样品

当前预览地址：<http://127.0.0.1:4173/>

以后想再次打开：

1. 双击 `preview.cmd`。
2. 脚本会重新生成网站、启动本地预览，并在浏览器中打开 <http://127.0.0.1:4173/>。
3. 看完后，在黑色窗口中按 `Ctrl+C` 停止预览。

如果预览已经在运行，再次双击 `preview.cmd` 会先重新生成最新内容，再直接打开现有预览，不需要先停止旧窗口。

`preview.cmd` 会自动寻找这台电脑上 DeepSeek Harness 自带的 Python；如果找不到，则使用系统里的 `py -3` 或 `python`。也可以手动运行：

```powershell
python site.py preview --port 4173
```

需要 Python 3.9 或更新版本。只想重新生成网站、不打开预览时，运行 `build.cmd` 或 `python site.py build`。

## 里面有什么

| 页面 | 作用 |
| --- | --- |
| 首页 | 个人介绍、置顶与最近文章、最新说说、影像精选、鉴赏推荐、站点入口 |
| 文章 | 全部文章，可按标签筛选，也可搜索标题、摘要与标签 |
| 说说 | 短文字与图片组成的轻量记录流，按时间倒序排列，文字与图片可以放在同一条里 |
| 影像 | 图片瀑布流，可按类别筛选，点击可放大查看 |
| 关于世界的另一种可能 | 动漫与影视鉴赏列表，可按动画、电影等类型筛选，也可搜索作品名、标题与标签 |
| 关于 | 自我介绍与站点名片 |
| 文章 / 鉴赏内页 | 正文、自动目录、代码复制、上一篇/下一篇、相关标签 |

同时包含：手机端适配、深浅色切换（会记住选择）、RSS、站点地图、基础 SEO 信息、文章结构化数据、键盘跳转、图片灯箱与打印样式。页面不加载外部字体、统计脚本或追踪代码。

## 目录说明

```text
my-site/
├─ preview.cmd          一键生成并预览
├─ build.cmd            只生成网站
├─ site.py              生成器
├─ content/
│  ├─ site.json         站名、文案、域名等设置
│  ├─ about.md          「关于」页正文
│  ├─ gallery.json      影像标题、类别与说明
│  ├─ notes.json        说说：短文字、图片与标签
│  ├─ posts/            文章原稿（Markdown）
│  ├─ reviews/          动漫与影视鉴赏原稿（Markdown）
│  └─ images/           图片文件
├─ assets/
│  ├─ styles.css        全站样式
│  ├─ app.js            交互脚本
│  └─ favicon.svg       站点图标
├─ screenshots/         当前样品的预览截图
├─ GUIDE.md             发布、使用与维护指南
├─ .github/workflows/   GitHub Pages 自动部署配置（启用后才生效）
└─ dist/                生成出来的网站，用来部署
```

不要直接修改 `dist/` 里的文件，因为每次生成都会重新创建它。要改内容，请改 `content/`、`assets/` 或 `site.py`。

## 换成你自己的内容

### 1. 改站名、文案和域名

打开 `content/site.json`，修改这些字段：

| 字段 | 含义 |
| --- | --- |
| `name` | 站点中文名，目前是「某一般路过的灵质空间」 |
| `latin` | 站名下方的英文小字，目前是 `LINGZHI SPACE` |
| `tagline` | 一句话标语，用于标题与页脚 |
| `description` | 站点简介，用于搜索引擎与 SEO |
| `author` | 作者名，用于文章元数据和 SEO |
| `base_url` | 网站公开后的完整地址，例如 `https://example.com`，结尾不要加斜杠 |
| `since` | 网站开始的年份 |
| `hero_*` | 首页大标题、引导语等 |
| `now_*` | 首页右侧「正在收集」卡片 |
| `archive_lead` / `notes_lead` / `gallery_lead` / `world_lead` / `about_lead` | 各内页的引导语 |
| `demo_notice` | 顶部样品提示；替换完示例内容后改成空字符串 `""`，提示条就会消失 |
| `footer_*` | 页脚文案 |

`base_url` 现在已设置为 GitHub Pages 的真实地址 `https://myelsa-2023.github.io/Christiiina_website_v1.0`，它会影响 RSS、站点地图、分享卡片等绝对链接。以后绑定自己的域名时，需要改成新地址并重新生成、提交、推送。

### 2. 写一篇新文章

在 `content/posts/` 里新建一个 `.md` 文件。可以复制一篇示例文章作为模板。

文件开头是 front matter：

```yaml
---
title: 文章标题
slug: my-new-post
date: 2026-12-30
category: 随笔
tags: [日常, 记录]
cover: images/your-cover.jpg
pinned: false
summary: 显示在列表和分享卡片里的一两句摘要。
---
```

说明：

- `slug` 只能使用英文字母、数字、连字符和下划线，会成为文章链接的一部分。
- `date` 格式固定为 `YYYY-MM-DD`。
- `tags` 用英文逗号分开，并放在方括号里。
- `cover` 可选；如果填写，路径相对于 `content/`，例如 `images/your-cover.jpg`。
- `pinned: true` 会把文章放到首页最显眼的位置。
- `summary` 可选；不写时会从正文第一段自动提取。
- `draft: true` 可让文章暂时不发布。

正文支持：二至四级标题、段落、粗体、斜体、删除线、链接、图片、引用、有序/无序列表、行内代码、代码块、分隔线。暂不支持表格、嵌套列表和直接写 HTML。

正文中插入图片：

```markdown
![图片说明](assets/images/your-photo.jpg)
```

图片要放在 `content/images/` 中。图片说明同时会作为图片下方的图注。

### 3. 写一条说说

打开 `content/notes.json`，在 `items` 数组里加一项：

```json
{
  "id": "afternoon-walk",
  "date": "2026-12-30",
  "time": "16:20",
  "text": "今天路过一片很亮的树影，**什么都没发生**，但心情很好。",
  "images": [
    {
      "src": "images/your-photo.jpg",
      "caption": "树影落在路上。",
      "alt": "阳光透过树叶落在人行道上"
    }
  ],
  "tags": ["日常", "路过"]
}
```

说明：

- `id` 使用英文、数字、连字符或下划线，同一条说说里不能重复，会作为页面锚点（`notes.html#note-afternoon-walk`）。
- `date` 必填，格式 `YYYY-MM-DD`；`time` 可选，格式 `HH:MM`。列表按日期与时间倒序排列。
- `text` 支持常用 Markdown（粗体、斜体、链接、行内代码、段落等），会按正文排版。
- `images` 可选，可以不放图、放一张或多张。每一项也可以简写成图片路径字符串，例如 `"images/your-photo.jpg"`。
- 图片放在 `content/images/` 中。`alt` 是给看不到图片的人和搜索引擎用的描述，建议填写；不填时会先用 `caption`。
- 首页会自动展示最新两条说说，全部说说在「说说」页。
- 想暂时不显示某条说说，直接从 `notes.json` 中删掉那一项即可；`items` 也可以是空数组。

### 4. 添加一篇鉴赏

在 `content/reviews/` 里新建一个 `.md` 文件，写法与文章类似，只是多了作品名与类型：

```yaml
---
title: 《作品名》：这篇鉴赏的标题
slug: my-review
date: 2026-12-30
kind: 动画
work: 作品名
tags: [动画, 奇幻, 时间]
cover: images/your-cover.jpg
summary: 显示在鉴赏列表与分享卡片里的摘要。
---
```

正文与文章一样使用 Markdown，支持标题、段落、图片、引用、列表、代码与分隔线。

说明：

- `work` 必填，写被讨论的作品名。
- `kind` 是作品类型，例如 `动画`、`电影`、`剧集`；它也会自动出现在该篇的类型筛选中。类型名称可以按自己的习惯新增，列表页会自动生成对应筛选项。
- `tags` 可选；类型会自动放在标签前面，方便统一显示。
- `slug` 规则与文章相同；`draft: true` 可暂时隐藏；`cover` 与 `summary` 可选。
- 鉴赏会生成独立页面 `dist/world/<slug>.html`，并出现在 `world.html` 列表和首页的最新两条推荐中。
- 鉴赏页里也支持自动目录、图片与上一篇/下一篇。

### 5. 添加一张影像

1. 把图片放进 `content/images/`。
2. 打开 `content/gallery.json`，在 `items` 数组里加一项：

```json
{
  "id": "your-photo",
  "title": "照片标题",
  "image": "images/your-photo.jpg",
  "category": "日常",
  "date": "2026-12-30",
  "caption": "一句当时的说明。",
  "alt": "给看不到图片的人准备的描述。"
}
```

3. 重新运行 `preview.cmd`。

首页会自动挑选最新的三张影像；影像页会显示全部，并按 `category` 自动生成筛选项。

### 6. 改「关于」页

编辑 `content/about.md`，写法与文章正文相同，不需要 front matter。

### 7. 替换或删除示例

- 删除 `content/posts/` 中不要的示例文章，再放入真实文章（生成器要求至少保留一篇文章）。
- 清空或替换 `content/notes.json` 中的示例说说。
- 清空或替换 `content/reviews/` 中的示例鉴赏（这个目录可以为空）。
- 清空或替换 `content/gallery.json` 中的示例条目与 `content/images/` 中的示例图片。
- 重写 `content/about.md`。
- 把 `content/site.json` 里的 `demo_notice` 改成 `""`。
- 改 `name`、`tagline`、`hero_*` 等与你的个人介绍不一致的文字。

## 目前还没有做的部分

这个样品刻意先保持简单，所以以下功能还没有接上：

- 自定义域名绑定（目前已经通过 GitHub Pages 上线到免费地址 `https://myelsa-2023.github.io/Christiiina_website_v1.0/`，但还没有使用自己的域名）。
- 评论、留言板、订阅邮件、访问统计。
- 后台管理界面；增加内容目前通过编辑本地文件完成。
- 图片自动压缩、水印、EXIF 信息清理。
- 多语言、全文索引后台、文章分页。

下一步可以根据你的选择，一次只加一项：例如先替换真实内容，再确定域名与平台，然后决定要不要评论和统计。这样每一步都能看见结果，也不会让网站一开始就变得复杂。
