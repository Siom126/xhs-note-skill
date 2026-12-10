#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate a xhs-zhixin package folder.

Usage: python scripts/validate.py <package_dir>

Two modes:
  prompts  - text-only package; images/ is not required and must not be claimed
  photos   - requires six 1080x1440 PNGs in images/

The mode is read from package.json ("mode"), otherwise inferred from images/.
"""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

W, H = 1080, 1440
LAYOUT_WORDS = ("white card", "rounded card", "card layout", "grid layout",
                "white panel", "text box", "template", "mockup", "infographic",
                "poster", "sticker", "ui")


def png_size(path: Path):
    with path.open("rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def read_manifest(pkg: Path, errors):
    p = pkg / "package.json"
    if not p.exists():
        errors.append("缺少 package.json")
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        errors.append(f"package.json 解析失败：{exc}")
        return None


def check_images(pkg: Path, errors, warnings):
    imgs = pkg / "images"
    if not imgs.is_dir():
        errors.append("photos 模式缺少 images/ 目录")
        return []
    files = []
    hashes = {}
    for i in range(1, 7):
        p = imgs / f"{i:02d}.png"
        if not p.exists():
            errors.append(f"缺少 images/{i:02d}.png")
            continue
        size = png_size(p)
        if not size:
            errors.append(f"{p.name} 不是 PNG")
            continue
        if size != (W, H):
            errors.append(f"{p.name} 尺寸 {size[0]}x{size[1]}，应为 {W}x{H}")
        h = hashlib.md5(p.read_bytes()).hexdigest()
        if h in hashes:
            warnings.append(f"{p.name} 与 {hashes[h]} 完全相同，疑似重复")
        hashes[h] = p.name
        files.append(p)
    extra = [p.name for p in imgs.glob("*.png")
             if p.name not in {f"{i:02d}.png" for i in range(1, 7)}]
    if extra:
        warnings.append(f"images/ 有多余文件：{', '.join(sorted(extra))}")
    return files


def check_copy(pkg: Path, errors):
    p = pkg / "copy.md"
    if not p.exists():
        errors.append("缺少 copy.md")
        return
    text = p.read_text(encoding="utf-8")
    for needle in ["## 标题", "## 正文", "## Tag", "## 互动", "## 六页文字"]:
        if needle not in text:
            errors.append(f"copy.md 缺少段落：{needle}")


def check_overlay(pkg: Path, errors, warnings):
    p = pkg / "overlay.md"
    if not p.exists():
        warnings.append("缺少 overlay.md（建议交付叠字规范）")
        return
    text = p.read_text(encoding="utf-8")
    if "logo" not in text.lower():
        warnings.append("overlay.md 未提 logo 位置")


def check_prompts(pkg: Path, errors, warnings):
    for name in ("zh.md", "en.md"):
        p = pkg / "prompts" / name
        if not p.exists():
            errors.append(f"缺少 prompts/{name}")
            continue
        text = p.read_text(encoding="utf-8")
        for i in range(1, 7):
            if f"## {i:02d}" not in text:
                errors.append(f"prompts/{name} 缺少 {i:02d} 号提示词")
        low = text.lower()
        for banned in ("同上", "same as", "as above", "见上"):
            if banned in low:
                errors.append(f"prompts/{name} 含指代词：{banned}")
        for word in LAYOUT_WORDS:
            # 只警告“正向排版词”；no card / no grid 这类负面词允许
            pattern = re.compile(r"(?<!no )(?<!without )\b" + re.escape(word) + r"\b")
            if pattern.search(low):
                warnings.append(f"prompts/{name} 出现正向排版词 `{word}`，检查是否在让模型排版")
                break


def check_manifest(data, mode, errors, warnings):
    if data is None:
        return
    pages = data.get("pages") or []
    if len(pages) != 6:
        errors.append(f"package.json pages 应为 6 页，实际 {len(pages)}")
    brand = [i + 1 for i, page in enumerate(pages) if page.get("logo") or page.get("ip")]
    if brand and brand != [1]:
        errors.append(f"logo/IP 只允许出现在第 1 页，实际：{brand}")
    if not brand:
        warnings.append("package.json 未标记任何 logo/IP 页；如首图确无品牌，请人工确认")

    checks = data.get("checks") or {}
    for key in ("six_pages", "only_cover_brand", "no_html_look", "bilingual_prompts"):
        if checks.get(key) is not True:
            warnings.append(f"checks.{key} 未置 true")
    claimed = checks.get("images_generated")
    if mode == "prompts" and claimed is True:
        errors.append("mode=prompts 却标记 images_generated=true；没有图片不能声称已生图")
    if mode == "photos" and claimed is not True:
        warnings.append("mode=photos 但 checks.images_generated 未置 true")
    if mode == "prompts" and (data.get("images") or any(p.get("file") for p in pages)):
        warnings.append("mode=prompts 但清单里还有图片文件；确认不是拿 HTML 截图冒充")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if len(sys.argv) != 2:
        print("用法：python scripts/validate.py <package_dir>")
        return 2
    pkg = Path(sys.argv[1]).resolve()
    if not pkg.is_dir():
        print(f"目录不存在：{pkg}")
        return 2

    errors, warnings = [], []
    data = read_manifest(pkg, errors)
    mode = (data or {}).get("mode")
    if mode not in ("prompts", "photos"):
        mode = "photos" if (pkg / "images").is_dir() else "prompts"
        warnings.append(f"未声明 mode，按目录推断为 {mode}")

    check_copy(pkg, errors)
    check_prompts(pkg, errors, warnings)
    check_overlay(pkg, errors, warnings)
    check_manifest(data, mode, errors, warnings)

    files = []
    if mode == "photos":
        files = check_images(pkg, errors, warnings)
    else:
        if (pkg / "images").is_dir():
            warnings.append("prompts 模式不应有 images/；确认不是把 HTML 截图当成品")

    print(f"检查目录：{pkg}")
    print(f"模式：{mode}")
    print(f"图片：{len(files)}/6" if mode == "photos" else "图片：未要求（本模式不产图）")
    if warnings:
        print("\n警告：")
        for w in warnings:
            print(f"  - {w}")
    if errors:
        print("\n失败：")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\n通过：6 页结构、copy.md、双语提示词、清单齐全。")
    if mode == "prompts":
        print("注意：这是提示词包，不是成图；图片需外部工具生成。")
    else:
        print("仍需人工看：HTML 味、裁头、假字、P2–P6 漏 logo/IP、事实与禁语。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
