"""Validate or publish a six-image Xiaohongshu note package."""

import argparse
import hashlib
import os
import re
import shutil
import sys
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from profile import directory, load_profile, style_id


SIZE = (1080, 1440)
IMAGE_NAMES = tuple(f"{index:02d}.png" for index in range(1, 7))
TEXT_FILES = ("copy.md", "prompts/zh.md", "prompts/en.md")
FILES = tuple(f"images/{name}" for name in IMAGE_NAMES) + TEXT_FILES
COPY_SECTIONS = ("标题", "正文", "Tag", "互动")
HEADING = re.compile(r"(?m)^##[ \t]+(.+?)[ \t]*$")
PAGE_NUMBER = re.compile(r"^(\d{2})(?!\d)(?:\b|(?=[\u3400-\u9fff]))")
PLACEHOLDER = re.compile(r"^(?:[-*]|\s)*(?:TODO|TBD|待填|占位|<[^>]+>)\W*$", re.I)
REFERENCE_ONLY = re.compile(r"同上|见上|\bsame as\b|\bas above\b", re.I)


def sections(file):
    text = file.read_text(encoding="utf-8-sig")
    heads = list(HEADING.finditer(text))
    contents = []
    for i, heading in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        contents.append((heading.group(1).strip(), text[heading.end():end].strip()))
    return contents


def check_copy(file):
    content = sections(file)
    errors = []
    for section in COPY_SECTIONS:
        matches = [body for title, body in content if title == section]
        if len(matches) != 1 or not matches[0] or PLACEHOLDER.fullmatch(matches[0]):
            errors.append(f"{file.name} 需要一个非空的 ## {section} 段")
        elif section == "标题" and len(matches[0].splitlines()) != 1:
            errors.append(f"{file.name} 标题段只保留一个推荐标题")
        elif section == "Tag" and not re.search(r"#\S+", matches[0]):
            errors.append(f"{file.name} 的 Tag 段需含至少一个 #话题")
    return errors


def check_prompts(file):
    content = sections(file)
    errors, indexes = [], []
    for heading, body in content:
        match = PAGE_NUMBER.match(heading)
        if not match:
            errors.append(f"{file.name} 的二级标题要以两位页号开始：{heading}")
            continue
        number = int(match.group(1))
        indexes.append(number)
        if not body or PLACEHOLDER.fullmatch(body):
            errors.append(f"{file.name} 的 {number:02d} 页没有提示词")
        elif REFERENCE_ONLY.search(body):
            errors.append(f"{file.name} 的 {number:02d} 页应独立可用，避免引用其他页")
    if indexes != list(range(1, 7)):
        errors.append(f"{file.name} 应有连续的 01–06 六条提示词")
    return errors


def check_image(path):
    with Image.open(path) as source:
        if source.format != "PNG" or source.size != SIZE or getattr(source, "n_frames", 1) != 1:
            raise ValueError("须为 1080×1440 的单帧 PNG")
        source.verify()
    with Image.open(path) as source:
        source.load()
        return hashlib.sha256(source.convert("RGBA").tobytes()).digest()


def check_package(root):
    errors = []
    image_dir = root / "images"
    if not image_dir.is_dir():
        errors.append("缺少 images/ 目录")
    else:
        names = {path.name for path in image_dir.iterdir()}
        missing = set(IMAGE_NAMES) - names
        extra = names - set(IMAGE_NAMES)
        if missing:
            errors.append("缺少成图：" + "、".join(sorted(missing)))
        if extra:
            errors.append("images/ 只接收六张成图，多余项：" + "、".join(sorted(extra)))
        hashes = {}
        for name in IMAGE_NAMES:
            if name not in names:
                continue
            try:
                digest = check_image(image_dir / name)
                if digest in hashes:
                    errors.append(f"{name} 和 {hashes[digest]} 图像像素完全相同")
                else:
                    hashes[digest] = name
            except (OSError, ValueError, SyntaxError) as exc:
                errors.append(f"{name} 无法通过完整解码：{exc}")

    for relative in TEXT_FILES:
        path = root / relative
        try:
            errors.extend(check_copy(path) if relative == "copy.md" else check_prompts(path))
        except (OSError, ValueError) as exc:
            errors.append(f"{relative} 不可读：{exc}")
    return errors


def require_valid(root):
    errors = check_package(root)
    if errors:
        raise ValueError("成品检查失败\n- " + "\n- ".join(errors))


def publish(source, archive, name, *, exact=False):
    require_valid(source)
    with TemporaryDirectory(prefix=".xhs-note-staged-", dir=archive) as temporary:
        staged = Path(temporary) / "note"
        for relative in FILES:
            destination = staged / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / relative, destination)
        require_valid(staged)

        version = 1
        while True:
            suffix = "" if version == 1 else f"_v{version}"
            target = archive / f"{name}{suffix}"
            reservation = archive / f".{target.name}.lock"
            try:
                reservation.touch(exist_ok=False)
            except FileExistsError:
                if exact:
                    raise ValueError("本轮已有归档任务，请检查后重试") from None
                version += 1
                continue
            try:
                if not target.exists() and not target.is_symlink():
                    try:
                        os.rename(staged, target)
                        return target
                    except (FileExistsError, OSError):
                        if not target.exists() and not target.is_symlink():
                            raise
            finally:
                reservation.unlink(missing_ok=True)
            if exact:
                raise ValueError(f"归档位置已存在，请核对本轮版本：{target}")
            version += 1


def topic_slug(topic):
    result = re.sub(r"[^a-zA-Z0-9\u3400-\u9fff_-]+", "-", topic.strip()).strip("_-")
    if not result:
        raise ValueError("主题短名须含中文、字母或数字")
    return result[:48].lower()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", default=".")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check").add_argument("package")
    publishing = sub.add_parser("publish")
    publishing.add_argument("package")
    publishing.add_argument("--style", required=True)
    publishing.add_argument("--topic", required=True)
    publishing.add_argument("--date", help="用户当地日期，格式 YYYYMMDD；默认使用本机日期")
    args = parser.parse_args()
    try:
        source = directory(args.package, "临时成品包")
        if args.command == "check":
            require_valid(source)
            print("通过：6 张 1080×1440 PNG 可解码，文案和中英提示词齐全。仍需人工完成视觉与事实验收。")
        else:
            profile = load_profile(args.workspace)
            archive = directory(profile["archive_dir"], "存档目录")
            day = datetime.strptime(args.date, "%Y%m%d").date() if args.date else date.today()
            print(publish(source, archive, f"{day:%Y%m%d}_{style_id(args.style)}_{topic_slug(args.topic)}"))
        return 0
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
