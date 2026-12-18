"""Preview photo compositions. Browser output is never a finished note."""

import base64
from contextlib import closing
from html import escape
from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps


COVERS = {"lead", "opening"}
CAPACITY = {"lead": 2, "opening": 2, "arrival": 3, "atlas": 4, "action": 3,
            "portrait": 3, "closing": 2, "feature": 1, "pair": 2, "spread": 4}


def choose_layout(page, count, portrait):
    """Use the subject and available photos, independently of the series palette."""
    cover = page["n"] == 1
    layout = page.get("layout")
    if layout is None:
        if cover:
            layout = "opening" if portrait else "lead"
        else:
            layout = {1: "feature", 2: "pair" if portrait else "closing",
                      3: "portrait" if portrait else "arrival",
                      4: "atlas" if portrait else "spread"}[count]
    if not isinstance(layout, str) or layout not in CAPACITY or (layout in COVERS) != cover:
        raise ValueError(f"P{page['n']} 不支持此构图 {layout}，封面用 lead 或 opening，内页另选")
    if count > CAPACITY[layout]:
        raise ValueError(f"P{page['n']} 的 {layout} 页型最多 {CAPACITY[layout]} 张实拍")
    return layout


def image_uri(image, fmt):
    stream = BytesIO()
    image.save(stream, fmt, **({"quality": 94} if fmt == "JPEG" else {}))
    data = base64.b64encode(stream.getvalue()).decode("ascii")
    return f"data:image/{fmt.lower()};base64,{data}"


def bounds(item, label):
    """Optional [left, top, width, height] in percent, to adapt the approved layout."""
    if "box" not in item:
        return ""
    values = item["box"]
    if not isinstance(values, list) or len(values) != 4 or not all(
        type(v) in (int, float) and 0 <= v <= 100 for v in values
    ):
        raise ValueError(f"{label}.box 需要四个 0–100 的百分数")
    x, y, w, h = values
    if min(w, h) <= 0 or x+w > 100 or y+h > 100:
        raise ValueError(f"{label}.box 超出画布")
    return f"inset:auto;left:{x}%;top:{y}%;width:{w}%;height:{h}%;"


def page_html(page, photo_map, style, logo, ip):
    from typography import check_text, roles, title_role
    specs = roles(style)
    photos = page.get("photos")
    if not isinstance(photos, list) or not 1 <= len(photos) <= 4:
        raise ValueError(f"P{page['n']} 试排需要 1–4 张实拍")
    figures = []
    for slot, photo in zip("abcd", photos):
        if not isinstance(photo, dict) or not isinstance(photo.get("file"), str):
            raise ValueError("每个照片位置需要 file")
        path = photo_map.get(photo["file"])
        if path is None:
            raise ValueError("file 须为本次 inspect 返回的原片编号")
        focus = photo.get("focus", [0.5, 0.5])
        if not isinstance(focus, list) or len(focus)!=2 or not all(
            type(v) in (int, float) and 0 <= v <= 1 for v in focus
        ):
            raise ValueError("focus 需要两个 0–1 的数")
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            if slot == "a":
                layout = choose_layout(page, len(photos), image.height > image.width)
            image.thumbnail((2160, 2880), Image.Resampling.LANCZOS)
            uri = image_uri(image, "JPEG")
        fit = "object-fit:contain;" if photo.get("preserve") else "object-fit:cover;"
        position = f"object-position:{focus[0]*100}% {focus[1]*100}%"
        label = photo.get("label", "")
        if not isinstance(label, str):
            raise ValueError("照片 label 需要文字")
        if label.strip():
            check_text(label, specs["标注"][0], "标注")
        annotation = f'<figcaption>{escape(label)}</figcaption>' if label.strip() else ""
        figures.append(
            f'<figure class="pic {slot}" style="{bounds(photo, "photo")}">'
            f'<img src="{uri}" style="{fit}{position}">{annotation}</figure>'
        )
    brand = ""
    if page["n"] != 1 and any(k in page for k in ("ip_box", "logo_box", "brand")):
        raise ValueError("内页只使用活动现场图")
    if page["n"] == 1:
        for role, uri in (("brand", logo), ("ip", ip)):
            override = page.get("brand", {}).get(role, {})
            brand += f'<img class="{role}" src="{uri}" style="{bounds(override,role)}">'
    title = page.get("title")
    caption = page.get("caption", "")
    if not isinstance(title, str) or not title.strip() or not isinstance(caption, str):
        raise ValueError("title 需要非空标题，caption 需要文字")
    role = title_role(page, style)
    check_text(title, specs[role][0], "标题")
    if caption:
        check_text(caption, specs["说明"][0], "说明")
    lines = title.splitlines()
    if len(lines)>2:
        raise ValueError("标题最多两行，可用换行指定强调行")
    headline = "<span>"+escape(lines[0])+"</span>"
    if len(lines)==2:
        headline += "<em>"+escape(lines[1])+"</em>"
    return (f'<div class="frame" data-role="{role}" data-series="{escape(style)}"><article class="page {layout}">'
            + "".join(figures) + brand + f'<h2 class="title" style="{bounds(page.get("headline",{}),"headline")}">{headline}</h2>'
            + f'<p class="copy" style="{bounds(page.get("body",{}),"body")}">{escape(caption)}</p></article></div>')


def export_pages(pages, photo_map, style, logo, ip, output):
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise ValueError("构图预览需要 pypdfium2") from exc
    choices = [shutil.which("chromium"), shutil.which("google-chrome"),
               "C:/Program Files/Google/Chrome/Application/chrome.exe",
               "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
               "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    if os.environ.get("XHS_BROWSER"):
        choices = [os.environ["XHS_BROWSER"]]
    browsers = [p for p in choices if p and Path(p).is_file()]
    if not browsers:
        raise ValueError("需要本地 Chromium/Chrome/Edge，可用 XHS_BROWSER 指定程序路径")
    references = Path(__file__).resolve().parents[1] / "references"
    css = (references / "composition.css").read_text(encoding="utf8")
    from typography import SANS, KAI, roles
    specs = roles(style)
    css += f"""
    @font-face {{font-family:NoteSC;src:url("{SANS.as_uri()}");font-weight:100 900}}
    .frame {{font-family:NoteSC;font-synthesis:none}}
    .frame .title {{font-size:80px;font-weight:{specs["标题"][0]}}}
    .frame[data-role="封面"] .title {{font-size:100px;font-weight:{specs["封面"][0]}}}
    @font-face {{font-family:NoteKai;src:url("{KAI.as_uri()}")}}
    .frame[data-role="亲子短句"] .title {{font-family:NoteKai;font-weight:400}}
    .frame .copy {{font-size:36px;font-weight:{specs["说明"][0]}}}
    .frame .pic figcaption {{font-size:32px;font-weight:{specs["标注"][0]}}}
    """
    common = ('@page{size:1080px 1440px;margin:0}*{box-sizing:border-box}body{margin:0;'
              'font-size:15px;line-height:1.5;print-color-adjust:exact}'
              '.frame{width:1080px;break-inside:avoid}.frame+.frame{break-before:page}')
    logo_uri, ip_uri = image_uri(logo, "PNG"), image_uri(ip, "PNG")
    html = "".join(page_html(page, photo_map, style, logo_uri, ip_uri) for page in pages)
    with TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp)
        document = folder/"note.html"
        document.write_text(
            '<!doctype html><meta charset="utf-8"><style>' + common + css + '</style>' + html,
            encoding="utf8",
        )
        for i, browser in enumerate(browsers):
            pdf = folder / f"preview-{i}.pdf"
            try:
                run = subprocess.run([browser, "--headless", "--disable-gpu", "--no-first-run",
                                      "--disable-background-networking", f"--user-data-dir={folder/f'profile-{i}'}",
                                      "--no-pdf-header-footer", f"--print-to-pdf={pdf}", document.as_uri()],
                                     capture_output=True, timeout=120)
            except (OSError, subprocess.TimeoutExpired):
                continue
            if run.returncode == 0 and pdf.is_file() and pdf.stat().st_size:
                break
        else:
            raise ValueError("未生成预览 PDF，请用 XHS_BROWSER 指定可导出 PDF 的浏览器")
        with pdfium.PdfDocument(pdf) as rendered:
            if len(rendered) != len(pages):
                raise ValueError("预览页数异常")
            for index, spec in enumerate(pages):
                with closing(rendered[index]) as pdf_page:
                    bitmap = pdf_page.render(scale=4/3)
                    try:
                        image = bitmap.to_pil()
                        if image.size != (1080,1440):
                            raise ValueError("预览尺寸异常")
                        image.save(output/f"preview-{spec['n']:02d}.png")
                    finally:
                        bitmap.close()
