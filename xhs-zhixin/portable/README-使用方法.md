# 在 GPT / Gemini 里使用 xhs-zhixin

这个 Skill 原本是 DSH 的文件夹式技能，**不能直接把文件夹拖进 GPT/Gemini**。要把它变成两种东西：

1. **系统指令**：告诉模型“你是谁、按什么规则做”；
2. **知识库**：把风格、镜头、提示词、文案规范放进项目的知识区。

本目录已经转好：

| 文件 | 用途 |
|---|---|
| `系统指令.md` | 粘贴到 ChatGPT Project 的 Instructions，或 Gemini Gem 的 Instructions |
| `xhs-zhixin-知识库.docx` | 上传到 Project / Gem 的知识区 |
| `知识库.md` | 同上，纯文本备份；不能传 docx 时用这个 |
| `README-使用方法.md` | 本文件 |

---

## 一、ChatGPT（推荐用 Projects）

1. 打开 ChatGPT，左侧 **Projects → New project**，命名「智芯神元笔记」。
2. 打开项目设置，把 `系统指令.md` 全文粘贴到 **Instructions / 项目指令**。
3. 在项目文件区上传 `xhs-zhixin-知识库.docx`。
4. 新建对话，先发一次配置：

```text
以后按项目指令做智芯神元的小红书素材。
素材根目录：我每次上传 logo 和 IP 三视图。
输出目录：先不用管，直接在对话里给我完整内容。
账号定位：给深圳龙岗 6–12 岁家长，提供能上手的 AI 科创课。
主推课程：AI 项目课 · 半天研学。
```

5. 之后每次只说：

```text
用 xhs-zhixin 做一套：
主题：美莲小学半天研学
风格：研学
照片：无
```

### 如果你要 Custom GPT

- Explore GPTs → Create；
- Instructions 粘贴 `系统指令.md`；
- Knowledge 上传 `xhs-zhixin-知识库.docx`；
- 关闭不需要的 Web Browsing / Code Interpreter；
- 保存后只在对话里用。

---

## 二、Gemini（用 Gems）

1. 打开 Gemini，左侧 **Gems → New Gem**。
2. 名称：「智芯神元笔记」。
3. Instructions 粘贴 `系统指令.md` 全文。
4. Knowledge 上传 `xhs-zhixin-知识库.docx`。
5. 保存，之后在 Gem 里对话。

如果 Gemini 的 Gem 不能上传文件，就只粘贴系统指令；知识文件里的细节在需要时手动贴给它。

---

## 三、图片怎么出

GPT / Gemini 里可以出图，但只让它出**照片**：

- P1：上传 `IP三视图.png` 作为参考图，贴 `## 01` 提示词；
- P2–P6：不上传 IP，不上传 logo，逐页贴提示词；
- 每张要求 3:4、1080×1440；
- 不让它写中文、不让它画 logo；中文和 logo 后期用 Canva / PS / 叠字工具加。

如果它把中文或 logo 画进图里，直接重生成，不要用。

---

## 四、常见问题

**Q：为什么不能直接上传整个文件夹？**
A：GPT/Gemini 只认单个文件或知识库，不认 DSH 的目录结构；所以拆成“系统指令 + 知识库”。

**Q：它能读到 D:\C_OPS_Skill3 吗？**
A：不能。logo、IP、活动照片都要在对话里手动上传。

**Q：它能跑 `validate.py` 吗？**
A：不能。校验改成人工按系统指令里的“交付前自检”检查。

**Q：能直接出 6 张带字的成图吗？**
A：不建议。AI 写中文会错字，logo 会变形；正确做法是 AI 只出照片，文字和 logo 后期叠。

**Q：它会不会又做成 HTML 卡片？**
A：系统指令里已写死负面清单；如果还出现，补一句“no white card, no grid, no poster, no UI, full-bleed photo”。
