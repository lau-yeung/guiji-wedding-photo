"""用 Playwright 驱动豆包创作页，把 imgen.py 生成的 job 渲染成图。

登录一次后 profile 复用：
    python3 scripts/render_doubao.py login
    python3 scripts/render_doubao.py run out/jobs/02-2.json
"""

import argparse
import json
import re
import subprocess
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

URL = "https://www.doubao.com/chat/create-image"
PROFILE = Path.home() / "Library/Caches" / "doubao-profile"
SHOT = Path("/tmp")
EDITOR = "[contenteditable=true]"
RESULT_JS = """() => {
    const list = [...document.querySelectorAll('img')];
    const hit = list.filter(im => (im.currentSrc||im.src||'').includes('rc_gen_image')
        && !(im.currentSrc||im.src||'').includes('cthumb')
        && im.naturalWidth >= 1000);
    return hit.length ? hit[hit.length-1].src : '';
}"""
# 只认生图额度相关的整句。侧边栏里历史会话标题可能就叫「…免费额度已用完」，
# 用泛化的「额度已用完」会误判，因此改为较长的特征句，并与基准值比较。
QUOTA_HINTS = ("图片生成免费额度已用完", "今日免费额度已用完", "开通订阅畅享更多额度")
# 缩略图与参考图的平均像素差（0-255，RGB），超过就认定贴错了图。
# 实测同图经缩放 / 压缩 / 裁剪 / 留白后差异 <=31，不同照片与无关图 >=51。
REF_DIFF_LIMIT = 42.0


def set_clip_image(path):
    subprocess.run(
        ["osascript", "-e",
         'set the clipboard to (read (POSIX file "{}") as «class PNGf»)'.format(path)],
        check=True,
    )


def set_clip_text(text):
    subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)


def open_page(ctx):
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_selector(EDITOR, timeout=30000)
    time.sleep(3.5)
    return page


def logged_in(page):
    body = page.locator("body").inner_text()
    return "登录" not in body


def img_count(page):
    return page.evaluate("document.querySelectorAll('[class*=image] img').length")


def editor_len(page):
    return page.evaluate(
        "(document.querySelector('[contenteditable=true]')||{innerText:''}).innerText.length"
    )


def quota_hits(page):
    body = page.locator("body").inner_text()
    return sum(body.count(hint) for hint in QUOTA_HINTS)


def quota_guard(page, code, base):
    if quota_hits(page) <= base:
        return
    page.screenshot(path=str(SHOT / f"doubao-{code}-quota.png"))
    raise SystemExit(
        f"豆包提示图片生成额度已用完，已停止。截图 {SHOT / f'doubao-{code}-quota.png'}；"
        "等额度重置或开通订阅后再跑"
    )


def recover_result(page, prompt):
    """发送后页面可能停在别的会话，成图已经生成却抓不到。
    按本次提示词的镜头句到最近几个会话里认领，避免拿到其他任务的图。"""
    match = re.search(r"镜头｜(.{10,24})", prompt)
    key = match.group(1) if match else prompt[-60:-20]
    hrefs = page.evaluate(
        """() => [...document.querySelectorAll('a[href*="/chat/"]')]
            .map(a => a.getAttribute('href'))
            .filter(h => h && !h.includes('create-image'))"""
    )
    tried = 0
    for href in dict.fromkeys(hrefs):
        if tried >= 4:
            break
        tried += 1
        url = href if href.startswith("http") else "https://www.doubao.com" + href
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(4)
            if key not in page.locator("body").inner_text():
                continue
            found = page.evaluate(RESULT_JS)
            if found:
                print(f"当前页没等到，已在会话 {href} 找回成图")
                return found
        except Exception as exc:
            print("查找会话失败：", exc)
    return ""


def tile_handles(page):
    tiles = []
    for handle in page.query_selector_all("[aria-label]"):
        label = handle.get_attribute("aria-label") or ""
        if re.search(r"\.(png|jpe?g|webp)$", label, re.I):
            tiles.append(handle)
    return tiles


def _vec(img):
    rgb = img.convert("RGB").resize((32, 32))
    return [v for px in rgb.getdata() for v in px]


def _diff(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def _trim_border(img):
    """去掉截图自带的纯色边框 / 圆角留白，避免被误判成另一张图。"""
    rgb = img.convert("RGB")
    corner = rgb.getpixel((0, 0))
    bg = Image.new("RGB", rgb.size, corner)
    diff = ImageChops.difference(rgb, bg).convert("L").point(lambda v: 255 if v > 18 else 0)
    box = diff.getbbox()
    if box:
        w, h = rgb.size
        bw, bh = box[2] - box[0], box[3] - box[1]
        if bw > w * 0.3 and bh > h * 0.3 and (bw < w or bh < h):
            return rgb.crop(box)
    return rgb


def _crop_candidates(ref, ratio):
    """界面缩略图可能按任意位置裁剪，按上中下 / 左中右和几种缩放各取一版再比。"""
    rw, rh = ref.size
    crops = [ref]
    for scale in (1.0, 0.8, 1.25):
        if rw / rh > ratio:
            nw = max(1, min(rw, int(rh * ratio * scale)))
            nh = rh
        else:
            nw = rw
            nh = max(1, min(rh, int(rw / ratio * scale)))
        for pos in (0.0, 0.5, 1.0):
            left = int((rw - nw) * pos)
            top = int((rh - nh) * pos)
            crops.append(ref.crop((left, top, left + nw, top + nh)))
    return crops


def image_diff(thumb_path, ref_path):
    raw = Image.open(thumb_path)
    ref = Image.open(ref_path)
    thumbs = [raw, _trim_border(raw)]
    best = None
    for thumb in thumbs:
        tw, th = thumb.size
        if not tw or not th:
            continue
        tv = _vec(thumb)
        for cand in _crop_candidates(ref, tw / th):
            d = _diff(tv, _vec(cand))
            best = d if best is None else min(best, d)
    return best if best is not None else 255.0


def contact_sheet(pairs, path):
    cell_w, cell_h = 220, 260
    sheet = Image.new("RGB", (cell_w * 2, cell_h * len(pairs)), "white")
    for i, (thumb, ref) in enumerate(pairs):
        for j, src in enumerate((thumb, ref)):
            im = Image.open(src).convert("RGB")
            im.thumbnail((cell_w - 10, cell_h - 10))
            sheet.paste(im, (j * cell_w + 5, i * cell_h + 5))
    sheet.save(path)


def verify_refs(page, code, refs):
    """逐张比对界面缩略图与本机参考图，贴错图时宁可停下也不发送。"""
    tiles = tile_handles(page)
    print(f"reference tiles {len(tiles)}")
    if len(tiles) != len(refs):
        page.screenshot(path=str(SHOT / f"doubao-{code}-tiles.png"))
        raise SystemExit(f"参考图数量不对：{len(tiles)}")
    rows, pairs = [], []
    for i, tile in enumerate(tiles, 1):
        shot = SHOT / f"doubao-{code}-thumb{i}.png"
        tile.screenshot(path=str(shot))
        row = [image_diff(shot, ref) for ref in refs]
        rows.append(row)
        pairs.append((shot, refs[row.index(min(row))]))
    sheet = SHOT / f"doubao-{code}-refcheck.png"
    contact_sheet(pairs, sheet)
    print(f"参考图对照（左缩略图 / 右匹配到的参考图）{sheet}")

    problems, used = [], set()
    for i, row in enumerate(rows, 1):
        best = min(range(len(row)), key=lambda j: row[j])
        print(f"thumb {i}: 最接近参考图 {best + 1}，差异 {row[best]:.1f}")
        if row[best] > REF_DIFF_LIMIT:
            problems.append(f"第 {i} 张缩略图与四张参考图都不像（最小差异 {row[best]:.1f}）")
        used.add(best)
    if len(used) != len(refs):
        problems.append("缩略图没有覆盖全部四张参考图，可能贴重或贴错")
    if problems:
        raise SystemExit("；".join(problems) + f"。已停止发送，对照图 {sheet}")


def login(minutes):
    PROFILE.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(PROFILE), headless=False, viewport={"width": 1440, "height": 960},
            args=["--no-first-run"],
        )
        page = open_page(ctx)
        for sel in ("[aria-label*='关闭']", "[aria-label*='close']", "[class*=close]"):
            try:
                page.locator(sel).last.click(timeout=2000)
                break
            except Exception:
                continue
        time.sleep(1)
        try:
            page.get_by_text("登录", exact=True).first.click(timeout=5000)
            print("已点开登录面板")
        except Exception:
            print("没找到登录按钮，可能已登录或面板已开")
        time.sleep(3)
        deadline = time.time() + minutes * 60
        while time.time() < deadline:
            page.screenshot(path=str(SHOT / "doubao-login.png"))
            if logged_in(page):
                print("LOGIN_OK")
                page.screenshot(path=str(SHOT / "doubao-login.png"))
                time.sleep(2)
                ctx.close()
                return
            time.sleep(10)
        page.screenshot(path=str(SHOT / "doubao-login.png"))
        ctx.close()
        raise SystemExit("登录超时")


def run(job_path, wait):
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    code = job["code"]
    refs = job["refs"]
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(PROFILE), headless=False, viewport={"width": 1440, "height": 960},
            args=["--no-first-run"],
        )
        page = open_page(ctx)
        if not logged_in(page):
            page.screenshot(path=str(SHOT / f"doubao-{code}-login.png"))
            ctx.close()
            raise SystemExit("豆包未登录，先跑 login")
        quota_base = quota_hits(page)
        try:
            quota_guard(page, code, quota_base)
        except SystemExit:
            ctx.close()
            raise

        page.locator(EDITOR).first.click()
        before = img_count(page)
        for i, ref in enumerate(refs, 1):
            set_clip_image(ref)
            page.locator(EDITOR).first.click()
            page.keyboard.press("Meta+v")
            time.sleep(3.0)
            now = img_count(page)
            print(f"ref {i}: img {before} -> {now}")
            if now <= before:
                page.screenshot(path=str(SHOT / f"doubao-{code}-ref{i}-fail.png"))
                ctx.close()
                raise SystemExit(f"第 {i} 张参考图没贴上")
            before = now
        try:
            verify_refs(page, code, refs)
        except SystemExit:
            ctx.close()
            raise

        set_clip_text(job["prompt"])
        page.locator(EDITOR).first.click()
        page.keyboard.press("Meta+v")
        time.sleep(2.5)
        got = editor_len(page)
        print(f"prompt len {got}")
        if got < 600:
            page.screenshot(path=str(SHOT / f"doubao-{code}-prompt-fail.png"))
            ctx.close()
            raise SystemExit("提示词没写进去")
        page.screenshot(path=str(SHOT / f"doubao-{code}-ready.png"))

        page.locator("button[aria-label='发送']").first.click()
        url = ""
        deadline = time.time() + wait
        tick = 0
        while time.time() < deadline:
            time.sleep(5)
            tick += 1
            try:
                quota_guard(page, code, quota_base)
            except SystemExit:
                ctx.close()
                raise
            url = page.evaluate(RESULT_JS)
            if url:
                break
            if tick == 18:
                url = recover_result(page, job["prompt"])
                if url:
                    break
            if tick % 6 == 0:
                page.screenshot(path=str(SHOT / f"doubao-{code}-t{tick}.png"))
        page.screenshot(path=str(SHOT / f"doubao-{code}-done.png"))
        ctx.close()
        if not url:
            raise SystemExit("没抓到成图直链")

    dst = Path(job["out"])
    dst.parent.mkdir(parents=True, exist_ok=True)
    raw = dst.with_suffix(".src.png")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        raw.write_bytes(resp.read())
    subprocess.run(
        ["sips", "-s", "format", "jpeg", str(raw), "--out", str(dst)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    raw.unlink()
    print(f"已保存 {dst}")


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_login = sub.add_parser("login")
    p_login.add_argument("--minutes", type=int, default=10)
    p_run = sub.add_parser("run")
    p_run.add_argument("job")
    p_run.add_argument("--wait", type=int, default=300)
    args = parser.parse_args()
    if args.cmd == "login":
        login(args.minutes)
    else:
        run(args.job, args.wait)


if __name__ == "__main__":
    main()
