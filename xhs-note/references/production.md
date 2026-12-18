# 制作与本地工具

工具要求 Python 3.9 以上和 Pillow。下文 `<skill>` 是本技能目录。所有草稿和试排放在用户确认的输出根目录内，和 Skill 分开。

## 账号与原片

先运行 `profile.py show`。首次仅确认四项，账号名称、定位和受众合成一句话，品牌文件为官方 Logo 和 IP 三视图，输出根目录由用户指定，偏好可含颜色、口吻等并允许留空。确认后才初始化。首次配置不询问或登记任何活动目录。品牌文件留在原位，品牌库只管理品牌资料，不收集活动照片。

```text
python -B <skill>/scripts/profile.py show
python -B <skill>/scripts/profile.py scan <仅品牌目录>
python -B <skill>/scripts/profile.py init --output <输出根目录> --account <账号定位与受众> --logo <Logo> --ip <三视图> --preferences <偏好>
python -B <skill>/scripts/profile.py inspect <本次对话提供的照片目录>
python -B <skill>/scripts/profile.py voice
python -B <skill>/scripts/profile.py venue
```

默认配置在用户主目录 `.xhs-note/config.json`。已有配置只补缺项，用户要求更新时保留其他字段，用 `init --replace`。可用 `--brand <品牌目录>` 代替明确品牌文件，只扫描该目录，不保存扫描根。分开的正侧背三张按顺序各传一次 `--ip`。可选的 `.xhs-note/voice.json` 存账号类型、叙述身份、表达偏好、避免、样本说明。显式指定 `--workspace <账号根目录>` 兼容已有本地配置，放在子命令前。

初始化自动运行字体准备，旧配置首次排字也会按需下载。可用 `python -B <skill>/scripts/typography.py` 单独重试。固定来源为 Google Fonts 的 Noto Sans SC 和 lxgw 的 LXGW WenKai，按版本和 SHA-256 校验，缓存完好可离线使用。

每次制作单独确认本次照片，用户已给出则不重复询问。缺失时只问本篇，不扫描历史目录。目录仅临时传参，禁止保存路径、原文件名或编号映射。inspect 返回内容编号和尺寸，本地查看与合成用 `profile.photo_index(root)` 在内存取得编号对应的文件。换电脑或重新提供同一文件仍可复核。仅收到附件时在会话内处理，原始输入不进入长期素材库。记录「原片编号 → 画面证据 → 对应文字」。原始路径不得写入中英文提示词、评估或工作记录。

可选的 `venue` 按[展厅与项目格式](exhibit-research.md#可选的本地展厅资料)列出编号或校验并显示单份资料。缺省时不依赖展厅文件。先与原片核对，按[叙事流程](cycle.md#先排故事再写图上的字)定六页衔接并连读图上文字，之后再定稿合成。

## 封面与成图

先按[选片表](cycle.md#检查整篇的项目和实拍)核对整场项目和实拍，再制作封面。确认画面里能看到不同项目的关键部件或参与动作。全场概览、人物反应可以穿插，不能代替项目证据。逐页图解要解释附近的照片。不能只因图解画得清楚就把其他项目的实拍挤出整篇。

在当轮工作目录记录选图、来源、页任务、主标题、短副文、焦点和文字落点。先比较同标题的两张封面，在手机缩图检查主体、字号和层级，再展开余页。

封面合成按 `.xhs-note/config.json` 解析 `logo` 和 `ip_views` 路径。Logo 优先用原始透明文件，并在实际底色上验边缘和字样可读性。仅有带底版本时做抠图，保留原字形、图标和内部细节。深底优先找官方反白版本。将处理后的 Logo 和当期 IP 图层存在任务临时目录，供预览和成图合成使用。首次登记的路径保留在账号配置内。

IP 生成仅传已确认的三视图参考，并用文字交代活动场景、角度及光线。选择一个自然、活泼的主题动作，例如到馆欢迎时站立挥手，观察展品时自然指向该展品。检查手臂连接、关节、视线和脚的支撑，整身与尾部轮廓清楚。试排可从实际轮廓约占封面宽度 20% 起调，再以手机缩图能辨认表情和动作、且实拍主体仍清楚为准。IP 可以独立放在留白区，合入实拍场景时确认视角、接触点和光向。出现动作或融入问题时针对问题重试一次。缺少生成工具时，可接收已适配本次主题的 IP 图层。

按[系列风格](styles.md)和[提示词规则](rules.md)逐页写出材质、光向和留白。亲子风的毛毡底图与装饰只提交文字，不附静态纹理、示意页、试排图或 CSS。保留实际提交的文字和附件清单供核查。实拍仅在本地调色、裁切和排版，使用画布、图像编辑器或本地图层工具合成六张图。以活动照片为画面主体，检查背景光向、材质细节和实拍边缘的融合。

成图前另看一份隐藏文字的六页缩略总览，复查实拍、图解和留白的关系。相同图框反复出现时，回到这张照片最有解释力的位置改构图，避免仅靠旋转、换色或增加装饰掩盖重复。恢复文字后复核图示箭头、数据单位、技术条件、提示词与原片。工作稿留一份可回查的原理出处和推演记录。

## 可选的 HTML 构图试排

先根据原片决定要突出什么、哪里不能被挡，以及读者的视线如何移动。需要比较阅读顺序时才打开[构图线框](composition-review.html)。三个系列共用黑白灰线框，切换系列只改变内容任务和示意图位。跳过试排也能直接按照片设计。

需要试放实拍时，`render.py` 读取临时 `job.json`，用 `photos` 调用本地线框预览。试排另需 pypdfium2、中文字体与 Edge、Chrome 或 Chromium，可用环境变量 XHS_BROWSER 指定浏览器。封面试排可只写 P1，全套试排使用 P1–P6。预览文件输出到独立临时目录。

```json
{
  "style": "study",
  "cover_ip": "<当次生成的透明 IP 图层>",
  "pages": [
    {
      "n": 1,
      "title": "<第一行>\n<强调行>",
      "caption": "<现场事实>",
      "photos": [
        {"file": "img-0123456789abcdef", "focus": [0.5, 0.6]},
        {"file": "img-123456789abcdef0"}
      ]
    }
  ]
}
```

`photos` 按主图、辅图阅读顺序填写 inspect 原片编号，单图 photo 也用编号。`focus` 是归一化裁切焦点，合影和横幅用 `preserve: true` 保留原画幅。`label` 用于短图注。图位的 `box` 用画布百分数指定左、上、宽、高。`headline.box`、`body.box`、`brand.brand.box`、`brand.ip.box` 可试排标题、正文、Logo 和 IP。用 `cover_logo` 和 `cover_ip` 指向 P1 的品牌图层。

使用 `photos` 时，未指定 `layout` 会按主图横竖和照片数量选择试排起点。封面有 `lead` 上文下图或 `opening` 上图下文，内页有 `feature` 单图、`pair` 并列、`closing` 宽景带细节、`action` 动作、`arrival` 场景、`portrait` 纵向主图、`atlas` 或 `spread` 多图。预览名为 `preview-01.png` 等。仅在全部页面采用单图字段 `photo` 和 `layout` 的 `top/bottom/left/right` 时使用 Pillow 原生排版，封面另需指定像素坐标 `ip_box`。

试排后只提取构图判断。例如“手势朝右，先看左侧动作再看右侧局部”。回到实拍决定实际图幅、裁切和标题位置，不把预设图框、坐标、样式或整套页序搬进成品。记录用过的示意与本页取舍。

```text
python -B <skill>/scripts/render.py --photos <本次照片目录> <job.json> <临时构图预览目录> --cover-only
python -B <skill>/scripts/render.py --photos <本次照片目录> <job.json> <临时构图预览目录>
```

## 校验与归档

绑定开发工作区使用 [cycle.py finish](cycle.md) 完成归档与版本同步，跳过独立 publish。
独立使用时对最终九件套执行以下命令。

```text
python -B <skill>/scripts/package.py check <临时包目录>
python -B <skill>/scripts/package.py publish <临时包目录> --style study --topic <主题短名>
```

脚本接受在子命令或位置参数之前使用 `--workspace <路径>`。校验可独立运行。 `package.py publish` 只复制成品到本地存档目录。

核对原尺寸和两种手机缩图、照片主体、图文对应、IP 接触点和事实来源后再归档。档名为 `YYYYMMDD_<风格>_<主题短名>`，已有同名时自动追加 `_v2`、`_v3`。归档只含六张图、文案及两份提示词。工作稿、构图预览和素材留在包外的本轮工作目录。
