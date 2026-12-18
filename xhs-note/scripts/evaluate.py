"""Prepare a local review or recompute the scores in a Chinese review sheet."""

import argparse
import hashlib
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from html import escape
from pathlib import Path

from package import FILES, IMAGE_NAMES, check_package
from profile import style_id


TEMPLATE = Path(__file__).resolve().parents[1] / "references" / "evaluation-template.md"
WEIGHTS = {"V1": 15, "V2": 10, "V3": 12, "V4": 8, "V5": 5}
OPS = {"O1": 3, "O2": 3, "O3": 3, "O4": 1}
GATES = ("H1", "H2", "H3", "H4", "H5", "H6", "A", "B", "C")
PAGES = tuple(f"P{i}" for i in range(1, 7))
STYLES = {"parent": "亲子研学", "news": "AI 教育科技资讯", "study": "研学活动记录"}


def inspect(root):
    if not root.is_dir():
        raise ValueError(f"找不到样稿目录 {root}")
    errors = check_package(root)
    # package.py publishes only the nine expected files. Flag mixed drafts here.
    extras = sorted(p.relative_to(root).as_posix() for p in root.rglob("*")
                    if p.is_file() and p.relative_to(root).as_posix() not in FILES)
    if extras:
        errors.append("包内多余文件 " + "、".join(extras))
    if errors:
        return errors, "未生成"
    digest = hashlib.sha256()
    for name in sorted(FILES):
        digest.update(hashlib.sha256((root / name).read_bytes()).hexdigest().encode("ascii"))
    return [], digest.hexdigest()


def preview(root):
    """Render the exported files directly. No copies, screenshots or remote assets."""
    figures = []
    for n, name in enumerate(IMAGE_NAMES, 1):
        path = root / "images" / name
        content = (f'<img src="{escape(path.as_uri())}" alt="P{n} 无法显示，请查原包">'
                   if path.is_file() else f'<p>缺少 {name}</p>')
        figures.append(f'<figure><figcaption>P{n}</figcaption>{content}</figure>')
    return """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file:; style-src 'unsafe-inline'">
<title>六图审阅 · 仅供看片</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#e9eae7;color:#183334;font:15px system-ui,sans-serif}
header{position:sticky;top:0;padding:14px 20px;background:#fff;border-bottom:1px solid #c4cdca}
input{position:absolute;opacity:0}label{cursor:pointer;display:inline-block;padding:8px 12px;border-radius:5px}
input:checked+label{background:#174b43;color:white}input:focus-visible+label{outline:3px solid #d97b27}
main{display:flex;flex-wrap:wrap;gap:18px;padding:16px;justify-content:center;width:max-content;min-width:100%}
figure{margin:0;width:360px}figcaption{margin:0 0 6px;font-weight:600}img{display:block;width:100%;height:auto}
body:has(#first:checked) figure:not(:first-child){display:none}
body:has(#wide:checked) figure{width:390px}
body:has(#full:checked) figure{width:1080px}
@supports selector(body:has(input)){main{width:100%}figure{flex:none}main{justify-content:safe center}}
small{display:block;margin-top:8px;color:#45615e}
</style>
<header><strong>六图审阅　</strong>
<input name="w" type="radio" id="first" checked><label for="first">封面 360</label>
<input name="w" type="radio" id="small"><label for="small">六页 360</label>
<input name="w" type="radio" id="wide"><label for="wide">六页 390</label>
<input name="w" type="radio" id="full"><label for="full">原尺寸 1080</label>
<small>浏览器缩放 100% · 先记第一眼，再按 P1–P6 顺序看。仅限本地预览，禁止用作成品。</small></header>
<main>""" + "\n".join(figures) + "</main></html>\n"


def prepare(root, out, style):
    if out == root or root in out.parents:
        raise ValueError("评估目录须在样稿包外")
    if out.exists():
        raise ValueError("评估目录已存在，请换用新版本目录以保留记录")
    errors, fingerprint = inspect(root)
    fields = {"稿件": root.name, "风格": STYLES[style_id(style)], "样稿路径": str(root),
              "指纹": fingerprint, "预检": "、".join(errors) or "文件结构通过，待人工验收"}
    template = TEMPLATE.read_text(encoding="utf-8")
    record = re.sub(r"\{\{([^}]+)\}\}", lambda m: fields[m[1]], template)
    html = preview(root)
    out.mkdir(parents=True)
    # Keep the rubric used for this review. Only its template is local to the snapshot.
    def reference(match):
        file, _, anchor = match[1].partition("#")
        if file == TEMPLATE.name or not file or ":" in file:
            return match[0]
        uri = (TEMPLATE.parent / file).resolve().as_uri()
        return "](" + uri + ("#" + anchor if anchor else "") + ")"

    rubric = TEMPLATE.with_name("evaluation.md").read_text(encoding="utf-8")
    (out / "evaluation.md").write_text(re.sub(r"\]\(([^)]+)\)", reference, rubric), encoding="utf-8")
    (out / TEMPLATE.name).write_text(template, encoding="utf-8")
    (out / "review.md").write_text(record, encoding="utf-8")
    (out / "preview.html").write_text(html, encoding="utf-8")
    print(out / "review.md", out / "preview.html", fields["预检"], sep="\n")
    return int(bool(errors))


def read_rows(record):
    keys = (*PAGES, *GATES, *WEIGHTS, *OPS)
    rows = {}
    for line in record.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        key = cells[0]
        if key not in keys:
            continue
        if key in rows:
            raise ValueError(f"{key} 重复，请保留一行")
        # Only the score columns are positional. Notes may include additional pipes.
        needed = 9 if key in PAGES else 3
        if len(cells) < needed:
            raise ValueError(f"{key} 缺少评分栏")
        rows[key] = cells
    missing = [key for key in keys if key not in rows]
    if missing:
        raise ValueError("缺行 " + "、".join(missing))
    return rows


def points(raw, count, allowed, key):
    values = [v.strip() for v in raw.split("/")]
    if len(values) != count or any(v != "?" and (len(v) != 1 or v not in allowed) for v in values):
        raise ValueError(f"{key} 需要 {count} 个值，每个可选 {'、'.join(allowed)} 或 ?")
    return [None if v == "?" else int(v) for v in values]


def display(number):
    return str(Decimal(number).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def score(record, root=None):
    rows = read_rows(record)
    failed, pending = [], []
    if root:
        errors, fingerprint = inspect(root)
        match = re.search(r"(?m)^- 九件套指纹\s+`([a-f0-9]{64})`", record)
        if errors:
            failed.extend(errors)
        elif not match or fingerprint != match[1]:
            raise ValueError("指纹缺失或与样稿不符，请对这个版本重新准备记录")
        else:
            print("文件预检及九件套指纹匹配")
    else:
        print("仅按填写值试算，未比对原包")
    for key in PAGES:
        cells = rows[key]
        count = 7 if key == "P1" else 6
        if count == 6 and cells[7] != "—":
            raise ValueError(f"{key} 的 L 栏只填 —")
        values = points("/".join(cells[1:count+1]), count, "012", key)
        for item, value in zip("FMNRSTL", values):
            if value == 0:
                failed.append(f"{key}.{item}")
            elif value is None:
                pending.append(f"{key}.{item}")
        result = "?" if None in values else str(sum(values))
        print(f"{key} {result}/{count * 2}")
        if cells[8] not in (f"?/{count * 2}", f"{result}/{count * 2}"):
            raise ValueError(f"{key} 小计应为 {result}/{count * 2}")
    for key in GATES:
        status = rows[key][2]
        if status == "返修":
            failed.append(key)
        elif status == "待核":
            pending.append(key)
        elif status != "通过":
            raise ValueError(f"{key} 只填通过、返修或待核")
    totals = []
    for name, group in (("视觉", WEIGHTS), ("运营", OPS)):
        total, missing = 0, []
        for key, n in group.items():
            visual = key in WEIGHTS
            values = points(rows[key][2], 1 if visual else n, "01234" if visual else "0135", key)
            if None in values:
                missing.append(key)
            else:
                total += n * values[0] / 4 if visual else sum(values)
        pending.extend(missing)
        totals.append(None if missing else total)
        print(name, "待评" if missing else display(total) + "/50")
        if not missing and total < 35:
            failed.append(name + "低于35")
    if None not in totals:
        total = sum(totals)
        print("合计", display(total) + "/100")
        if total < 80:
            failed.append("合计低于80")
    else:
        print("合计 待评")
    for key, cells in rows.items():
        index = 9 if key in PAGES else 3
        if not any(cells[index:]):
            pending.append(key + "缺评语")
    if failed:
        print("返修项", "、".join(failed))
    if pending:
        print("待核项", "、".join(pending))
    print("试算结论", "返修" if failed else "待核" if pending else "通过，须人工确认依据")
    return int(bool(failed or pending))


def main():
    parser = argparse.ArgumentParser(description="准备六图评估记录，或复算人工填写的分数")
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("prepare", help="在新目录生成记录和本地看片页")
    init.add_argument("package", type=Path)
    init.add_argument("out", type=Path)
    init.add_argument("--style", required=True, help="parent / news / study")
    calc = sub.add_parser("score", help="复算记录，按需重新比对九件套")
    calc.add_argument("record", type=Path)
    calc.add_argument("--package", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            return prepare(args.package.resolve(), args.out.resolve(), args.style)
        return score(args.record.read_text(encoding="utf-8-sig"), args.package)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
