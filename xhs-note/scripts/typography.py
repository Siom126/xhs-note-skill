"""Shared type settings for local composition and six-page checks."""
from functools import lru_cache
import hashlib
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from PIL import ImageFont

CACHE = Path.home() / ".xhs-note" / "fonts"
SANS = CACHE / "NotoSansSC-VF.ttf"
KAI = CACHE / "LXGWWenKai-Regular.ttf"
FONTS = {
    SANS: ("google/fonts/ff5f6bca9517e1875f133deba6cc680c1212a936/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf",
           17772300, "a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da"),
    KAI: ("lxgw/LxgwWenKai/f4cc16fa07f7d115135d203065e711d43c3076d3/fonts/TTF/LXGWWenKai-Regular.ttf",
          25928940, "2d73eea94ad808999d90c0000c239a84a33b09d4bc6ab6c5b8bbf1eda8a7fc8b"),
}


@lru_cache(maxsize=2)
def ensure_font(path):
    source, size, digest = FONTS[path]
    temp = None
    try:
        if path.is_file() and path.stat().st_size == size and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            return path
        path.parent.mkdir(parents=True, exist_ok=True)
        with urlopen("https://raw.githubusercontent.com/" + source, timeout=60) as response:
            data = response.read(size + 1)
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"{path.name} 下载校验失败，拒绝使用，请检查网络后重试")
        with NamedTemporaryFile(dir=path.parent, delete=False) as pending:
            temp = Path(pending.name)
            pending.write(data)
        temp.replace(path)
        return path
    except (OSError, HTTPException) as exc:
        raise ValueError(f"无法准备 {path.name}，请检查网络及缓存目录权限后重试：{exc}") from exc
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def ensure_fonts():
    for path in FONTS:
        ensure_font(path)


def roles(style):
    cover, title, body = {
        "parent": (900, 900, 500),
        "study": (800, 700, 400),
        "news": (900, 800, 500),
    }[style]
    result = {"封面": (cover, 90, 116), "标题": (title, 68, 88),
              "说明": (body, 30, 38), "标注": (700, 30, 38), "日期": (400, 24, 30)}
    if style == "parent":
        result["亲子短句"] = (None, 66, 84)
    return result


@lru_cache(maxsize=96)
def face(weight, size):
    path = KAI if weight is None else SANS
    font = ImageFont.truetype(str(ensure_font(path)), size)
    if weight is not None:
        font.set_variation_by_axes([weight])
    return font


def title_role(page, style):
    default = "封面" if page["n"] == 1 else "标题"
    role = page.get("title_role", default)
    if role != default and not (default == "标题" and style == "parent" and role == "亲子短句"):
        raise ValueError(f"本页不支持标题角色 {role}")
    return role


def check_text(text, weight, label):
    font = face(weight, 40)
    missing = bytes(font.getmask("\U0010ffff"))
    bad = sorted(c for c in set(text) if not c.isspace() and bytes(font.getmask(c)) == missing)
    if bad:
        raise ValueError(f"{label} 指定字体疑似缺字：{''.join(bad)}")


def check_types(story, style):
    specs = roles(style)
    for n, page in enumerate(story["六页"], 1):
        blocks = page.get("排字")
        text = page["图上文字"]
        if not isinstance(blocks, list) or (text is None and blocks):
            raise ValueError(f"P{n} 请核对排字数组，无字页用 []")
        pieces = []
        for block in blocks:
            if not isinstance(block, dict) or set(block) != {"角色", "字号", "文字"}:
                raise ValueError(f"P{n} 每段只填角色、字号、文字，禁止单独指定字体")
            role, size, part = block["角色"], block["字号"], block["文字"]
            if (not isinstance(role, str) or role not in specs or
                    (n == 1 and role in ("标题", "亲子短句")) or (n != 1 and role == "封面")):
                raise ValueError(f"P{n} 排字角色不适用：{role}")
            weight, low, high = specs[role]
            if type(size) is not int or not low <= size <= high:
                raise ValueError(f"P{n} {role} 须为 {low}–{high}px")
            if not isinstance(part, str) or not part.strip():
                raise ValueError(f"P{n} 排字文字不能为空")
            check_text(part, weight, f"P{n} {role}")
            pieces.append(part)
        if n == 1 and not any(b["角色"] == "封面" for b in blocks):
            raise ValueError("P1 请登记封面标题")
        if "".join("".join(pieces).split()) != "".join((text or "").split()):
            raise ValueError(f"P{n} 排字与图上文字不一致")


if __name__ == "__main__":
    try:
        ensure_fonts()
        print(CACHE)
    except ValueError as exc:
        raise SystemExit(str(exc))
