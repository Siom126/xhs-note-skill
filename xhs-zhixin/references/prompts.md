# 生图提示词规范（中英双语）

## 一、先明确：提示词生成什么

默认生成 **视觉层**：画面、构图、光线、材质、色彩、留白文字区。
**不要求 AI 生成中文**；中文由 HTML 渲染，保证不错字。

如果用户明确要“一张图直接出成图”，再加一个 `成图版` 段落，把精确中文放进引号，并说明“中文可能错字，建议后期叠字”。

每套固定 6 条，中英各一份：

```
prompts/zh.md
prompts/en.md
```

---

## 二、每条提示词的九段结构

1. **格式**：竖版 3:4，1080×1440，小红书笔记配图。
2. **风格**：亲子手账 / 研学活动 / 资讯播报（只写一种）。
3. **画面主体**：这一页要出现的人/物/场景；只写照片里有的。
4. **构图**：主体位置、留白区（给标题/正文留的位置）、视觉动线。
5. **图片比例**：4:3 / 3:2；说明“完整显示，不裁切人物头部”。
6. **光线与材质**：自然光/室内光，纸张/金属/屏幕质感。
7. **色彩**：给 3–4 个 hex，说明主色/强调色。
8. **文字区**：明确“画面内不生成任何文字/字母/数字；左侧 40% 为干净文字区”（视觉层）。
9. **负面**：不要 logo、不要 IP、不要水印、不要变形、不要裁头（按页调整）。

> 第 9 条按页改：P1 要 logo + IP；P2–P6 明确“无 logo、无 IP、无报头”。

---

## 三、首图（P1）的双参考图

P1 是唯一含 logo 与 IP 的页。提示词必须写：

**中文**
> 参考图 1：智芯神元官方 logo，按参考图原样放置，不重绘、不改色、不拉伸。
> 参考图 2：智芯神元 IP 三视图，按参考图中的正面/侧面/背面选择姿态，不重绘、不变形、不改色；只使用选定视图，不新增视图。

**English**
> Reference image 1: the official IntelliNeu Core logo. Place it exactly as provided; do not redraw, recolor, or stretch it.
> Reference image 2: the official IntelliNeu Core mascot turnaround. Use only the chosen front/side/back view; do not redraw, reshape, or recolor it; do not invent a new view.

### IP 视图选择

| 视图 | 用在什么画面 | 姿态 |
|---|---|---|
| 正面 `front` | 封面欢迎、正面站立、对镜头 | 站直、单手挥/指、脚踩卡沿 |
| 侧面 `side` | 指向行程、带路、看展区 | 侧身、一手前指、一脚在前 |
| 背面 `back` | 带孩子走向展区、回望 | 背对镜头、回头、手招 |

约束：

- 首图 IP 高度约为画布 28–42%；不遮标题、不遮 logo。
- IP 要“站进”版面（脚踩卡片边/从图后探出），不要悬浮、不要贴纸阴影过重。
- 亲子风可用圆形白底贴纸；研学/资讯风用站姿，不用贴纸。
- 只有一张正面图时，只用正面；**不编侧面/背面**。

---

## 四、logo 规则

- 仅 P1；左上，宽约画布 18–24%，左边距 5%，上边距 3–5%。
- 浅底用彩色版；深底用白字版。
- 没有白字版：彩色 logo 放在白色圆角底上，不自己改色。
- 提示词里只写“按参考图”，不描述 logo 外形、不写颜色、不写字母。

---

## 五、图片比例与“不裁人”

- 4:3：1100×825；3:2：1100×733；合影优先 3:2。
- 提示词里写“完整构图，人物头部与身体完整，不裁切”。
- 不要让 AI 生成“超宽横条 + 一排头”的构图；这是明确负面。
- 后期 HTML 也不要用 `cover` 把 4:3 压进 16:9；容器比例必须等于源图比例。

---

## 六、三风格提示词模板

### 1. 亲子手账风

**中文骨架**
> 竖版 3:4，1080×1440，小红书亲子笔记配图，奶油色手账风。画面：{场景}。构图：{主体}位于右侧，左侧留出 40% 干净奶油色文字区；照片/拍立得白边，微旋转 1–2 度，和纸胶带固定。光线：午后自然光，暖。色彩：奶油 #FBF2DF、牛皮纸 #E6CDA5、深棕 #4A2E1B、橙 #DD741C。画面内不生成任何文字、字母、数字。负面：不要 logo、不要 IP、不要水印、不要裁切人物头部、不要塑料感、不要过度滤镜。

**English skeleton**
> Vertical 3:4, 1080×1440, Xiaohongshu parenting note visual, cream scrapbook style. Scene: {scene}. Composition: {subject} on the right, 40% clean cream text area on the left; polaroid white border, slight 1–2° rotation, washi tape. Light: warm afternoon daylight. Palette: cream #FBF2DF, kraft #E6CDA5, deep brown #4A2E1B, orange #DD741C. No text, letters, or numbers in the image. Negative: no logo, no mascot, no watermark, no cropped heads, no plastic look, no heavy filter.

### 2. 研学活动风

**中文骨架**
> 竖版 3:4，1080×1440，小红书研学活动配图，宝蓝科技风。画面：{场景}。构图：{主体}占右侧 60%，左侧 40% 深蓝渐变文字区；白色圆角窗口卡承载信息；电路细线与点阵底纹。光线：室内均匀光，屏幕冷光。色彩：宝蓝 #1B4FD8、深蓝 #0B2A7A、亮黄 #FFD60A、青 #55DCFB。画面内不生成任何文字、字母、数字。负面：不要 logo、不要 IP、不要报头、不要水印、不要裁切人物头部、不要把 4:3 压成横条。

**English skeleton**
> Vertical 3:4, 1080×1440, Xiaohongshu study-tour visual, royal-blue tech style. Scene: {scene}. Composition: {subject} on the right 60%, 40% deep-blue gradient text area on the left; white rounded window card; thin circuit lines and dot grid. Light: even indoor light, cool screen glow. Palette: royal blue #1B4FD8, deep blue #0B2A7A, yellow #FFD60A, cyan #55DCFB. No text, letters, or numbers. Negative: no logo, no mascot, no masthead, no watermark, no cropped heads, do not squeeze a 4:3 photo into a wide strip.

### 3. 资讯播报风

**中文骨架**
> 竖版 3:4，1080×1440，小红书资讯封面，深蓝报告风。画面：{场景}。构图：左侧 60% 为标题文字区（三行大字位置），右侧 40% 为 {主体}；底部细 ticker 区。光线：棚拍/屏幕冷光，干净。色彩：深海军蓝 #071A3A、亮蓝 #1B4FD8、亮黄 #FFD60A、米白 #F7F8FA。画面内不生成任何文字、字母、数字。负面：不要 logo、不要 IP、不要水印、不要裁切人物头部、不要花哨渐变。

**English skeleton**
> Vertical 3:4, 1080×1440, Xiaohongshu news cover, deep-navy report style. Scene: {scene}. Composition: left 60% reserved for a three-line headline, right 40% for {subject}; thin ticker strip at the bottom. Light: studio / cool screen light, clean. Palette: navy #071A3A, bright blue #1B4FD8, yellow #FFD60A, off-white #F7F8FA. No text, letters, or numbers. Negative: no logo, no mascot, no watermark, no cropped heads, no busy gradients.

---

## 七、P1 完整示例（研学风，视觉层）

**中文**
> 竖版 3:4，1080×1440，小红书研学活动封面，宝蓝科技风。画面：智芯神元 AI 科创基地门口，玻璃幕墙与蓝色 logo 墙，一群小学生在老师带领下排队入馆（只拍背影/侧影，不拍正脸特写）。构图：左侧 58% 为深蓝渐变标题区，右侧 42% 为 IP 形象站立区；IP 站在白色圆角卡片上沿，脚踩卡边，正面朝镜头，一只手向前指；底部一条 3:2 现场照片带，完整显示学生全身，不裁头。参考图 1：官方 logo，放左上，原样不重绘不改色不拉伸；参考图 2：IP 三视图，用正面视图，不重绘不变形不改色。光线：室内均匀光 + 屏幕冷光。色彩：宝蓝 #1B4FD8、深蓝 #0B2A7A、亮黄 #FFD60A、青 #55DCFB。画面内不生成任何文字、字母、数字；标题区保持干净。负面：不要 watermark、不要 extra logo、不要裁切人物头部、不要把照片压成横条、不要塑料感。

**English**
> Vertical 3:4, 1080×1440, Xiaohongshu study-tour cover, royal-blue tech style. Scene: the entrance of the IntelliNeu Core AI campus, glass curtain wall and blue logo wall, a group of primary-school students lining up with a teacher (backs/side profiles only, no close-up faces). Composition: left 58% is a deep-blue gradient headline area; right 42% is the mascot standing area; the mascot stands on the top edge of a white rounded card, feet on the edge, facing the camera, one hand pointing forward; a 3:2 on-site photo strip at the bottom, showing full bodies, no cropped heads. Reference image 1: official logo, top-left, as provided, no redraw/recolor/stretch. Reference image 2: official mascot turnaround, use the front view only, no redraw/reshape/recolor. Light: even indoor light plus cool screen glow. Palette: royal blue #1B4FD8, deep blue #0B2A7A, yellow #FFD60A, cyan #55DCFB. No text, letters, or numbers in the image; keep the headline area clean. Negative: no watermark, no extra logo, no cropped heads, do not squeeze photos into a strip, no plastic look.

> P2–P6 的示例：把“参考图 1/2”整段删掉，第 9 段负面改成“无 logo、无 IP、无报头”；其余八段保留。

---

## 八、自检

- [ ] 每条 9 段齐全，单独可读。
- [ ] 没有“同上 / 沿用 / 见上 / same as / as above”。
- [ ] P1 有双参考图说明；P2–P6 没有 logo/IP。
- [ ] 画面内不生成文字（视觉层），或成图版精确引号。
- [ ] 比例写明 4:3 / 3:2，不裁头。
- [ ] 中英信息等价。
- [ ] 负面清单包含：裁头、横条、水印、变形、多余 logo/IP。
