"""Store account configuration and inspect local photo inputs."""

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import date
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


def config_path(workspace=None):
    root = Path(workspace or Path.home()).expanduser().resolve()
    local = root / ".xhs-note" / "config.json"
    if local.is_file() or not workspace:
        return local
    default = Path.home() / ".xhs-note" / "config.json"
    if default.is_file():
        account = json.loads(default.read_text(encoding="utf-8-sig"))
        if isinstance(account, dict) and account.get("output_root") == str(root):
            return default
    return local


def venue_profile(workspace, name=None):
    """Look up one local venue by ID. Never merge inventories across sites."""
    folder = config_path(workspace).parent / "venues"
    if folder.resolve() != folder:
        raise ValueError("展厅资料目录存在重定向")
    if name is None:
        return sorted(p.stem for p in folder.glob("*.json") if p.is_file() and p.resolve() == p)
    if not re.fullmatch(r"[\w-]+", name):
        raise ValueError("展厅编号只使用文字、数字、下划线和短横线")
    path = folder / f"{name}.json"
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"找不到本地展厅资料 {name}，用 venue 查看可用编号")
    data = json.loads(path.read_text(encoding="utf-8-sig"))

    def require(record, keys, label):
        for key in keys:
            if not isinstance(record, dict) or not isinstance(record.get(key), str) or not record[key].strip():
                raise ValueError(f"{label} 缺少 {key}")

    require(data, ("展厅", "介绍", "来源", "核对日期"), name)
    date.fromisoformat(data["核对日期"])
    if not isinstance(data.get("项目"), list):
        raise ValueError(f"{name} 的项目应为列表，只有展厅资料时填空列表")
    seen = set()
    for i, item in enumerate(data["项目"], 1):
        require(item, ("名称", "识别线索", "原理", "AI教育意义", "来源", "适用边界"), f"项目 {i}")
        key = item["名称"].strip().casefold()
        if key in seen:
            raise ValueError(f"项目名称重复 {key}")
        seen.add(key)
    return data


def load_voice(workspace):
    """Optional editorial preferences, kept outside account credentials and Git."""
    path = config_path(workspace).with_name("voice.json")
    if path.resolve() != path:
        raise ValueError("账号口吻文件存在重定向")
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    keys = {"账号类型", "叙述身份", "表达偏好", "避免", "样本说明"}
    if not isinstance(data, dict) or data.keys() - keys:
        raise ValueError("口吻配置应为对象，可填 " + "、".join(sorted(keys)))
    for field, value in data.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"口吻配置中的{field}须为非空文字")
    return data


def load_profile(workspace):
    path = config_path(workspace)
    if not path.is_file():
        raise ValueError(f"当前工作区尚未初始化：{path}")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"配置应为 JSON 对象：{path}")
    if "output_root" in data:
        if not isinstance(data["output_root"], str) or not data["output_root"].strip():
            raise ValueError("输出根目录不能为空")
        data["archive_dir"] = str(Path(data["output_root"]) / "02_试稿")
    for key in ("archive_dir", "account", "logo"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"配置缺少 {key}：{path}")
    views = data.get("ip_views")
    if not isinstance(views, list) or len(views) not in {1, 3} or not all(
        isinstance(view, str) and view.strip() for view in views
    ):
        raise ValueError(f"配置缺少三视图合图或正、侧、背三张图：{path}")
    # Legacy mixed asset roots must never be used to locate activity photos.
    return {key: data[key] for key in ("archive_dir", "account", "logo", "ip_views", "preferences", "output_root")
            if key in data}


def resolve_brand(workspace):
    profile = load_profile(workspace)
    logo = check_asset(profile["logo"])
    views = [check_asset(view) for view in profile["ip_views"]]
    return logo, views


def init_profile(args):
    path = config_path(args.workspace)
    if path.exists() and not args.replace:
        raise ValueError(f"已有配置；保留原配置，明确更新时使用 --replace：{path}")
    assets = directory(args.brand, "品牌目录") if args.brand else None
    if not assets and not (args.logo and args.ip):
        raise ValueError("请指定品牌目录 --brand 或同时提供 --logo 和 --ip")
    output = Path(args.output).expanduser().resolve()
    if output.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("输出目录必须在 Skill 目录之外")
    archive = output / "02_试稿"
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

    from typography import ensure_fonts
    ensure_fonts()
    archive.mkdir(parents=True, exist_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "output_root": str(output),
        "preferences": args.preferences.strip(),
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


def photo_index(root, failed=None):
    """Only the current process can resolve these content IDs to local paths."""
    index = {}
    for path in image_paths(root):
        try:
            if not path.resolve(strict=True).is_relative_to(root):
                raise ValueError("文件指向本次照片目录之外")
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            index.setdefault("img-" + digest.hexdigest()[:16], path)
        except (OSError, ValueError) as exc:
            if failed is not None:
                failed.append(type(exc).__name__)
    return index


def inspect_photos(value):
    root = directory(value, "本次实拍目录")
    good, failed = [], []
    for key, path in photo_index(root, failed).items():
        try:
            good.append({"id": key, **image_info(path)})
        except (OSError, ValueError) as exc:
            failed.append(type(exc).__name__)
    if not good:
        raise ValueError(f"本次实拍目录没有可读取的照片：{root}（无法读取 {len(failed)} 张）")
    return {"photos": good, "unreadable": failed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", help="默认使用用户主目录")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("show", help="查看账号、品牌及输出设置")
    sub.add_parser("scan").add_argument("assets")
    sub.add_parser("inspect").add_argument("photos")
    sub.add_parser("voice", help="核对本地口吻配置，无配置时返回空对象")
    sub.add_parser("venue", help="列出本地展厅编号，或读取指定资料").add_argument("name", nargs="?")
    init = sub.add_parser("init")
    init.add_argument("--brand", help="仅在本次查找品牌文件，不保存目录")
    init.add_argument("--output", required=True)
    init.add_argument("--preferences", default="")
    init.add_argument("--account", required=True)
    init.add_argument("--logo")
    init.add_argument("--ip", action="append")
    init.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "init":
            result = init_profile(args)
        elif args.command == "show":
            result = load_profile(args.workspace)
        elif args.command == "voice":
            result = load_voice(args.workspace)
        elif args.command == "inspect":
            result = inspect_photos(args.photos)
        elif args.command == "venue":
            result = venue_profile(args.workspace, args.name)
        else:
            root = directory(args.assets, "品牌目录")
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
