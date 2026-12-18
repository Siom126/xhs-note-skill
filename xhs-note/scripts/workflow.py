"""Shared checks for both independent production and local development."""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

from profile import style_id
from typography import check_types

SHOT_FIELDS = ("页码", "体验项目", "镜头编号", "原片编号", "新增信息")


def check_shots(path):
    """Check the maker's page-to-shot log. Visual identity and facts still need review."""
    pages, illustrated, photos = set(), set(), set()
    files, projects = {}, {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, delimiter="\t")
        if tuple(next(rows, [])) != SHOT_FIELDS:
            raise ValueError("选片表表头应为 " + "、".join(SHOT_FIELDS))
        for line, row in enumerate(rows, 2):
            if not row:
                continue
            if len(row) != len(SHOT_FIELDS) or not all(v.strip() for v in row):
                raise ValueError(f"选片表第 {line} 行请填满五列，空缺的项目或纯图解图位用 -")
            page, project, shot, name, detail = (v.strip() for v in row)
            if not re.fullmatch(r"[Pp]?0?[1-6]", page) or detail == "-":
                raise ValueError(f"选片表第 {line} 行需要 01–06 页码和新增信息")
            n = int(page[-1])
            pages.add(n)
            if shot == name == project == "-":
                illustrated.add(n)
                continue
            if shot == "-" or not re.fullmatch(r"img-[a-f0-9]{16}", name):
                raise ValueError(f"选片表第 {line} 行需要镜头编号和 inspect 原片编号，不能写路径")
            photos.add(n)
            shot = shot.casefold()
            if files.setdefault(name, shot) != shot:
                raise ValueError(f"选片表第 {line} 行同一原片需要沿用同一镜头编号")
            if project != "-":
                project = project.casefold()
                if projects.setdefault(shot, project) != project:
                    raise ValueError(f"选片表第 {line} 行同一镜头不能拆算多个项目")
    if len(pages) != 6 or illustrated & photos:
        raise ValueError("选片表须覆盖六页，有实拍的页面不登记为纯图解页")
    count, topics = len(set(files.values())), len(set(projects.values()))
    summary = f"独立实拍 {count} 张，实拍 {len(photos)} 页，纯图解 {len(illustrated)} 页，体验项目 {topics} 个"
    if count < 4 or topics < 2:
        raise ValueError(summary + "。请从同场补选，至少 4 个独立镜头和 2 个有实拍证据的体验项目")
    return summary


def story_template():
    pages = [{"页码": f"{n:02}", "画面与进展": "",
              "转入下页" if n < 6 else "回扣开篇": "", "图上文字": ""} for n in range(1, 7)]
    return {"整场叙事": "", "六页": pages}


def check_story(path, outline_only=False):
    """Check structure only. Review the actual turns and tone on exported images."""
    data = json.loads(path.read_text(encoding="utf-8-sig"))

    def filled(value):
        return isinstance(value, str) and value.strip() not in {"", "-", "待填", "待定", "…"}

    if not isinstance(data, dict) or not filled(data.get("整场叙事")):
        raise ValueError("请先写整场叙事，交代从哪里开始、经历什么变化、落在哪里")
    pages = data.get("六页")
    if not isinstance(pages, list) or len(pages) != 6:
        raise ValueError("叙事表需要按顺序写满六页")
    lines = [data["整场叙事"]]
    if data.get("账号口吻"):
        lines.insert(0, json.dumps(data["账号口吻"], ensure_ascii=False))
    for page, sample in zip(pages, story_template()["六页"]):
        n = sample["页码"]
        if not isinstance(page, dict) or page.get("页码") != n:
            raise ValueError(f"叙事表第 {n} 页缺失或顺序有误")
        for key in sample:
            if key != "图上文字" and not filled(page.get(key)):
                raise ValueError(f"叙事表第 {n} 页请填写{key}")
        if outline_only:
            turn = "回扣开篇" if n == "06" else "转入下页"
            lines.append(f'{n} {page["画面与进展"]}  →  {page[turn]}')
            continue
        caption = page.get("图上文字", "")
        if n != "01" and caption is None:
            if not filled(page.get("留白理由")):
                raise ValueError(f"第 {n} 页无新增文字，请填写留白理由")
            caption = "〔无新增文字〕" + page["留白理由"]
        if not filled(caption):
            raise ValueError(f"叙事表第 {n} 页请填写图上文字")
        lines.append(f"{n} {caption}")
    if not outline_only and "字体系列" in data:
        check_types(data, data["字体系列"])
    return "\n".join(lines)


def init_tables(work, style, voice=None):
    story = story_template()
    story["字体系列"] = style
    for page in story["六页"]:
        page["排字"] = []
    if voice:
        story["账号口吻"] = voice
    work.mkdir(parents=True, exist_ok=True)
    with (work / "选片表.tsv").open("x", encoding="utf-8-sig") as f:
        f.write("\t".join(SHOT_FIELDS) + "\n")
    with (work / "叙事.json").open("x", encoding="utf-8") as f:
        json.dump(story, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    new = commands.add_parser("init")
    new.add_argument("work", type=Path)
    new.add_argument("--style", required=True)
    commands.add_parser("coverage").add_argument("table", type=Path)
    story = commands.add_parser("story")
    story.add_argument("table", type=Path)
    story.add_argument("--outline-only", action="store_true")
    args = parser.parse_args()
    try:
        if args.action == "init":
            init_tables(args.work, style_id(args.style))
        elif args.action == "coverage":
            print(check_shots(args.table))
        else:
            print(check_story(args.table, args.outline_only))
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
