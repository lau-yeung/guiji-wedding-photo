"""Regenerate the offline album and the mobile prompt reference from the ten series."""
import argparse
import json

from wedding import ROOT, catalog, render

def build():
    data = catalog()
    series = data["styles"]
    if [s["id"] for s in series] != [f"{k:02d}" for k in range(1, 11)]:
        raise ValueError("十个系列的编号须为 01 到 10")
    seen = set()
    for style in series:
        for key in ("name", "tagline", "scene", "light", "a", "b"):
            if not style[key].strip():
                raise ValueError((style["id"], key))
        for shot in style["shots"]:
            for field in ("name", "frame", "pose", "detail"):
                if not shot[field].strip():
                    raise ValueError((style["id"], field))
            if shot["pose"] in seen:
                raise ValueError(shot["name"])
            seen.add(shot["pose"])
    source = (ROOT / "scripts" / "album.html").read_text(encoding="utf-8")
    assert source.count("/*CATALOG*/") == 1
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = source.replace("/*CATALOG*/", payload)
    lines = ["# 60 套双人婚纱照提示词", "",
             "[回到示范照片和安装方法](README.md)", "",
             "这里按 **一张合照、画面左边穿主纱或旗袍、右边穿西装、4:5** 预设。点开构图，复制整段并和你的合照一起发送给生图工具。每个系列的第 1 条附实测样片，其余 5 条为文字方案。", "",
             "A 穿婚纱或旗袍，B 穿西装。成片可换站位，身份仍按原照分配。两张单人照请把开头的合照说明替换成以下一句，也可以在选片册中切换。", "",
             "- 先传穿婚纱的人，写「第 1 张的人是 A，第 2 张的人是 B」。",
             "- 先传穿西装的人，写「第 1 张的人是 B，第 2 张的人是 A」。", "",
             " · ".join('[%s](#look-%s)' % (s['name'],s['id']) for s in series), ""]
    for s in series:
        lines += [f'<a id="look-{s["id"]}"></a>', "", f'## {s["id"]}　{s["name"]}', "",
                  f'<img src="assets/{s["id"]}.png" alt="{s["shots"][0]["name"]}" width="320">', ""]
        for n, sh in enumerate(s["shots"],1):
            lines += ["<details>", f'<summary>{s["id"]}-{n}　{sh["name"]}</summary>', "",
                      '~~~text', render(s, sh), '~~~', "", "</details>", ""]
    return {"index.html": html, "PROMPTS.md": "\n".join(lines)}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="检查图册、样片与提示词文件")
    args = parser.parse_args()
    for name, body in build().items():
        dest = ROOT / name
        if args.check:
            if dest.read_text(encoding="utf-8") != body:
                raise SystemExit(f"{name} 需运行 scripts/build.py 刷新")
        else:
            dest.write_bytes(body.encode("utf-8"))
    if args.check:
        for name in ["reference"] + [f"{k:02d}" for k in range(1, 11)]:
            with (ROOT / "assets" / (name + ".png")).open("rb") as f:
                if f.read(8) != b"\x89PNG\r\n\x1a\n":
                    raise SystemExit("无效样片 " + name)
    print("OK  10 series / 60 poses / offline album / prompt reference")
