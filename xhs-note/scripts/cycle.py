"""Keep local note packages separate from versioned skill source."""

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

import evaluate
from package import publish, topic_slug
from profile import load_profile, load_voice, style_id, venue_profile


REPO = Path(__file__).resolve().parents[2]
FOLDERS = {"parent": "亲子研学", "news": "AI教育科技资讯", "study": "研学活动记录"}
SHOT_FIELDS = ("页码", "体验项目", "镜头编号", "原片相对路径", "新增信息")
# Explicit list: no personal samples, output folders, local paths or images.
SOURCES = tuple("xhs-note/" + name for name in (
    "SKILL.md", "agents/openai.yaml",
    "references/composition-review.html", "references/composition.css",
    "references/evaluation.md",
    "references/evaluation-template.md", "references/exhibit-research.md",
    "references/production.md", "references/rules.md", "references/styles.md",
    "references/cycle.md", "scripts/composition.py", "scripts/evaluate.py",
    "scripts/package.py", "scripts/profile.py", "scripts/render.py", "scripts/cycle.py",
))


def git(*args):
    result = subprocess.run(
        ["git", "-c", f"safe.directory={REPO.as_posix()}", "-c", "credential.interactive=false",
         "-c", "core.quotepath=false", *args], cwd=REPO, text=True, encoding="utf-8",
        errors="replace", capture_output=True, timeout=120, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if result.returncode:
        raise ValueError(result.stderr.strip() or result.stdout.strip() or f"Git 操作失败 {args[0]}")
    return result.stdout.strip()


def destination():
    path = Path(git("config", "--local", "--get", "xhs.outputRoot")).resolve(strict=True)
    if path == REPO or REPO in path.parents or not path.is_dir():
        raise ValueError("输出目录必须独立于 Skill 仓库")
    if Path(load_profile(path)["archive_dir"]).resolve() != path / "02_试稿":
        raise ValueError("账号存档目录与桌面项目的 02_试稿 不符")
    return path


def check_origin():
    repo = git("config", "--local", "--get", "xhs.repository")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ValueError("请在本地仓库配置 xhs.repository")
    expected = f"https://github.com/{repo}.git"
    if (git("remote", "get-url", "--all", "origin") != expected or
            git("remote", "get-url", "--push", "--all", "origin") != expected):
        raise ValueError("远端与本项目绑定的 GitHub 仓库不一致")
    return repo


def source_digest():
    digest = hashlib.sha256()
    for name in SOURCES:
        path = REPO / name
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(f"源码文件无效 {name}")
        digest.update(name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def next_tag(tags):
    versions = [tuple(map(int, tag[1:].split("."))) for tag in tags
                if re.fullmatch(r"v\d+\.\d+\.\d+", tag)]
    major, minor, patch = max(versions, default=(0, 0, 0))
    return f"v{major}.{minor}.{patch + 1}"


def save(work, state, status):
    state["status"] = status
    with NamedTemporaryFile("w", dir=work, encoding="utf-8", delete=False) as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(f.name, work / "状态.json")


def paths(root, style, name):
    if style not in FOLDERS or not re.fullmatch(r"\d{8}_[\w-]+_v[1-9]\d*", name):
        raise ValueError("轮次编号不正确")
    result = tuple(root / sub / FOLDERS[style] / name for sub in ("04_生成历史", "02_试稿", "03_Eval"))
    if any(p.resolve() != p for p in result):
        raise ValueError("输出路径存在重定向")
    return result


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
            source = Path(name.replace("\\", "/"))
            if shot == "-" or name == "-" or source.anchor or ".." in source.parts or not source.suffix:
                raise ValueError(f"选片表第 {line} 行需要镜头编号和原片相对路径")
            photos.add(n)
            shot = shot.casefold()
            if files.setdefault(source.as_posix().casefold(), shot) != shot:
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
    return "\n".join(lines)


def start(root, style, topic, day, venue=None):
    context = venue_profile(root, venue) if venue is not None else None
    story = story_template()
    voice = load_voice(root)
    if voice:
        story["账号口吻"] = voice
    base = git("rev-parse", "HEAD")
    state = {"style": style, "base": base, "source": source_digest()}
    prefix = f"{day}_{topic_slug(topic)}"
    n = 1
    while True:
        name = f"{prefix}_v{n}"
        work, note, review = paths(root, style, name)
        if not note.exists() and not review.exists():
            try:
                work.mkdir(parents=True)
                break
            except FileExistsError:
                pass
        n += 1
    (work / "待交付").mkdir()
    (work / "选片表.tsv").write_text("\t".join(SHOT_FIELDS) + "\n", encoding="utf-8-sig")
    (work / "叙事.json").write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
    if context is not None:
        (work / "展厅与项目.json").write_text(json.dumps(context, ensure_ascii=False, indent=2), encoding="utf-8")
        state["venue"] = venue
    state.update(id=f"{style}/{name}", note=str(note), review=str(review), shot_log=True, story_log=True)
    save(work, state, "制作中")
    print("轮次", state["id"], "\n工作目录", work, "\n逐页选片", work / "选片表.tsv", "\n交付输入", work / "待交付")
    return state["id"]


def fingerprint(path):
    if path.is_symlink() or path.resolve() != path or any(
            p.is_symlink() or p.resolve() != p for p in path.rglob("*")):
        raise ValueError("请将九件套实际文件放入交付目录")
    errors, digest = evaluate.inspect(path)
    if errors:
        raise ValueError("\n".join(errors))
    return digest


def remote_refs():
    refs = {}
    for line in git("ls-remote", "--refs", "origin", "refs/heads/main", "refs/tags/v*").splitlines():
        sha, ref = line.split()
        refs[ref] = sha
    return refs


def release(work, state):
    repo = check_origin()
    if git("branch", "--show-current") != "main":
        raise ValueError("当前分支不是 main，保留本地成果，暂停升版")
    base = state["base"]
    head = git("rev-parse", "HEAD")
    staged = set(git("diff", "--cached", "--name-only").splitlines())
    if staged - set(SOURCES):
        raise ValueError("暂存区含本轮范围外的文件，暂停升版")
    if head == base and not git("status", "--porcelain", "--", *SOURCES):
        save(work, state, "已归档，Skill 无变更")
        return
    refs = remote_refs()
    main = "refs/heads/main"
    if "tag" not in state:
        if head == base and refs.get(main) == base:
            state["tag"] = next_tag(key.split("/")[-1] for key in refs if key.startswith("refs/tags/"))
        else:
            # Sibling notes started at the same base can share the first verified release.
            # The parent, exact commit message, allowed paths and clean source are checked below.
            tags = [ref.removeprefix("refs/tags/") for ref, sha in refs.items()
                    if sha == head and re.fullmatch(r"refs/tags/v\d+\.\d+\.\d+", ref)]
            if (head == base or refs.get(main) != head or len(tags) != 1 or
                    source_digest() != state["source"] or
                    git("log", "-1", "--format=%s") != f"chore(xhs-note): {tags[0]} [{state['source'][:12]}]" or
                    git("rev-parse", "HEAD^") != base):
                raise ValueError("本轮开始后 main 变化，保留本地成果，请先核对远端")
            state["tag"] = tags[0]
        save(work, state, "待提交")
    tag = state["tag"]
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise ValueError("版本号格式错误")
    ref = "refs/tags/" + tag
    message = f"chore(xhs-note): {tag} [{state['source'][:12]}]"
    if head == base:
        if refs.get(main) != base or ref in refs or git("tag", "--list", tag):
            raise ValueError("main 已更新或版本被占用，暂停升版")
        git("add", "--", *SOURCES)
        files = set(git("diff", "--cached", "--name-only").splitlines())
        if not files or files - set(SOURCES) or source_digest() != state["source"]:
            raise ValueError("提交范围或源码内容已变化，暂停升版")
        git("commit", "-m", message, "--only", "--", *SOURCES)
        head = git("rev-parse", "HEAD")
    if (git("log", "-1", "--format=%s") != message or git("rev-parse", "HEAD^") != base
            or set(git("diff", "--name-only", base, head).splitlines()) - set(SOURCES)
            or git("status", "--porcelain", "--", *SOURCES)):
        raise ValueError("当前提交与本轮源码不一致，暂停推送")
    state.update(commit=head, url=f"https://github.com/{repo}/tree/{tag}")
    save(work, state, "待同步")
    if refs.get(main) == base and ref not in refs:
        git("push", "--atomic", "--no-follow-tags", "origin", f"{head}:{main}", f"{head}:{ref}")
        refs = remote_refs()
    if refs.get(main) != head or refs.get(ref) != head:
        raise ValueError("远端主分支和版本标签尚未同时确认，禁止覆盖，保留本轮待同步")
    if not git("tag", "--list", tag):
        git("tag", "--no-sign", tag, head)
    save(work, state, "已同步")


def finish(root, ident):
    style, _, name = ident.partition("/")
    work, note, review = paths(root, style, name)
    state = json.loads((work / "状态.json").read_text(encoding="utf-8"))
    if (state["id"], state["style"], state["note"], state["review"]) != (ident, style, str(note), str(review)):
        raise ValueError("本轮记录和输出路径不一致")
    if state["status"] in {"已同步", "已归档，Skill 无变更"}:
        print(state["status"], state.get("url", ""), note)
        return
    if state["source"] != source_digest():
        raise ValueError("本轮开始后 Skill 有改动，请用最新源码新开一轮")
    if state.get("shot_log"):
        state["coverage"] = check_shots(work / "选片表.tsv")
        print("按选片记录核对", state["coverage"])
    if state.get("story_log"):
        print("六页文案连读", check_story(work / "叙事.json"), sep="\n")
    source = work / "待交付"
    digest = fingerprint(source)
    if state.get("fingerprint", digest) != digest:
        raise ValueError("本轮九件套已改变，请另存新版")
    if "fingerprint" not in state:
        if note.exists() or review.exists():
            raise ValueError("归档位置被占用，请另开一轮")
        state["fingerprint"] = digest
        save(work, state, "已校验")
    if not note.exists():
        note.parent.mkdir(parents=True, exist_ok=True)
        publish(source, note.parent, name, exact=True)
    if fingerprint(note) != digest:
        raise ValueError("归档指纹有差异，保留现有文件")
    if not review.exists():
        if evaluate.prepare(note, review, style):
            raise ValueError("评估预检失败")
    record = (review / "review.md").read_text(encoding="utf-8-sig")
    if f"九件套指纹　`{digest}`" not in record or not (review / "preview.html").is_file():
        raise ValueError("评估记录不完整或指纹不匹配")
    save(work, state, "已归档，待同步")
    print("成品", note, "\n评估", review)
    release(work, state)
    print(state["status"], state.get("url", ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("root")
    sub.add_parser("status")
    new = sub.add_parser("start")
    new.add_argument("--style", required=True)
    new.add_argument("--topic", required=True)
    new.add_argument("--date", help="YYYYMMDD")
    new.add_argument("--venue", help="已与本场实拍核对的展厅资料编号，可省略")
    story = sub.add_parser("story", help="检查六页叙事或连读图上文字，不归档或升版")
    story.add_argument("table", type=Path)
    story.add_argument("--outline-only", action="store_true", help="只读故事与转场，可暂留空图上文字")
    sub.add_parser("finish").add_argument("id")
    sub.add_parser("coverage", help="只检查选片表，不归档或升版").add_argument("table", type=Path)
    args = parser.parse_args()
    if args.action == "story":
        print(check_story(args.table, args.outline_only))
        return
    if args.action == "coverage":
        print(check_shots(args.table))
        return
    root = destination()
    if args.action == "root":
        print(root)
    elif args.action == "start":
        day = datetime.strptime(args.date, "%Y%m%d") if args.date else datetime.now(timezone(timedelta(hours=8)))
        start(root, style_id(args.style), args.topic, day.strftime("%Y%m%d"), args.venue)
    elif args.action == "finish":
        finish(root, args.id)
    else:
        print("桌面项目", root, "\n仓库", check_origin(), "\n分支", git("branch", "--show-current"),
              "\n按本地标签推算下个版本", next_tag(git("tag", "--list").splitlines()),
              "\n源码指纹", source_digest())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"本轮未完成，保留现有记录。{exc}")
