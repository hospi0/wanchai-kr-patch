# -*- coding: utf-8 -*-
r"""WINDAT.DAT(대본) 메뉴 폭 (2026-12-06 — «이야기하기»·«나무 열매» 상자 넘침)
  메뉴 열기 = f007 XXWW (XX = 메뉴 칸, WW = 상자 폭 «글자 수», 개발자가 적어 둔 상수 — 코드 0x06014C96 가 정의 표 0x0605A570+XX*120 첫 u16 = WW<<8 로 넣음)
  상자 그림 폭 = (12·WW + 27) & ~7 px (0x0601C940), 그림 자리(VRAM 0x1EC00)는 120 px 로 등록 → WW ≤ 8.
  항목 = f008 TTII(STRDAT 표 TT 의 II 번) · f008 f017 TTII(이름 등 바뀌는 칸) … f009 까지.
  python tools/winmenu.py   → 두 디스크 메뉴 목록·한글 최대 길이·새 폭(검사만)
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import disc, extract
WMAX = 8
AREA = 15720          # 그림 자리 0x1EC00‥0x266D0(다음 = 대사 창 그림) = 31,440 B = 120 px × 131 줄


def fits(ww, n):
    """폭 ww 글자·항목 n 개 상자가 그림 자리 안에 드는가 (0x0601C940: 너비 (12ww+27)&~7, 높이 15·min(n,8)+11)"""
    return ((12 * ww + 27) & ~7) * (15 * min(n, 8) + 11) <= AREA


def menus(w):
    W = struct.unpack_from('>%dH' % (len(w) // 2), w)
    out = []
    for i, x in enumerate(W):
        if x != 0xF007:
            continue
        items = []; j = i + 2
        while j < len(W) and W[j] not in (0xF009, 0xFFFF, 0xF007):
            if W[j] == 0xF008:
                it = W[j + 1]
                items.append(W[j + 2] if it == 0xF017 else it)
            j += 1
        out.append((i * 2, W[i + 1] >> 8, W[i + 1] & 0xFF, items))
    return out


def strlen_table(txt):
    """STRDAT 바이트 → {(표, 번호): 글자 수(2바이트 = 1칸)}"""
    top, tables, starts = extract.parse(txt)
    L = {}
    for ti, _, sl in tables:
        for k, v in enumerate(sl):
            e = txt.find(b'\0', v)
            L[(ti, k)] = (e - v + 1) // 2
    return L


def patch(w, txt, log=print):
    L = strlen_table(txt); m = bytearray(w); n = 0; bad = []
    for o, xx, ww, items in menus(w):
        need = max([L.get((it >> 8, it & 0xFF), 0) for it in items] or [0])
        nw = max(ww, need)
        if not fits(nw, len(items)):
            bad.append((o, nw, items))
            while not fits(nw, len(items)):
                nw -= 1
        if nw != ww:
            m[o + 3] = nw; n += 1
    return bytes(m), n, bad


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    import build
    fnt, txt, final, cmap = build.build_data()
    import csv
    kos = {r[1].split('@')[0]: r[3] for r in list(csv.reader(open(os.path.join(os.path.dirname(HERE), 'work', 'tr', 'ko.tsv'), encoding='utf-8'), delimiter='	', quoting=csv.QUOTE_NONE))[1:]}
    L = strlen_table(txt)
    for n in (0, 1):
        w = disc.read(n, 'WINDAT.DAT')
        new, k, bad = patch(w, txt)
        for o, nw, items in bad:
            print('  ⛔ %05X 폭 %d 못 넣음(항목 %d): %s' % (o, nw, len(items), ' / '.join('%02d:%03d=%s(%d)' % (i >> 8, i & 255, kos.get('%02d:%03d' % (i >> 8, i & 255), '?'), L.get((i >> 8, i & 255), 0)) for i in items if L.get((i >> 8, i & 255), 0) > 8)))
        if '-v' not in sys.argv:
            print('디스크', 'AB'[n], '메뉴', len(menus(w)), '폭 바꿈', k); continue
        L = strlen_table(txt); Lo = strlen_table(disc.read(n, 'STRDAT.TXT'))
        print('디스크', 'AB'[n], '메뉴', len(menus(w)), '폭 바꿈', k)
        for (o, xx, ww, items), (_, _, nw, _) in zip(menus(w), menus(new)):
            if nw != ww:
                print('  %05X 메뉴%d 폭 %d→%d  원문 최대 %d · 한글 최대 %d  %s' % (o, xx, ww, nw, max(Lo.get((i >> 8, i & 255), 0) for i in items),
                      max(L.get((i >> 8, i & 255), 0) for i in items), ' '.join(final.get('%02d:%03d' % (i >> 8, i & 255), '?') if isinstance(final, dict) else '' for i in items)))


if __name__ == '__main__':
    main()
