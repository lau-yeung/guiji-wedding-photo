"""把 wedding.py 的提示词接到一个只负责渲染的生图界面上。

宿主（如 TRAE）的 GenerateImage 不接受参考图时，用这里的三个子命令接管
提示词编排、参考图准备和落地处理，渲染那一步交给浏览器里的生图界面。

    python3 scripts/imgen.py build 01-3 --refs A-id.jpg A-recent.jpg B-id.jpg B-recent.jpg
    python3 scripts/imgen.py paste out/jobs/01-3.json 3
    python3 scripts/imgen.py fetch out/jobs/01-3.json "<图片直链>" --trim-bottom 72
    python3 scripts/imgen.py status
"""

import argparse
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wedding  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
JOBS = ROOT / "out" / "jobs"
REFS = ROOT / "out" / "inputs" / "refs"

# 四张参考（A 证件照、A 近照、B 证件照、B 近照）时，用外貌特征绑定身份，
# 不依赖上传顺序，避免界面把参考图顺序打乱后串脸。
BIND4 = (
    "所附照片为同一对当事人的证件照与近照：戴圆眶细边金属眼镜的男性是 B，"
    "圆脸长发的女性是 A；证件照用于定五官比例，近照用于定当前脸型与笑态。"
    "若图片张数或顺序与描述不符，仍按此绑定。"
)


def build(codes, refs, ratio, binding, outdir, swap):
    if len(refs) != 4:
        raise SystemExit("参考图需要 4 张：A 证件照、A 近照、B 证件照、B 近照")
    catalog = wedding.catalog()
    chosen = wedding.select(catalog["styles"], codes)
    REFS.mkdir(parents=True, exist_ok=True)
    copies = []
    for i, src in enumerate(refs, 1):
        src = Path(src).expanduser()
        if not src.exists():
            raise SystemExit(f"找不到参考图 {src}")
        dst = REFS / f"{i:02d}-{src.stem}.png"
        subprocess.run(
            ["sips", "-s", "format", "png", "-Z", "1400", str(src), "--out", str(dst)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        copies.append(str(dst))

    JOBS.mkdir(parents=True, exist_ok=True)
    made = []
    for code, (style, shot) in chosen.items():
        prompt = wedding.render(style, shot, mode="singles", swap=swap, ratio=ratio)
        prompt = prompt.replace(
            wedding.BIND["singles" + ("_swap" if swap else "")], binding
        ).replace("请生成一张", "请生成一张竖版", 1)
        title = shot.get("name") or shot.get("title") or ""
        job = {
            "code": code,
            "title": title,
            "ratio": ratio,
            "refs": copies,
            "prompt": prompt,
            "out": str(Path(outdir) / f"{code}-{title}-豆包.jpg"),
        }
        path = JOBS / f"{code}.json"
        path.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
        made.append(path)
        print(f"[{code}] {title} -> {path}")
    return made


def paste(job_path, index):
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    refs = job["refs"]
    if not 1 <= index <= len(refs):
        raise SystemExit(f"序号需在 1 到 {len(refs)} 之间")
    target = refs[index - 1]
    if not Path(target).exists():
        raise SystemExit(f"参考图不存在：{target}")
    script = (
        'set the clipboard to (read (POSIX file "{}") as «class PNGf»)'
        .format(target)
    )
    subprocess.run(["osascript", "-e", script], check=True)
    print(f"已把第 {index} 张压入剪贴板：{target}")


def fetch(job_path, url, trim_bottom):
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    dst = Path(job["out"])
    dst.parent.mkdir(parents=True, exist_ok=True)
    raw = dst.with_suffix(".src.png")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        raw.write_bytes(resp.read())
    if trim_bottom:
        subprocess.run(
            ["sips", "--cropOffset", "0", "0", "--cropToHeightWidth",
             str(current_height(raw) - trim_bottom), str(current_width(raw)),
             "-s", "format", "jpeg", str(raw), "--out", str(dst)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    else:
        subprocess.run(
            ["sips", "-s", "format", "jpeg", str(raw), "--out", str(dst)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    raw.unlink()
    print(f"已保存 {dst}")


def _dimension(path, key):
    out = subprocess.run(["sips", "-g", key, str(path)], check=True,
                         capture_output=True, text=True).stdout
    return int(out.strip().rsplit(":", 1)[1])


def current_height(path):
    return _dimension(path, "pixelHeight")


def current_width(path):
    return _dimension(path, "pixelWidth")


def status():
    done = {}
    codes = set()
    for path in sorted((ROOT / "out").glob("[0-9][0-9]-[0-9]-*.jpg")):
        code = "-".join(path.stem.split("-")[:2])
        codes.add(code)
        done.setdefault(code.split("-")[0], []).append(path.name)
    for key in sorted(done):
        print(key, " ".join(done[key]))
    missing = [p.stem for p in JOBS.glob("*.json") if p.stem not in codes]
    if missing:
        print("待出图：", " ".join(sorted(missing)))


def main():
    parser = argparse.ArgumentParser(description="提示词编排 + 界面生图落地")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_build = sub.add_parser("build", help="生成任务文件与提示词")
    p_build.add_argument("codes", nargs="+", help="编号，如 01-3 或 03")
    p_build.add_argument("--refs", nargs=4, required=True,
                         help="A 证件照 A 近照 B 证件照 B 近照")
    p_build.add_argument("--ratio", default="3:4")
    p_build.add_argument("--binding", default=BIND4, help="身份绑定句")
    p_build.add_argument("--outdir", default=str(ROOT / "out"))
    p_build.add_argument("--swap", action="store_true")

    p_paste = sub.add_parser("paste", help="把第 N 张参考图压入剪贴板")
    p_paste.add_argument("job")
    p_paste.add_argument("index", type=int)

    p_fetch = sub.add_parser("fetch", help="下载直链并按编号命名")
    p_fetch.add_argument("job")
    p_fetch.add_argument("url")
    p_fetch.add_argument("--trim-bottom", type=int, default=0,
                         help="裁掉底部像素，用于去掉界面水印")

    sub.add_parser("status", help="查看已出图与待出图")

    args = parser.parse_args()
    if args.cmd == "build":
        build(args.codes, args.refs, args.ratio, args.binding, args.outdir, args.swap)
    elif args.cmd == "paste":
        paste(args.job, args.index)
    elif args.cmd == "fetch":
        fetch(args.job, args.url, args.trim_bottom)
    elif args.cmd == "status":
        status()


if __name__ == "__main__":
    main()
