#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate a xhs-zhixin package folder.

Usage: python scripts/validate.py <package_dir>
"""
import json
import struct
import sys
from pathlib import Path

W, H = 1080, 1440
REQUIRED_PROMPT_HEADINGS = [f"{i:02d}" for i in range(1, 7)]


def png_size(path: Path):
    with path.open("rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def check_images(pkg: Path, errors, warnings):
    imgs = pkg / "images"
    if not imgs.is_dir():
        errors.append("缺少 images/ 目录")
        return []
    files = []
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
        files.append(p)
    extra = [p.name for p in imgs.glob("*.png") if p.name not in {f"{i:02d}.png" for i in range(1, 7)}]
    if extra:
        warnings.append(f"images/ 有多余文件：{', '.join(sorted(extra))}")
    return files


def check_copy(pkg: Path, errors):
    p = pkg / "copy.md"
    if not p.exists():
        errors.append("缺少 copy.md")
        return
    text = p.read_text(encoding="utf-8")
    for needle in ["## 标题", "## 正文", "## Tag", "## 互动", "## 六页文案"]:
        if needle not in text:
            errors.append(f"copy.md 缺少段落：{needle}")


def check_prompts(pkg: Path, errors):
    for name in ("zh.md", "en.md"):
        p = pkg / "prompts" / name
        if not p.exists():
            errors.append(f"缺少 prompts/{name}")
            continue
        text = p.read_text(encoding="utf-8")
        for n in REQUIRED_PROMPT_HEADINGS:
            if f"## {n}" not in text:
                errors.append(f"prompts/{name} 缺少 {n} 号提示词")
        if "同上" in text or "same as" in text.lower() or "as above" in text.lower():
            errors.append(f"prompts/{name} 含指代词（同上 / same as / as above）")


def check_manifest(pkg: Path, errors, warnings):
    p = pkg / "package.json"
    if not p.exists():
        errors.append("缺少 package.json")
        return
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        errors.append(f"package.json 解析失败：{exc}")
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
    for key in ("six_images", "only_cover_brand", "no_cropped_faces", "bilingual_prompts"):
        if checks.get(key) is not True:
            warnings.append(f"checks.{key} 未置 true")


def main():
    if len(sys.argv) != 2:
        print("用法：python scripts/validate.py <package_dir>")
        return 2
    pkg = Path(sys.argv[1]).resolve()
    if not pkg.is_dir():
        print(f"目录不存在：{pkg}")
        return 2

    errors, warnings = [], []
    files = check_images(pkg, errors, warnings)
    check_copy(pkg, errors)
    check_prompts(pkg, errors)
    check_manifest(pkg, errors, warnings)

    print(f"检查目录：{pkg}")
    print(f"图片：{len(files)}/6")
    if warnings:
        print("\n警告：")
        for w in warnings:
            print(f"  - {w}")
    if errors:
        print("\n失败：")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\n通过：6 图、copy.md、双语提示词、package.json 结构齐全。")
    print("仍需人工看：裁头、文字溢出、P2–P6 漏 logo/IP、事实与禁语。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
