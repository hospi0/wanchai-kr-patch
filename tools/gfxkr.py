# -*- coding: utf-8 -*-
r"""완차이 그림 글자 한글판 (2026-12-06 하스피 «1번으로 그림 다시»)
  원본 = ACDMAIN 압축 그림(wcgfx.decode) · 생 그림. 글자 색 한 가지(남색 0xA800 / 노랑 0x931C / 회색 0xD6B5)라
  «그 색 화소만» 지우고(판 = 판 색으로, 돌 바탕 = 바로 위·아래 같은 열의 돌 화소로) 갈무리9 를 «게임이 메뉴에 찍는 것과 같은 1bpp·글자 간격 11» 로 찍는다.
  타이틀 메뉴는 게임이 커서 옮길 때 다시 그리는 방식 그대로(판 x8~63·높이 11 을 0xC210 으로, 글자 0xD6B5, (8, 8+16k)).
  python tools/gfxkr.py  → work/gfx/kr/<원본>.png·.bin(압축) + work/gfx/preview_kr.png(원본|한글, 4배)
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bdf, wcgfx
BASE = 0x06010000
NAVY, YEL, GREY, PLATE = 0xA800, 0x931C, 0xD6B5, 0xC210
ADV = 11
G = M = None

# (원본 주소, 너비/8, 높이, 압축?, [항목]) — 항목 = (지울 상자 x0,y0,x1,y1, 글자 색들, 한글, 맞춤 'l'|'c', 찍을 색)
SPEC = [
    (0x060328D8, 23, 188, 1, [((12, 4, 164, 16), [NAVY], '질문 목록을 만들어 주세요', 'c', NAVY),
                              ((34, 20, 58, 33), [NAVY], '설정', 'c', NAVY),
                              ((130, 20, 153, 33), [NAVY], '삭제', 'c', NAVY),
                              ((30, 167, 149, 178), [NAVY], 'A·C로 결정, B로 종료', 'c', NAVY)]),
    (0x0603DD9A, 19, 96, 1, [((54, 3, 67, 15), [NAVY], '기', 'c', NAVY),
                             ((76, 3, 89, 15), [NAVY], '록', 'c', NAVY)]),
    (0x06040790, 17, 40, 1, [((7, 7, 124, 19), [NAVY], '틀림없습니까?', 'c', NAVY),
                             ((49, 23, 72, 34), [NAVY], '예', ('at', 51, 24), NAVY),          # 게임이 고를 때 다시 찍는 자리(빌드4 스테이트 VRAM 과 화소 일치, 12-06)
                             ((82, 23, 128, 34), [GREY, 0xD294], '취소', ('at', 83, 24), GREY)]),
    (0x060418B1, 26, 104, 1, [((24, 7, 173, 19), [NAVY], '시스템 설정', 'c', NAVY)]),
    (0x06045892, 18, 72, 1, [((30, 7, 110, 19), [NAVY], '진행 상황', 'c', NAVY),
                             ((6, 23, 73, 35), [NAVY], '사건 파일', 'l', NAVY)]),
    (0x0604780F, 14, 17, 1, [((2, 2, 69, 14), [NAVY], '사건 파일', 'l', NAVY)]),
    (0x06050443, 13, 36, 1, [((2, 4, 98, 16), [NAVY], '다시 볼까요?', 'c', NAVY)]),
    (0x06026798, 17, 80, 1, [((6, 7, 126, 75), [YEL], '백업 메모리／용량이 부족합니다．／파일을 하나 지운／뒤 다시 실행해／주세요．', 'l', YEL)]),
    (0x060289DF, 17, 72, 1, [((6, 7, 126, 61), [YEL], '다른 CD로 바꿔／넣고 준비되면／아무 버튼이나／눌러 주세요．', 'l', YEL)]),
]
TITLE = (0x0603D0B1, 9, 58, ['처음부터', '이어서', '설정'])
LINE = {0x06026798: 14, 0x060289DF: 14}


def font():
    global G, M
    if G is None:
        G, M = bdf.load(r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri9.bdf')
    return G, M


def layout(s):
    """글 → [(x, 글자)] · 폭. 한글 11, 공백 3, 반각 = 글자 폭+1(전각 부호는 반각으로)"""
    g, m = font()
    s = s.replace('．', '.').replace('？', '?')
    out = []; x = 0
    for c in s:
        if c == ' ':
            x += 3; continue
        out.append((x, c))
        if '가' <= c <= '힣':
            x += ADV
        else:
            w, h, xo, yo, rows = g[ord(c)]
            x += w + xo + 1
    return out, x - (1 if out and not ('가' <= out[-1][1] <= '힣') else 0)


def draw(img, W, H, x0, y0, s, col):
    g, m = font()
    pts, wd = layout(s)
    for x, c in pts:
        px = bdf.render(g[ord(c)], m['ascent'], cell=16, shift_x=0, shift_y=-1)
        for yy in range(16):
            for xx in range(16):
                if px[yy][xx]:
                    X, Y = x0 + x + xx, y0 + yy
                    assert 0 <= X < W and 0 <= Y < H, (s, X, Y)
                    img[Y * W + X] = col


def make(src, w8, h, items, d):
    W = w8 * 8
    px, _ = wcgfx.decode(d[src - BASE:], w8, h, 1)
    img = list(px)
    for (x0, y0, x1, y1), tcols, ko, al, col in items:
        hb = y1 - y0 + 1
        box = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
        tpix = [(x, y) for x, y in box if px[y * W + x] in tcols]
        assert tpix, (hex(src), ko)
        # 바탕: 상자 안 글자 아닌 화소 최빈색이 70% 넘으면 판
        import collections
        bg = collections.Counter(px[y * W + x] for x, y in box if px[y * W + x] not in tcols)
        c0, n0 = bg.most_common(1)[0]
        plate = n0 > 0.7 * sum(bg.values())
        for x, y in tpix:
            if plate:
                img[y * W + x] = c0
            else:
                for dy in (-hb, hb, -2 * hb, 2 * hb):
                    yy = y + dy
                    if 0 <= yy < h and px[yy * W + x] not in tcols and not (y0 <= yy <= y1 and x0 <= x <= x1):
                        img[y * W + x] = px[yy * W + x]; break
                else:
                    img[y * W + x] = c0
        # 원문 잉크 위·왼쪽
        tx0 = min(x for x, y in tpix); tx1 = max(x for x, y in tpix); ty0 = min(y for x, y in tpix)
        lines = ko.split('／')
        pitch = LINE.get(src, 12)
        for i, ln in enumerate(lines):
            _, wd = layout(ln)
            if isinstance(al, tuple):
                draw(img, W, h, al[1], al[2], ln, col); continue
            if al == 'c':
                xs = (tx0 + tx1 + 1 - wd) // 2
            else:
                xs = tx0
            if xs < x0 or xs + wd - 1 > x1:
                sys.exit('⛔ %08X «%s» 폭 %d > 상자 %d' % (src, ln, wd, x1 - x0 + 1))
            # 갈무리 잉크 맨 윗줄 = 렌더 1행 → 원문 잉크 윗줄에 맞춤
            draw(img, W, h, xs, ty0 + i * pitch, ln, col)
    return px, img


def make_title(d):
    src, w8, h, words = TITLE
    W = w8 * 8
    px, _ = wcgfx.decode(d[src - BASE:], w8, h, 1)
    img = list(px)
    for k, s in enumerate(words):
        for y in range(8 + 16 * k, 19 + 16 * k):
            for x in range(8, 64):
                img[y * W + x] = PLATE
        draw(img, W, h, 8, 8 + 16 * k, s, GREY)
    return px, img


RAW = [(0x060262DA, 40, 13, [((1, 0, 38, 12), [0xFFFF], '질문↑', 'c', 0xFFFF)])]     # 질문 증가 표지(생 그림, 주황 판)


def make_raw(src, W, h, items, d):
    px = list(struct.unpack_from('>%dH' % (W * h), d, src - BASE))
    img = list(px)
    for (x0, y0, x1, y1), tcols, ko, al, col in items:
        tp = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if px[y * W + x] in tcols]
        plate = max(set(px), key=px.count)
        for x, y in tp:
            img[y * W + x] = plate
        tx0 = min(x for x, y in tp); tx1 = max(x for x, y in tp); ty0 = min(y for x, y in tp)
        _, wd = layout(ko)
        draw(img, W, h, (tx0 + tx1 + 1 - wd) // 2, ty0, ko, col)
    return px, img


def to_im(px, W, H):
    from PIL import Image
    im = Image.new('RGB', (W, H))
    im.putdata([((p & 31) << 3, (p >> 5 & 31) << 3, (p >> 10 & 31) << 3) for p in px])
    return im


def build_all(save=True):
    d = open(os.path.join(ROOT, 'work', 'iso', 'ACDMAIN.BIN'), 'rb').read()
    res = []
    for src, w8, h, comp, items in SPEC:
        px, img = make(src, w8, h, items, d)
        res.append((src, w8, h, px, img))
    px, img = make_title(d)
    res.append((TITLE[0], TITLE[1], TITLE[2], px, img))
    for src, W, h, items in RAW:
        px, img = make_raw(src, W, h, items, d)
        res.append((src, W // 8, h, px, img))
    out = {}
    od = os.path.join(ROOT, 'work', 'gfx', 'kr'); os.makedirs(od, exist_ok=True)
    raws = set(r[0] for r in RAW)
    for src, w8, h, px, img in res:
        if src in raws:
            e = struct.pack('>%dH' % len(img), *img)
            out[src] = (e, len(e), w8, h)
            if save:
                to_im(img, w8 * 8, h).save(os.path.join(od, '%08X.png' % src))
                open(os.path.join(od, '%08X.raw' % src), 'wb').write(e)
            continue
        e = wcgfx.encode(img, 1)
        assert wcgfx.decode(e, w8, h, 1, prev=0x1234, hist=[0x4321] * 64)[0] == img
        orig_len = (wcgfx.decode(d[src - BASE:], w8, h, 1)[1] + 7) // 8
        out[src] = (e, orig_len, w8, h)
        if save:
            to_im(img, w8 * 8, h).save(os.path.join(od, '%08X.png' % src))
            open(os.path.join(od, '%08X.bin' % src), 'wb').write(e)
    return res, out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    from PIL import Image, ImageDraw
    res, out = build_all()
    for src, (e, ol, w8, h) in out.items():
        print('%08X %dx%d 압축 %d → %d %s' % (src, w8 * 8, h, ol, len(e), '' if len(e) <= ol else '⚠ 커짐 +%d' % (len(e) - ol)))
    S = 4; gap = 6
    tiles = []
    for src, w8, h, px, img in res:
        W = w8 * 8
        a = to_im(px, W, h); b = to_im(img, W, h)
        t = Image.new('RGB', (W * 2 + gap, h), (255, 0, 255)); t.paste(a, (0, 0)); t.paste(b, (W + gap, 0))
        tiles.append(t.resize((t.width * S, t.height * S), Image.NEAREST))
    Wt = max(t.width for t in tiles); Ht = sum(t.height + 20 for t in tiles)
    P = Image.new('RGB', (Wt, Ht), (40, 40, 40)); y = 0; dr = ImageDraw.Draw(P)
    for (src, *_), t in zip(res, tiles):
        dr.text((4, y + 4), '%08X   원본 | 한글' % src, fill=(255, 255, 0)); y += 20
        P.paste(t, (0, y)); y += t.height
    pv = os.path.join(ROOT, 'work', 'gfx', 'preview_kr.png'); P.save(pv)
    print('미리보기', pv, P.size)


if __name__ == '__main__':
    main()
