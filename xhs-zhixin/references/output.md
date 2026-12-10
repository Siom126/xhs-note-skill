# 输出结构

## 一、目录

每次一套（或每风格一套）：

```
<output_dir>/<YYYYMMDD>_<style>_<主题slug>/
  images/
    01.png
    02.png
    03.png
    04.png
    05.png
    06.png
  prompts/
    zh.md
    en.md
  layout/
    index.html
    assets/            # 按需；或改用素材根目录相对路径
  copy.md
  package.json
```

三套同时做时：

```
<output_dir>/<YYYYMMDD>_<主题slug>/
  parent/   ...同上
  study/    ...同上
  news/     ...同上
```

## 二、copy.md

```markdown
# <主题>

- 风格：研学
- 账号定位：<config 里的一句话>
- 主推课程：<config 里的课程>
- 日期：YYYY-MM-DD

## 标题（3 版）

1. **推荐**：<主标题>
   - 副标：<一行>
2. <备选 1>
3. <备选 2>

## 正文

<300–600 字>

## Tag

#智芯神元 #芯的AI密报 #深圳龙岗 ...

## 互动

- 置顶问题：<一句>
- 回复话术：
  1. <价格/年龄>
  2. <地点>
  3. <怎么约>
- 收藏/转发引导：<一句>

## 六页文案

| 页 | 图上标题 | 图上正文/标签 | 配图 |
|---|---|---|---|
| 1 | ... | ... | 01.png |
...
```

## 三、prompts/zh.md

```markdown
# 中文生图提示词（视觉层）

## 01 · 封面
<整段，九段结构，P1 含双参考图>

## 02 · 行程
<整段，无 logo/IP>

...

## 06 · 合作
<整段>
```

`en.md` 同结构，英文，信息等价。

## 四、package.json

```json
{
  "theme": "美莲小学半天研学",
  "style": "study",
  "account": "给深圳龙岗 6–12 岁家长，提供能上手的 AI 科创课",
  "course": "AI 项目课 · 半天研学",
  "date": "2026-12-09",
  "canvas": { "width": 1080, "height": 1440 },
  "pages": [
    { "file": "images/01.png", "role": "封面", "logo": true, "ip": true, "photo_ratio": "4:3" },
    { "file": "images/02.png", "role": "行程", "logo": false, "ip": false, "photo_ratio": "4:3" },
    { "file": "images/03.png", "role": "现场", "logo": false, "ip": false, "photo_ratio": "4:3" },
    { "file": "images/04.png", "role": "课堂", "logo": false, "ip": false, "photo_ratio": "4:3" },
    { "file": "images/05.png", "role": "状态", "logo": false, "ip": false, "photo_ratio": "4:3" },
    { "file": "images/06.png", "role": "合作", "logo": false, "ip": false, "photo_ratio": "none" }
  ],
  "prompts": { "zh": "prompts/zh.md", "en": "prompts/en.md" },
  "checks": {
    "six_images": true,
    "only_cover_brand": true,
    "no_cropped_faces": true,
    "bilingual_prompts": true
  }
}
```

## 五、聊天交付

只给：

1. 目录路径。
2. 6 图缩略图/预览，按 01–06。
3. 推荐标题 + 正文前 2 行 + tag 摘要。
4. `prompts/zh.md`、`prompts/en.md` 路径。

不给：完整 HTML、CSS、大段提示词（除非用户要）、设计解释。

## 六、存档

- 不覆盖旧目录；同主题再生成用 `_v2`、`_v3`。
- 旧版原样保留，只在新目录改。
- 交付后把 `package.json` 的 `checks` 全置 true 前，先真的检查过。
