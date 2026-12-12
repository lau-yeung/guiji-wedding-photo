"""Create one or more standalone prompts. This helper never reads photos or uses the network."""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RATIOS = ["4:5", "3:4", "2:3", "1:1", "9:16", "3:2", "16:9"]
BIND = {
    "pair": "以所附合照为人物依据。原照观者左手边的人是 A，右手边的人是 B。",
    "pair_swap": "以所附合照为人物依据。原照观者右手边的人是 A，左手边的人是 B。",
    "singles": "所附两张单人照分别提供人物身份。第 1 张的人是 A，第 2 张的人是 B。",
    "singles_swap": "所附两张单人照分别提供人物身份。第 2 张的人是 A，第 1 张的人是 B。",
}
PATTERN = """请生成一张 {{ratio}} 的真实双人婚纱摄影作品。{{bind}}以下 A、B 始终指这两个人，换站位也不交换身份。分别保留两人的脸型、五官间距、眼皮和鼻唇形状、肤色、年龄感、发际线及可见的痣和个人特征。不融合面孔，不做统一网红脸，妆发适应本人。舍弃原照的衣着、姿态和背景。

场景｜{{scene}}
A 造型｜{{a}}
B 造型｜{{b}}
镜头｜{{frame}}
动作｜{{pose}}
光色｜{{light}}
细节｜{{detail}}

只拍这两位本人，呈现一个完整的摄影瞬间。保留自然皮肤纹理和衣料质感，手臂归属清楚，接触处有合理受力和阴影，首饰与五指分明。避免磨皮、重复四肢、硬贴脸、拼图、题字和水印。"""


def catalog():
    items = []
    for path in sorted((ROOT / "references").glob("[0-9][0-9].json")):
        item = json.loads(path.read_text(encoding="utf-8-sig"))
        if item["id"] != path.stem or len(item["shots"]) != 6:
            raise ValueError(f"编号或构图数量不符 {path.name}")
        items.append(item)
    return dict(styles=items, ratios=RATIOS, bind=BIND, pattern=PATTERN)


def render(style, shot, mode="pair", swap=False, ratio="4:5", a=None, b=None):
    values = {**style, **shot, "bind": BIND[mode + ("_swap" if swap else "")],
              "ratio": ratio, "a": a or style["a"], "b": b or style["b"]}
    if ratio in ("1:1", "3:2", "16:9"):
        values["frame"] = values["frame"].replace("竖向视野", "镜头")
    return re.sub(r"\{\{([a-z]+)\}\}", lambda m: values[m[1]], PATTERN)


def select(styles, choices):
    out = {}
    for key in choices:
        hits = 0
        for s in styles:
            for i, sh in enumerate(s["shots"], 1):
                code = f"{s['id']}-{i}"
                if key in (s["name"], s["id"], code, "all"):
                    hits += 1
                    out[code] = (s, sh)
        if not hits:
            raise ValueError(f"找不到 {key}，请用 --list 查看编号，如 01 或 01-1")
    return out


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ids", nargs="*", help="系列名、编号或构图编号，如 01 04-2。all 仅导出全部提示词")
    p.add_argument("--list", action="store_true", help="列出所有系列与构图")
    p.add_argument("--input", choices=["pair", "singles"], default="pair", help="pair 一张合照，singles 两张单人照")
    p.add_argument("--swap", action="store_true", help="互换两人的参考图绑定")
    p.add_argument("--ratio", choices=RATIOS, default="4:5")
    p.add_argument("--a", help="替换 A 的完整造型")
    p.add_argument("--b", help="替换 B 的完整造型")
    p.add_argument("--json", action="store_true", help="输出带编号的 JSON 数组")
    p.add_argument("--out", type=Path, help="写入新文件，不覆盖已有内容")
    args = p.parse_args()
    styles = catalog()["styles"]
    if args.list or not args.ids:
        rows = [f"{s['id']} {s['name']}  " + " / ".join(f"{n} {h['name']}" for n,h in enumerate(s["shots"], 1)) for s in styles]
        result = "\n".join(rows)
    else:
        try:
            chosen = select(styles, args.ids)
        except ValueError as exc:
            p.error(str(exc))
        records = [dict(id=code, style=style["name"], title=shot["name"],
                        prompt=render(style, shot, args.input, args.swap, args.ratio, args.a, args.b))
                   for code, (style, shot) in chosen.items()]
        if args.json:
            result = json.dumps(records, ensure_ascii=False, indent=2)
        elif len(records) == 1:
            result = records[0]["prompt"]
        else:
            result = "\n\n".join(f"【{r['id']}  {r['style']} · {r['title']}】\n{r['prompt']}" for r in records)
    if args.out:
        try:
            with args.out.open("x", encoding="utf-8") as out:
                out.write(result + "\n")
        except OSError as exc:
            p.error(str(exc))
    else:
        print(result)


if __name__ == "__main__":
    main()
