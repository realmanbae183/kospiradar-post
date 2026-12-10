"""버거대왕 통합 차트 릴스 — 코스피·삼전·하닉 내일 예상만 한 편에 (2026-12-02 지훈 님 결정).

  python3 tools/chartreel.py <날짜 YYYY-MM-DD> [표지 종목 kospi|samsung|hynix]
    → cards/<날짜>-chartreel/ 에 reel.mp4(릴스) + c01~c05.jpg(카드뉴스: 표지·코스피·삼전·하닉·마무리)
      caption.txt 는 따로 쓴다. 올리기는 chartpost.yml(dir=cards/<날짜>-chartreel) 한 번.

재료는 그날 세 종목 세트 폴더(cards/<날짜>-<종목>-set/)의 spec.json, tomorrow.png, cover.png 를 그대로 쓴다.
목차·어제 예상 채점·보조지표는 넣지 않는다. 흐름:
  표지(사진 통째 + 흰 큰 글씨) → 종목마다 [이름+등락률 숫자 올라감 → 한 줄 질문 → 내일 차트가 왼쪽부터 그려짐
  → 지지·저항 숫자가 아래에서 올라옴] → 다음 종목은 옆으로 밀려 들어옴 → 검은 화면 로고
색: 기본 검정, 좋은 신호 빨강, 나쁜 신호 파랑.
"""
import json, os, re, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from chartset import F, spans, write, fitf, num, INK, RED, BLUE, M  # noqa: E402

RW, RH, FPS = 1080, 1920, 30
ORDER = ["kospi", "samsung", "hynix"]
COVER_T, SEG_T, SLIDE_T, END_T = 2.2, 7.0, 0.35, 2.0


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def prog(t, a, d):
    return ease((t - a) / d)


def title_parts(title):
    m = re.match(r"(.*?)\s*\{([rb]):([+-]?)([\d.]+)%\}", title)
    name, col, sign, val = m.group(1), m.group(2), m.group(3), float(m.group(4))
    return name, (RED if col == "r" else BLUE), sign, val


NAMECOL = {"kospi": "#FF8A00", "samsung": "#2F6FED", "hynix": "#E5383B"}   # 표지에서 종목 이름 색
KW = {"kospi": "11b-kospi", "samsung": "12b-samsung", "hynix": "13b-hynix"}


def level_why(date, key, price):
    """키움 내일 예상 글(kiwoom/<날짜>/1Xb-종목.md)의 '5,352 - 오늘 저가, 피봇 1차 지지' 줄에서 이유를 가져온다."""
    p = os.path.join(ROOT, "kiwoom", date, KW[key] + ".md")
    if not os.path.exists(p):
        return ""
    want = f"{price:,.0f}"
    for line in open(p, encoding="utf-8"):
        m = re.match(r"\s*([\d,]+)\s*-\s*(.+)", line)
        if m and m.group(1) == want:
            return m.group(2).strip()
    return ""


def _rows(mask, x0, x1, thr=30):
    """가로 점선이 있는 줄(y)들을 묶어서 가운데 값만."""
    import numpy as np
    s = mask[:, x0:x1].sum(1)
    ys = [y for y in range(len(s)) if s[y] > thr]
    out = []
    for y in ys:
        if out and y - out[-1][-1] <= 3:
            out[-1].append(y)
        else:
            out.append([y])
    return [sum(g) / len(g) for g in out]


def read_chart(path, sp):
    """키움식 내일 예상 그림에서 선 위치를 찾아 가격↔y 를 맞춘다. 못 찾으면 None."""
    import numpy as np
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(int)
    H, W, _ = a.shape
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    red = (r > 180) & (g < 90) & (b < 90)
    blue = (b > 180) & (r < 90) & (g < 140)
    reds = _rows(red, int(W * .44), int(W * .63))
    blues = _rows(blue, int(W * .44), int(W * .63))
    reds = [y for y in reds if y > H * .03]
    if len(reds) < 2 or len(blues) < 2:
        return None
    r2, r1 = reds[0], reds[1]
    b1, b2 = blues[0], blues[-1]
    s1, s2 = sp["support"]
    q1, q2 = sp["resist"]
    k = (b1 - r1) / (q1 - s1)                       # 가격 1원당 y
    y_of = lambda p: r1 + (q1 - p) * k
    # 마지막 캔들(오늘) 위치: 미래 구간 왼쪽에서 색 픽셀이 세로로 많은 가장 오른쪽 열
    cand = red | blue
    xs = [x for x in range(int(W * .2), int(W * .5)) if cand[int(r2):int(b2), x].sum() > 15]
    xlast = max(xs) - 2 if xs else int(W * .42)
    return dict(im=im, W=W, H=H, y_of=y_of, xlast=xlast, top=min(r2, y_of(q2)), bot=max(b2, y_of(s2)))


SUPPORT_TALK = ["밀리면 {n}에서 한 번 받쳐줄 자리", "빠져도 {n} 근처에선 버텨줄 만한 곳", "{n} 깨지면 그땐 조심",
                "아래로는 {n}이 첫 번째 바닥"]
RESIST_TALK = ["{n} 넘어야 다시 위가 열림", "올라가도 {n}에서 한 번 막힐 자리", "{n} 뚫으면 분위기 바뀜",
               "위로는 {n}이 첫 번째 벽"]


class Seg:
    def __init__(self, d, key, date):
        self.sp = json.load(open(os.path.join(d, "spec.json"), encoding="utf-8"))
        self.dir = d
        self.key = key
        self.name, self.col, self.sign, self.val = title_parts(self.sp["title"])
        self.why = [self.sp.get("support_why") or level_why(date, key, self.sp["support"][0]),
                    self.sp.get("resist_why") or level_why(date, key, self.sp["resist"][0])]
        self.close = self.sp["today"]["close"]
        self.cv = read_chart(os.path.join(d, self.sp.get("tomorrow_img", "tomorrow.png")), self.sp)
        h = sum(map(ord, date + key))
        self.talk = [SUPPORT_TALK[h % len(SUPPORT_TALK)], RESIST_TALK[(h // 3) % len(RESIST_TALK)]]
        self._cache = {}

    # ── 차트 판: 그림을 크게 펴고, 지금 가격 점 + 지지·저항 선을 굵게 다시 긋는다 ──
    def board(self, w, h):
        if (w, h) in self._cache:
            return self._cache[(w, h)]
        cv = self.cv
        y0 = max(0, cv["top"] - 50)
        y1 = min(cv["H"], cv["bot"] + 50)
        x0, x1 = int(cv["W"] * 0.18), int(cv["W"] * 0.865)     # 오래된 캔들·오른쪽 눈금은 잘라냄
        im = cv["im"].crop((x0, int(y0), x1, int(y1))).resize((w, h), Image.LANCZOS)
        sx, sy = w / (x1 - x0), h / (y1 - y0)
        tx = lambda x: (x - x0) * sx
        ty = lambda p: (cv["y_of"](p) - y0) * sy
        dd = ImageDraw.Draw(im)                                   # 원래 그림의 작은 '상방 1차 …' 이름표를 지운다
        xl = tx(cv["W"] * 0.625)
        for val in list(self.sp["support"]) + list(self.sp["resist"]):
            y = ty(val)
            dd.rectangle((xl, y - 15 * sy, w, y + 15 * sy), fill="white")
            dd.line((xl, y, w, y), fill="#BBBBBB", width=2)
        res = dict(im=im, ty=ty, xnow=tx(cv["xlast"]), xfut=tx(cv["xlast"] + 12))
        self._cache[(w, h)] = res
        return res

    def draw_board(self, w, h, t=99.0, scale=1.0):
        """t 초 시점의 차트 판(RGBA). 0.0 그림 / 1.1 지금 점 / 1.7 지지선 / 2.7 저항선."""
        sp, bd = self.sp, self.board(w, h)
        c = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        p = prog(t, 0.0, 1.0)
        if p <= 0:
            return c
        c.paste(bd["im"].crop((0, 0, max(1, int(w * p)), h)), (0, 0))
        d = ImageDraw.Draw(c)
        ty, xn = bd["ty"], bd["xnow"]
        fp = F("Black", int(44 * scale))
        fs = F("Bold", int(28 * scale))

        def pill(x, y, txt, bg, fg="white", f=fp, right=True):
            tw_ = d.textlength(txt, font=f)
            pad = int(18 * scale)
            hh = f.size + int(20 * scale)
            x0_ = max(int(8 * scale), x - tw_ - 2 * pad) if right else x
            d.rounded_rectangle((x0_, y - hh / 2, x0_ + tw_ + 2 * pad, y + hh / 2), radius=hh / 2, fill=bg)
            d.text((x0_ + pad, y - f.size / 2 - int(6 * scale)), txt, font=f, fill=fg)

        # 2차 선 이름표(흐리게) — 원래 그림의 작은 글씨를 덮는다
        if p >= 1:
            for val, colr in ((sp["resist"][1], "#F3B1B2"), (sp["support"][1], "#AFC6F7")):
                y = ty(val)
                if 0 < y < h:
                    pill(w - 8, y, f"2차 {num(val)}", colr, f=fs)
        # 선 두 개: 왼쪽부터 그어짐
        for k, (val, colr, st, lab) in enumerate(((sp["support"][0], RED, 1.7, "지지"), (sp["resist"][0], BLUE, 2.7, "저항"))):
            q = prog(t, st, 0.7)
            if q <= 0:
                continue
            y = ty(val)
            d.line((0, y, w * q, y), fill=colr, width=max(4, int(7 * scale)))
            if q > 0.9:
                pill(w - 8, y, f"{lab} {num(val)}", colr)
                # 지금 점에서 선까지 화살표 + 몇 % 거리
                ya = ty(self.close)
                gap = (val - self.close) / self.close * 100
                ax = xn + int(70 * scale)
                d.line((ax, ya, ax, y), fill=colr, width=max(3, int(4 * scale)))
                s_ = 1 if y > ya else -1
                hd = int(16 * scale)
                d.polygon([(ax - hd, y - s_ * hd * 1.4), (ax + hd, y - s_ * hd * 1.4), (ax, y)], fill=colr)
                txt = f"{abs(gap):.1f}% {'아래' if gap < 0 else '위'}"
                ft = F("Black", int(34 * scale))
                d.text((ax + int(16 * scale), (ya + y) / 2 - ft.size / 2 - 6), txt, font=ft, fill=colr)
        # 지금 가격 점 (톡 튀어나옴)
        q = prog(t, 1.1, 0.4)
        if q > 0:
            y = ty(self.close)
            rr = int(16 * scale * (0.6 + 0.4 * q))
            d.ellipse((xn - rr - 6, y - rr - 6, xn + rr + 6, y + rr + 6), fill="white")
            d.ellipse((xn - rr, y - rr, xn + rr, y + rr), fill=INK)
            pill(xn - int(26 * scale), y, f"지금 {num(self.close)}", INK)
        d.rounded_rectangle((0, 0, w - 1, h - 1), radius=int(24 * scale), outline="#E6E6E6", width=3)
        return c

    def talk_lines(self):
        sp = self.sp
        return [(self.talk[0].format(n=num(sp["support"][0])), RED, self.why[0]),
                (self.talk[1].format(n=num(sp["resist"][0])), BLUE, self.why[1])]

    def frame(self, t):
        sp = self.sp
        c = Image.new("RGB", (RW, RH), "white")
        d = ImageDraw.Draw(c)
        p = prog(t, 0.0, 0.5)
        d.text((M - (1 - p) * 300, 130), self.name, font=F("Black", 150), fill=INK)
        p2 = prog(t, 0.35, 0.45)
        if p2 > 0:
            hk = Image.new("RGBA", (RW, 120), (255, 255, 255, 0))
            write(ImageDraw.Draw(hk), M, 0, sp["hook"], F("Black", 80))
            hk.putalpha(hk.getchannel("A").point(lambda q: int(q * p2)))
            c.paste(hk, (0, int(320 + (1 - p2) * 40)), hk)
        if self.cv:
            bw_, bh_ = RW - 80, 1060
            b = self.draw_board(bw_, bh_, t - 0.6, 1.0)
            c.paste(b, (40, 450), b)
            base = 450 + bh_ + 40
        else:
            base = 1500
        for k, (line, colr, why) in enumerate(self.talk_lines()):
            q = prog(t, 4.1 + k * 0.35, 0.45)
            if q <= 0:
                continue
            lay = Image.new("RGBA", (RW, 190), (255, 255, 255, 0))
            ld = ImageDraw.Draw(lay)
            f1 = F("Black", 58)
            while ld.textlength(line, font=f1) > RW - 2 * M:
                f1 = F("Black", f1.size - 2)
            ld.rounded_rectangle((M - 30, 14, M - 18, 14 + f1.size), radius=6, fill=colr)
            ld.text((M, 0), line, font=f1, fill=INK)
            if why:
                ld.text((M, f1.size + 16), why, font=F("Bold", 36), fill="#8A8A8A")
            lay.putalpha(lay.getchannel("A").point(lambda v_: int(v_ * q)))
            c.paste(lay, (0, int(base + k * 150 + (1 - q) * 40)), lay)
        return c


def levels_line(d, lab, colr, n, why, fL, fW, width):
    """'지지 5,352' 크게, 그 아래 회색으로 무슨 선인지."""
    txt = f"{lab} {n}"
    x = (width - d.textlength(txt, font=fL)) / 2
    d.text((x, 0), lab, font=fL, fill=colr)
    d.text((x + d.textlength(lab + " ", font=fL), 0), n, font=fL, fill=INK)
    if why:
        while d.textlength(why, font=fW) > width - 2 * M and fW.size > 26:
            fW = F("Bold", fW.size - 2)
        d.text(((width - d.textlength(why, font=fW)) / 2, fL.size + 14), why, font=fW, fill="#6B6B6B")


def cover(seg_dir, names):
    im = Image.open(os.path.join(seg_dir, "cover.png")).convert("RGB")
    r = max(RW / im.width, RH / im.height)
    bg = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    l, t = (bg.width - RW) // 2, (bg.height - RH) // 2
    bg = bg.crop((l, t, l + RW, t + RH)).filter(ImageFilter.GaussianBlur(40))
    c = Image.composite(Image.new("RGB", (RW, RH), "black"), bg, Image.new("L", (RW, RH), 150))
    top, bot = 700, RH - 140
    r = min(RW / im.width, (bot - top) / im.height)                       # 사진은 자르지 않고 통째로
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    c.paste(im, ((RW - im.width) // 2, top + (bot - top - im.height) // 2))
    return c


def cover_frame(base, segs, t):
    c = base.copy()
    d = ImageDraw.Draw(c)
    p = prog(t, 0.0, 0.5)
    f1 = F("Black", 130)
    nxt = segs[0].sp.get("next", "내일")
    y = 200 + (1 - p) * 40
    d.text((M, y), f"{nxt} 차트 미리보기", font=f1 if d.textlength(f"{nxt} 차트 미리보기", font=f1) < RW - 2 * M else F("Black", 112), fill="#FFFFFF")
    f2 = F("Black", 120)
    x = M
    for k, s_ in enumerate(segs):                       # 코스피 · 삼전 · 하닉 이 하나씩 톡톡
        q = prog(t, 0.35 + k * 0.2, 0.3)
        if q <= 0:
            break
        lay = Image.new("RGBA", (RW, 160), (0, 0, 0, 0))
        ImageDraw.Draw(lay).text((0, 0), s_.name, font=f2, fill=NAMECOL[s_.key])
        lay.putalpha(lay.getchannel("A").point(lambda v_: int(v_ * q)))
        c.paste(lay, (int(x), int(380 + (1 - q) * 30)), lay)
        x += d.textlength(s_.name, font=f2) + 50
    return c


def end_frame(logo, t):
    c = Image.new("RGB", (RW, RH), "black")
    q = prog(t, 0.0, 0.5)
    lg = logo.copy()
    lg.putalpha(lg.getchannel("A").point(lambda v_: int(v_ * q)))
    c.paste(lg, ((RW - lg.width) // 2, (RH - lg.height) // 2), lg)
    return c


CW, CH = 1080, 1350


def card_cover(seg_dir, segs):
    """카드 1장: '내일 차트 미리보기' + 코스피·삼전·하닉 크게(색 다르게) + 사진(자르지 않고 통째로)."""
    c = Image.new("RGB", (CW, CH), "white"); d = ImageDraw.Draw(c)
    nxt = segs[0].sp.get("next", "내일")
    d.text((M, 80), f"{nxt} 차트 미리보기", font=F("Black", 100), fill=INK)
    f2 = F("Black", 118)
    x = M
    for s_ in segs:
        d.text((x, 215), s_.name, font=f2, fill=NAMECOL[s_.key])
        x += d.textlength(s_.name, font=f2) + 48
    im = Image.open(os.path.join(seg_dir, "cover.png")).convert("RGB")
    x0, y0, x1, y1 = M, 410, CW - M, CH - 70
    r = min((x1 - x0) / im.width, (y1 - y0) / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=40, fill=255)
    c.paste(im, ((x0 + x1 - im.width) // 2, y0 + (y1 - y0 - im.height) // 2), m)
    return c


def card_seg(s):
    """종목 한 장: 이름 / 질문 한 줄 / 지금 점·지지·저항을 그은 내일 차트 / 말로 풀어 쓴 두 줄."""
    sp = s.sp
    c = Image.new("RGB", (CW, CH), "white"); d = ImageDraw.Draw(c)
    d.text((M, 50), s.name, font=F("Black", 100), fill=INK)
    write(d, M, 180, sp["hook"], F("Black", 56))
    bh = 760
    b = s.draw_board(CW - 80, bh, 99.0, 0.8)
    c.paste(b, (40, 275), b)
    y = 275 + bh + 28
    for k, (line, colr, why) in enumerate(s.talk_lines()):
        f1 = F("Black", 46)
        while d.textlength(line, font=f1) > CW - 2 * M:
            f1 = F("Black", f1.size - 2)
        d.rounded_rectangle((M - 26, y + 10, M - 16, y + 10 + f1.size), radius=5, fill=colr)
        d.text((M, y), line, font=f1, fill=INK)
        if why:
            d.text((M, y + f1.size + 12), why, font=F("Bold", 30), fill="#8A8A8A")
        y += 125
    return c


def card_end(nxt="내일"):
    from cardnews import character
    c = Image.new("RGB", (CW, CH), "white"); d = ImageDraw.Draw(c)
    write(d, CW / 2, 120, f"{nxt} 이 선에서", F("Black", 110), align="center")
    write(d, CW / 2, 260, "어떻게 움직일지", F("Black", 110), align="center")
    write(d, CW / 2, 430, "팔로우하고 매일 장 마감 뒤 받아보기", F("Bold", 44), align="center", base="#6B6B6B")
    im = character("bd25_팔로우부탁", 680, cut_bg=True)
    c.paste(im, ((CW - im.width) // 2, CH - im.height - 90), im)
    t = "개인 기록이며 매수·매도 권유가 아닙니다. 투자 판단과 책임은 본인에게 있습니다."
    ff = F("Regular", 22)
    d.text(((CW - d.textlength(t, font=ff)) / 2, CH - 52), t, font=ff, fill="#A3A3A3")
    return c


def main():
    date = sys.argv[1]
    cov = sys.argv[2] if len(sys.argv) > 2 else "kospi"
    dirs = {k: os.path.join(ROOT, "cards", f"{date}-{k}-set") for k in ORDER}
    have = [k for k in ORDER if os.path.exists(os.path.join(dirs[k], "spec.json"))]
    if len(have) < 3:
        print("빠진 종목:", [k for k in ORDER if k not in have])
    segs = [Seg(dirs[k], k, date) for k in have]
    out = os.path.join(ROOT, "cards", f"{date}-chartreel")
    os.makedirs(out, exist_ok=True)
    cards = [card_cover(dirs[cov if cov in have else have[0]], segs)] + [card_seg(x) for x in segs] + [card_end(segs[0].sp.get("next", "내일"))]
    for i, im in enumerate(cards, 1):
        im.save(os.path.join(out, f"c{i:02d}.jpg"), quality=93)
    cbase = cover(dirs[cov if cov in have else have[0]], [s.name for s in segs])
    logo = Image.open(os.path.join(ROOT, "assets", "end_logo.png")).convert("RGBA")
    logo.thumbnail((520, 1100))
    total = COVER_T + SEG_T * len(segs) + END_T
    music = os.path.join(ROOT, "assets", "music", "chart", "kospi3.mp3")
    tmp = tempfile.mkdtemp()
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{RW}x{RH}",
                           "-r", str(FPS), "-i", "-", "-i", music, "-filter_complex",
                           f"[1:a]atrim=0:{total},afade=t=out:st={total - 1.8}:d=1.8[a]", "-map", "0:v", "-map", "[a]",
                           "-t", f"{total}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", os.path.join(out, "reel.mp4")],
                          stdin=subprocess.PIPE)
    n = int(round(total * FPS))
    checks = {}
    for i in range(n):
        t = i / FPS
        if t < COVER_T:
            fr = cover_frame(cbase, segs, t)
            if t + SLIDE_T > COVER_T:                    # 표지 → 첫 종목 밀어내기
                q = ease((t - (COVER_T - SLIDE_T)) / SLIDE_T)
                nx = segs[0].frame(0)
                comp = Image.new("RGB", (RW, RH))
                comp.paste(fr, (int(-RW * q), 0)); comp.paste(nx, (int(RW * (1 - q)), 0)); fr = comp
        elif t < COVER_T + SEG_T * len(segs):
            k = int((t - COVER_T) // SEG_T)
            lt = t - COVER_T - k * SEG_T
            fr = segs[k].frame(lt)
            if lt > SEG_T - SLIDE_T:                      # 다음 종목(또는 로고)이 옆에서 밀려 들어옴
                q = ease((lt - (SEG_T - SLIDE_T)) / SLIDE_T)
                nx = segs[k + 1].frame(0) if k + 1 < len(segs) else end_frame(logo, 0)
                comp = Image.new("RGB", (RW, RH))
                comp.paste(fr, (int(-RW * q), 0)); comp.paste(nx, (int(RW * (1 - q)), 0)); fr = comp
            if abs(lt - 6.0) < 0.5 / FPS:
                checks[f"seg{k}"] = fr
        else:
            fr = end_frame(logo, t - COVER_T - SEG_T * len(segs))
        if abs(t - 1.6) < 0.5 / FPS:
            checks["cover"] = fr
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    s = Image.new("RGB", (360 * len(checks) + 10 * (len(checks) + 1), 660), "#DDD")
    for i, (k, im) in enumerate(checks.items()):
        s.paste(im.resize((360, 640)), (10 + i * 370, 10))
    s.save(os.path.join(tmp, "sheet.jpg"), quality=85)
    cs = Image.new("RGB", (324 * len(cards) + 10 * (len(cards) + 1), 425), "#DDD")
    for i, im in enumerate(cards):
        cs.paste(im.resize((324, 405)), (10 + i * 334, 10))
    cs.save(os.path.join(tmp, "cards.jpg"), quality=85)
    print(out, f"{total:.1f}s", tmp)


if __name__ == "__main__":
    main()
