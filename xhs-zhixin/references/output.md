# 输出结构

## 一、两种模式

| 模式 | 何时用 | 产出 |
|---|---|---|
| `prompts`（默认） | 没有照片，或本环境没有生图能力 | 6 条中英文摄影提示词、文案、叠字规范；**不产出图片，不声称已生图** |
| `photos` | 用户已提供 6 张（或足够）照片 | 6 张 1080×1440 成图、文案、提示词、清单 |

> 本 Skill 不调用图像生成模型。`prompts` 模式不是“半成品”，而是本 Skill 能诚实交付的完整文本包；图片由用户拿提示词去 GPT / Gemini / 即梦生成。

## 二、目录

### prompts 模式

```
<output_dir>/<YYYYMMDD>_<style>_<主题slug>/
  prompts/
    zh.md                  # 6 条中文摄影提示词
    en.md                  # 6 条英文摄影提示词
  copy.md                  # 3 标题 + 正文 + tag + 互动 + 六页文字
  overlay.md               # 叠字规范（字号/位置/颜色/logo）
  package.json             # 清单；mode=prompts，pages[].file=null
```

### photos 模式

```
<output_dir>/<YYYYMMDD>_<style>_<主题slug>/
  images/
    01.png ... 06.png      # 1080×1440 成图
  prompts/
    zh.md
    en.md
  copy.md
  overlay.md
  package.json             # mode=photos
  source/                  # 可选：底图、合成稿
```

三套同时做：

```
<output_dir>/<YYYYMMDD>_<主题slug>/
  parent/
  study/
  news/
```

## 三、copy.md

```markdown
# <主题>

- 风格：研学
- 账号定位：<config.account>
- 主推课程：<config.course>
- 日期：YYYY-MM-DD

## 标题（3 版）

1. **推荐**：<主标题>
   - 副标：<一行>
2. <备选 1>
3. <备选 2>

## 正文

<300–600 字；钩子 → 事实 → 价值 → 边界 → CTA>

## Tag

#智芯神元 #芯的AI密报 #深圳龙岗 ...

## 互动

- 置顶问题：<一句>
- 回复话术：
  1. <年龄/价格>
  2. <地点>
  3. <怎么约>
- 收藏/转发引导：<一句>

## 六页文字

| 页 | 镜头 | 图上标题 | 图上副标/落款 |
|---|---|---|---|
| 1 | 建立 | ... | ... |
...
```

## 四、prompts/zh.md

```markdown
# 中文摄影提示词

## 01 · 封面（含 IP，不含 logo）
<整段，九段结构，IP 入戏句>

## 02 · <页名>
<整段，无 logo/IP/文字>

...

## 06 · <页名>
<整段>
```

`en.md` 同结构，英文，信息等价。

## 五、overlay.md

从 `references/overlay.md` 复制/裁剪成这一套的具体字位：

- P1–P6 每页：标题、副标、落款、字号、颜色、对齐、logo 位置。
- P1 写明 logo 路径；P2–P6 写“无 logo/IP”。
- 只写叠字，不写“白色卡片/网格”。

## 六、package.json

### prompts 模式

```json
{
  "theme": "<主题>",
  "style": "study",
  "mode": "prompts",
  "account": "<账号定位>",
  "course": "<主推课程>",
  "date": "2026-12-09",
  "canvas": { "width": 1080, "height": 1440 },
  "pages": [
    { "n": 1, "file": null, "role": "建立", "logo": true, "ip": true, "shot": "wide" },
    { "n": 2, "file": null, "role": "靠近", "logo": false, "ip": false, "shot": "medium" },
    { "n": 3, "file": null, "role": "过程", "logo": false, "ip": false, "shot": "medium" },
    { "n": 4, "file": null, "role": "细节", "logo": false, "ip": false, "shot": "close" },
    { "n": 5, "file": null, "role": "反应", "logo": false, "ip": false, "shot": "medium" },
    { "n": 6, "file": null, "role": "落点", "logo": false, "ip": false, "shot": "wide" }
  ],
  "prompts": { "zh": "prompts/zh.md", "en": "prompts/en.md" },
  "checks": {
    "six_pages": true,
    "only_cover_brand": true,
    "no_html_look": true,
    "bilingual_prompts": true,
    "images_generated": false
  }
}
```

### photos 模式

同上，但 `mode` 改 `photos`，`pages[].file` 填 `images/01.png`…，`checks.images_generated` 改 `true`。

## 七、聊天交付

### prompts 模式

只给：

1. 目录路径。
2. `prompts/zh.md`、`prompts/en.md`、`copy.md`、`overlay.md` 路径。
3. 一句明确说明：**“这 6 条是摄影提示词，图片需要你在 GPT/Gemini/即梦生成；本 Skill 没有生图能力，所以这里没有 6 张成图。”**
4. 推荐标题 + 正文前 2 行 + tag 摘要。

不给：假预览、HTML 截图、设计说明长文。

### photos 模式

只给：

1. 目录路径。
2. 6 图预览（按 01–06）。
3. 推荐标题 + 正文前 2 行 + tag 摘要。
4. `prompts/zh.md`、`prompts/en.md` 路径。

## 八、存档

- 不覆盖旧目录；同主题再生成用 `_v2`、`_v3`。
- 旧版原样保留。
- `checks` 全置 true 前，先真的检查过；`images_generated` 不能假报。
