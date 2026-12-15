"""Compose a staged six-page note from inspected local photos and a cover IP."""

import argparse
import json
import math
import os
import re
import sys
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from profile import directory, open_oriented, resolve_brand, style_id


SIZE = (1080, 1440)
W, H = SIZE
MARGIN = 64
PRIMARY_SHARE = 0.618
SECONDARY_SHARE = 1 - PRIMARY_SHARE
PALETTES = {
    "parent": ("#F7EDDC", "#36251C", "#A74214", 0.94),
    "study": ("#101C2C", "#F4F7FA", "#FFD143", 0.86),
    "news": ("#191918", "#F6F1E6", "#FF784F", 0.72),
}
TITLE_SIZES = {"parent": (106, 88), "study": (114, 96), "news": (124, 106)}
FONT_PAIRS = [
    ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyhbd.ttc"),
    (
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    ),
    ("/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/PingFang.ttc"),
]


def font_paths(regular, bold):
    installed = next(
        (pair for pair in FONT_PAIRS if all(Path(path).is_file() for path in pair)), (None, None)
    )
    regular = regular or installed[0] or bold
    bold = bold or installed[1] or regular
    if not regular or not all(Path(path).is_file() for path in (regular, bold)):
        raise ValueError("找不到中文字体；用 --font 和 --bold-font 指向现有字体文件")
    return regular, bold


@lru_cache(maxsize=80)
def font(path, size):
    return ImageFont.truetype(path, size)


def numbers(value, count, label):
    if not isinstance(value, list) or len(value) != count or not all(
        type(item) in (float, int) and math.isfinite(item) for item in value
    ):
        raise ValueError(f"{label} 需要 {count} 个有限数字")
    return value


def unit_points(value, count, label):
    points = numbers(value, count, label)
    if any(not 0 <= point <= 1 for point in points):
        raise ValueError(f"{label} 坐标须在 0 到 1 之间")
    return points


def layer_box(value, label):
    x, y, w, h = map(round, numbers(value, 4, label))
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > W or y + h > H:
        raise ValueError(f"{label} 必须完全位于画布内，格式为 [x, y, width, height]")
    return x, y, w, h


def photo_file(relative, photo_dir):
    if not isinstance(relative, str) or not relative.strip() or Path(relative).is_absolute():
        raise ValueError("photo 需要本次实拍目录内的相对文件名")
    path = (photo_dir / relative).resolve(strict=True)
    if not path.is_relative_to(photo_dir) or not path.is_file():
        raise ValueError(f"photo 指向本次实拍目录之外或文件不存在：{relative}")
    return path


def scene_photo(path, page, saturation):
    with open_oriented(path) as oriented:
        image = oriented.convert("RGB")
    if "crop" in page:
        left, top, right, bottom = unit_points(page["crop"], 4, "crop")
        x0, y0, x1, y1 = (
            round(left * image.width), round(top * image.height),
            round(right * image.width), round(bottom * image.height),
        )
        if x0 >= x1 or y0 >= y1:
            raise ValueError("crop 范围为空")
        image = image.crop((x0, y0, x1, y1))
    return ImageEnhance.Color(image).enhance(saturation)


def read_rgba(path, require_alpha=False):
    with open_oriented(path) as source:
        layer = source.convert("RGBA")
    alpha = layer.getchannel("A")
    bounds = alpha.getbbox()
    if bounds is None or (require_alpha and alpha.getextrema()[0] == 255):
        raise ValueError(f"素材缺少可合成的透明边缘：{path}")
    return layer.crop(bounds)


def text_wash(layout):
    dimension = W if layout in ("left", "right") else H
    edge = dimension * (0.56 if layout in ("left", "right") else 0.50)
    line = []
    for offset in range(dimension):
        distance = dimension - offset - 1 if layout in ("right", "bottom") else offset
        fade = min(1, max(0, (1 - distance / edge) / 0.48))
        line.append(round(246 * fade * fade * (3 - 2 * fade)))
    strip = Image.new("L", (dimension, 1) if dimension == W else (1, dimension))
    strip.putdata(line)
    return strip.resize(SIZE)


def photo_zone(layout):
    if layout == "top":
        return 0, round(SECONDARY_SHARE * H), W, H
    if layout == "bottom":
        return 0, 0, W, round(PRIMARY_SHARE * H)
    if layout == "left":
        return round(SECONDARY_SHARE * W), 0, W, H
    return 0, 0, round(PRIMARY_SHARE * W), H


def inset_mask(size, position, layout, diagonal):
    width, height = size
    x, y = position
    mask = Image.new("L", size)
    draw = ImageDraw.Draw(mask)
    inset = min(12, width // 5, height // 5)
    left, right = (inset if x else 0), (width - inset if x + width < W else width)
    top, bottom = (inset if y else 0), (height - inset if y + height < H else height)
    bend = min(width, height) // 12 if diagonal else 0
    points = {
        "top": [(left, top + bend), (right, top), (right, bottom), (left, bottom)],
        "bottom": [(left, top), (right, top), (right, bottom - bend), (left, bottom)],
        "left": [(left + bend, top), (right, top), (right, bottom), (left, bottom)],
        "right": [(left, top), (right, top), (right - bend, bottom), (left, bottom)],
    }
    draw.polygon(points[layout], fill=255)
    return mask.filter(ImageFilter.GaussianBlur(6))


def canvas_for(photo, layout, mode, mask, focus, base):
    ground = ImageOps.fit(photo, SIZE, Image.Resampling.LANCZOS, centering=focus)
    if mode == "preserve":
        ground = Image.blend(
            ground.filter(ImageFilter.GaussianBlur(54)), Image.new("RGB", SIZE, base), 0.65
        )
    ground = Image.composite(Image.new("RGB", SIZE, base), ground, text_wash(layout))
    if mode == "preserve":
        x0, y0, x1, y1 = photo_zone(layout)
        trimmed = ImageOps.contain(photo, (x1 - x0, y1 - y0), Image.Resampling.LANCZOS)
        x = x0 + (x1 - x0 - trimmed.width) // 2
        y = y0 + (y1 - y0 - trimmed.height) // 2
        ground.paste(trimmed, (x, y), inset_mask(trimmed.size, (x, y), layout, mask == "diagonal"))
    return ground.convert("RGBA")


def wrap(text, face, width):
    lines = []
    for paragraph in text.splitlines():
        line = ""
        for token in re.findall(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*|\s+|.", paragraph):
            if line and face.getlength(line + token) > width:
                lines.append(line.rstrip())
                line = token.lstrip()
            else:
                line += token if line else token.lstrip()
        if line:
            lines.append(line.rstrip())
    return lines


def fit_text(text, path, width, height, max_size, min_size, max_lines, label):
    for size in range(max_size, min_size - 1, -2):
        face = font(path, size)
        lines = wrap(text, face, width)
        step = round(size * 1.22)
        if (
            0 < len(lines) <= max_lines and len(lines) * step <= height
            and all(face.getlength(line) <= width for line in lines)
        ):
            return lines, face, step
    raise ValueError(f"{label} 超出文字区，请缩短文字或调整文字方位")


def text_zone(layout, cover):
    y0 = 145 if cover else MARGIN
    if layout == "top":
        return MARGIN, y0, W - MARGIN, round(H * 0.34)
    if layout == "bottom":
        return MARGIN, round(H * 0.67), W - MARGIN, H - MARGIN
    if layout == "left":
        return MARGIN, max(y0, round(H * 0.23)), round(W * 0.40), round(H * 0.77)
    return round(W * 0.60), max(y0, round(H * 0.23)), W - MARGIN, round(H * 0.77)


def text_placements(page, style, palette, fonts):
    title = page.get("title")
    caption = page.get("caption", "")
    if not isinstance(title, str) or not title.strip() or not isinstance(caption, str):
        raise ValueError("title 须为非空文字，caption 须为文字")
    cover = page["n"] == 1
    layout = page["layout"]
    x0, y0, x1, y1 = text_zone(layout, cover)
    width, height = x1 - x0, y1 - y0
    _, ink, accent, _ = palette
    title_lines, title_face, title_step = fit_text(
        title, fonts[1], width, height - (110 if caption.strip() else 12),
        TITLE_SIZES[style][0 if cover else 1], 48, 2, "图上标题",
    )
    placements = [(line, title_face, accent if i == 1 else ink, title_step)
                  for i, line in enumerate(title_lines)]
    gap = 16 if caption.strip() else 0
    if gap:
        lines, face, step = fit_text(
            caption, fonts[0], width, height - len(title_lines) * title_step - gap,
            36, 26, 3, "图上副文",
        )
        placements.extend(
            (line, face, accent if i == 0 and len(title_lines) == 1 else ink, step)
            for i, line in enumerate(lines)
        )
    actual_height = sum(placement[3] for placement in placements) + gap
    y = y0 + max(0, (height - actual_height) // 2)
    final = []
    for i, (line, face, color, step) in enumerate(placements):
        if i == len(title_lines):
            y += gap
        x = x1 if layout == "right" else x0
        anchor = "rt" if layout == "right" else "lt"
        final.append((line, face, color, x, y, anchor))
        y += step
    return final


def covers_overlap(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def position_layer(layer, box):
    x, y, width, height = box
    resized = ImageOps.contain(layer, (width, height), Image.Resampling.LANCZOS)
    x += (width - resized.width) // 2
    y += height - resized.height
    return resized, (x, y), (x, y, x + resized.width, y + resized.height)


def place_cover_brand(canvas, page, placements, logo, ip):
    logo_image, logo_at, logo_bounds = position_layer(
        logo, layer_box(page.get("logo_box", [64, 49, 178, 65]), "logo_box")
    )
    ip_image, ip_at, ip_bounds = position_layer(ip, layer_box(page.get("ip_box"), "ip_box"))
    logo_bounds = tuple(
        max(0, edge - 9) if index < 2 else min(SIZE[index - 2], edge + 9)
        for index, edge in enumerate(logo_bounds)
    )
    if covers_overlap(logo_bounds, ip_bounds):
        raise ValueError("封面 Logo 与 IP 重叠，请调整位置")
    draw = ImageDraw.Draw(canvas)
    for line, face, _, x, y, anchor in placements:
        bounds = draw.textbbox((x, y), line, font=face, anchor=anchor)
        if covers_overlap(bounds, ip_bounds) or covers_overlap(bounds, logo_bounds):
            raise ValueError("封面品牌与文字重叠，请调整位置")
    shift = numbers(page.get("shadow_offset", [0, 0]), 2, "shadow_offset")
    shadow = Image.new("RGBA", SIZE)
    center_x = ip_at[0] + ip_image.width * 0.46 + shift[0]
    foot_y = ip_at[1] + ip_image.height - 2 + shift[1]
    radius = ip_image.width * 0.30
    ImageDraw.Draw(shadow).ellipse(
        (center_x - radius, foot_y - 8, center_x + radius, foot_y + 12), fill=(0, 0, 0, 135)
    )
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(9)))
    canvas.alpha_composite(ip_image, ip_at)
    canvas.alpha_composite(logo_image, logo_at)


def render_page(page, photo_dir, style, fonts, logo, ip):
    layout = page.get("layout")
    mode = page.get("mode", "full")
    mask = page.get("mask", "soft")
    if layout not in ("top", "bottom", "left", "right"):
        raise ValueError("layout 须为 top、bottom、left 或 right")
    if mode not in ("full", "preserve") or mask not in ("soft", "diagonal"):
        raise ValueError("mode 须为 full 或 preserve，mask 须为 soft 或 diagonal")
    if mode == "full" and mask == "diagonal":
        raise ValueError("斜切遮罩用于 preserve 模式")
    if page["n"] != 1 and any(key in page for key in ("logo_box", "ip_box", "shadow_offset")):
        raise ValueError("内页不能配置新增 Logo 或 IP 图层")
    palette = PALETTES[style]
    focus = unit_points(page.get("focus", [0.5, 0.5]), 2, "focus")
    photo = scene_photo(photo_file(page.get("photo"), photo_dir), page, palette[3])
    canvas = canvas_for(photo, layout, mode, mask, focus, palette[0])
    placements = text_placements(page, style, palette, fonts)
    if page["n"] == 1:
        place_cover_brand(canvas, page, placements, logo, ip)
    draw = ImageDraw.Draw(canvas)
    for line, face, color, x, y, anchor in placements:
        draw.text((x, y), line, fill=color, font=face, anchor=anchor)
    return canvas.convert("RGB")


def render_job(args):
    job = json.loads(Path(args.job).read_text(encoding="utf-8-sig"))
    if not isinstance(job, dict):
        raise ValueError("job.json 须为对象")
    style = style_id(job.get("style"))
    if not isinstance(job.get("photo_dir"), str) or not job["photo_dir"].strip():
        raise ValueError("缺少本次实拍目录 photo_dir")
    photo_dir = directory(job["photo_dir"], "本次实拍目录")
    pages = job.get("pages")
    if not isinstance(pages, list) or not all(isinstance(page, dict) for page in pages):
        raise ValueError("pages 须为页面列表")
    numbers_in_job = [page.get("n") for page in pages]
    expected = list(range(1, 7))
    if any(type(number) is not int for number in numbers_in_job) or (
        numbers_in_job != expected and not (args.cover_only and numbers_in_job == [1])
    ):
        raise ValueError("pages 须按 1–6 排列；封面预览可以仅传第 1 页")
    logo_path, ip_refs = resolve_brand(args.workspace)
    if not isinstance(job.get("cover_ip"), str) or not job["cover_ip"].strip():
        raise ValueError("缺少已生成的透明封面 IP：cover_ip")
    ip_path = Path(job["cover_ip"]).expanduser().resolve(strict=True)
    if ip_path in ip_refs:
        raise ValueError("cover_ip 需使用随场景生成的图层，三视图只用于确认身份")
    if "cover_logo" in job:
        cover_logo = job["cover_logo"]
        if not isinstance(cover_logo, str) or not cover_logo.strip():
            raise ValueError("cover_logo 需要透明 Logo 文件路径")
        logo_path = Path(cover_logo).expanduser().resolve(strict=True)
    logo = read_rgba(logo_path, require_alpha=True)
    ip = read_rgba(ip_path, require_alpha=True)

    target = Path(args.output).expanduser().resolve()
    if target.exists():
        raise ValueError(f"排版目录已存在，请使用新目录：{target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".xhs-render-", dir=target.parent) as temp:
        staged = Path(temp) / "images"
        staged.mkdir()
        selected = pages[:1] if args.cover_only else pages
        if any("photos" in page for page in selected):
            if not all("photos" in page for page in selected):
                raise ValueError("同次试排请统一使用 photos 数组，单图也放入数组")
            from composition import export_pages
            export_pages(selected, photo_dir, style, logo, ip, staged)
        else:
            fonts = font_paths(args.font, args.bold_font)
            for page in selected:
                try:
                    result = render_page(page, photo_dir, style, fonts, logo, ip)
                    result.save(staged / f"{page['n']:02d}.png", compress_level=4)
                except (OSError, ValueError) as exc:
                    raise ValueError(f"P{page['n']}：{exc}") from exc
        os.rename(staged, target)
    print(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", default=".")
    parser.add_argument("job")
    parser.add_argument("output")
    parser.add_argument("--font")
    parser.add_argument("--bold-font")
    parser.add_argument("--cover-only", action="store_true")
    args = parser.parse_args()
    try:
        render_job(args)
        return 0
    except (OSError, ValueError) as exc:
        print(f"排版失败：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
