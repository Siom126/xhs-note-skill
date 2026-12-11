"""Store account configuration and inspect local photo inputs."""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageOps


STYLES = {
    "亲子": "parent", "亲子风": "parent", "parent": "parent",
    "研学": "study", "研学风": "study", "study": "study",
    "资讯": "news", "资讯风": "news", "news": "news",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
IP_SHEET = re.compile(r"三视图|turn[\s_-]*around|three[\s_-]*views?", re.I)
LOGO_NAME = re.compile(r"logo|标志|标识", re.I)
VIEW_NAMES = {
    "front": re.compile(r"正面|正视|(?:^|[\s_-])front\b", re.I),
    "side": re.compile(r"侧面|侧视|(?:^|[\s_-])side\b", re.I),
    "back": re.compile(r"背面|后视|(?:^|[\s_-])(?:back|rear)\b", re.I),
}


def style_id(value):
    try:
        return STYLES[value.strip().lower()]
    except (AttributeError, KeyError):
        raise ValueError("风格须选亲子、研学或资讯") from None


def directory(value, label):
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_dir():
        raise ValueError(f"{label}不是目录：{path}")
    return path


def open_oriented(path):
    with Image.open(path) as source:
        return ImageOps.exif_transpose(source)


def image_info(path):
    with open_oriented(path) as photo:
        photo.load()
        return {"width": photo.width, "height": photo.height}


def image_paths(root):
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(
            name for name in dirs
            if not name.startswith(".") and not (Path(current) / name).is_symlink()
        )
        for name in sorted(files):
            path = Path(current) / name
            if path.suffix.lower() in IMAGE_EXTENSIONS:
                yield path


def check_asset(value, root=None):
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_file() or (root is not None and not path.is_relative_to(root)):
        raise ValueError(f"品牌素材路径不可用：{path}")
    image_info(path)
    return path


def scan_brand(root):
    logos, sheets, view_groups = [], [], {}
    for path in image_paths(root):
        stem = path.stem
        view = next((view for view, rule in VIEW_NAMES.items() if rule.search(stem)), None)
        is_logo = LOGO_NAME.search(stem)
        is_sheet = IP_SHEET.search(stem)
        if not any((view, is_logo, is_sheet)):
            continue
        try:
            resolved = check_asset(path, root)
        except (OSError, ValueError):
            continue
        if is_logo:
            logos.append(resolved)
        elif is_sheet:
            sheets.append([resolved])
        elif view:
            view_groups.setdefault(resolved.parent, {}).setdefault(view, []).append(resolved)
    for candidates in view_groups.values():
        if all(view in candidates for view in VIEW_NAMES):
            for front in candidates["front"]:
                for side in candidates["side"]:
                    for back in candidates["back"]:
                        sheets.append([front, side, back])
    return logos, sheets


def unique_candidate(candidates, rank, label, flag):
    if not candidates:
        raise ValueError(f"未识别到{label}，请确认固定素材路径或用 {flag} 指定")
    best_rank = min(rank(candidate) for candidate in candidates)
    best = [candidate for candidate in candidates if rank(candidate) == best_rank]
    if len(best) != 1:
        listed = [candidate if isinstance(candidate, list) else [candidate] for candidate in best]
        samples = "\n".join(" + ".join(str(path) for path in group) for group in listed)
        raise ValueError(f"发现多个同等{label}候选，用 {flag} 指定：\n{samples}")
    return best[0]


def config_path(workspace):
    return Path(workspace).expanduser().resolve() / ".xhs-note" / "config.json"


def load_profile(workspace):
    path = config_path(workspace)
    if not path.is_file():
        raise ValueError(f"当前工作区尚未初始化：{path}")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"配置应为 JSON 对象：{path}")
    for key in ("assets_root", "archive_dir", "account", "logo"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"配置缺少 {key}：{path}")
    views = data.get("ip_views")
    if not isinstance(views, list) or len(views) not in {1, 3} or not all(
        isinstance(view, str) and view.strip() for view in views
    ):
        raise ValueError(f"配置缺少三视图合图或正、侧、背三张图：{path}")
    return data


def resolve_brand(workspace):
    profile = load_profile(workspace)
    logo = check_asset(profile["logo"])
    views = [check_asset(view) for view in profile["ip_views"]]
    return logo, views


def init_profile(args):
    path = config_path(args.workspace)
    if path.exists() and not args.replace:
        raise ValueError(f"已有配置；保留原配置，明确更新时使用 --replace：{path}")
    assets = directory(args.assets, "固定素材根目录")
    archive = Path(args.archive).expanduser().resolve()
    account = args.account.strip()
    if not account:
        raise ValueError("账号一句话定位不能为空")

    explicit_views = [check_asset(view) for view in args.ip] if args.ip else []
    logos, sheets = scan_brand(assets) if not (args.logo and explicit_views) else ([], [])
    logo = (
        check_asset(args.logo) if args.logo else unique_candidate(
            logos,
            lambda candidate: (
                len(candidate.relative_to(assets).parts),
                bool(re.search(r"white|白字|反白", candidate.stem, re.I)),
                not bool(re.fullmatch(r"logo|品牌标志", candidate.stem, re.I)),
            ),
            "Logo", "--logo",
        )
    )
    views = (
        explicit_views if explicit_views else unique_candidate(
            sheets, lambda group: len(group[0].relative_to(assets).parts), "IP 三视图", "--ip",
        )
    )
    if len(views) not in {1, 3} or len(set(views)) != len(views):
        raise ValueError("IP 需要一张三视图合图，或三张不同的正、侧、背视图")
    if logo in views:
        raise ValueError("Logo 和 IP 必须使用各自的素材文件")

    archive.mkdir(parents=True, exist_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "assets_root": str(assets),
        "archive_dir": str(archive),
        "account": account,
        "logo": str(logo),
        "ip_views": [str(view) for view in views],
    }
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=".config-", delete=False
    ) as pending:
        temp = Path(pending.name)
        json.dump(data, pending, ensure_ascii=False, indent=2)
        pending.write("\n")
    try:
        if args.replace:
            temp.replace(path)
        elif os.name == "nt":
            temp.rename(path)
        else:
            os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return {"config": str(path), **data}


def inspect_photos(value):
    root = directory(value, "本次实拍目录")
    good, failed = [], []
    for path in image_paths(root):
        name = path.relative_to(root).as_posix()
        try:
            if not path.resolve(strict=True).is_relative_to(root):
                raise ValueError("文件指向本次照片目录之外")
            good.append({"file": name, **image_info(path)})
        except (OSError, ValueError) as exc:
            failed.append({"file": name, "reason": str(exc)})
    if not good:
        raise ValueError(f"本次实拍目录没有可读取的照片：{root}（无法读取 {len(failed)} 张）")
    return {"photo_dir": str(root), "photos": good, "unreadable": failed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", default=".", help="默认使用当前工作区")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("scan").add_argument("assets")
    sub.add_parser("inspect").add_argument("photos")
    init = sub.add_parser("init")
    init.add_argument("--assets", required=True)
    init.add_argument("--archive", required=True)
    init.add_argument("--account", required=True)
    init.add_argument("--logo")
    init.add_argument("--ip", action="append")
    init.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "init":
            result = init_profile(args)
        elif args.command == "inspect":
            result = inspect_photos(args.photos)
        else:
            root = directory(args.assets, "固定素材根目录")
            logos, sheets = scan_brand(root)
            result = {"logo_candidates": logos, "ip_view_candidates": sheets}
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
        return 0
    except (OSError, ValueError) as exc:
        print(f"配置或素材检查失败：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
