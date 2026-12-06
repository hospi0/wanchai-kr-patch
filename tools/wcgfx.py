# -*- coding: utf-8 -*-
r"""완차이 실행 파일(ACDMAIN.BIN, 적재 0x06010000) 안 압축 그림 — 풀개·목록 (2026-12-06)
  등록 함수 0x06018326(R4 = 압축 여부·투명, R5 = 번호, R6 = VDP1 VRAM 자리, R7 = 원본, 스택 = 너비/8 · 높이)
  → R4 ≠ 0 이면 풀개 0x0601CE04(원본, VRAM, 너비/8, 높이, R4&1) 로 RGB555 화소를 바로 VRAM 에 씀.
  압축: 비트열(큰 끝, 2비트 명령), 화소마다
    00 + 6비트 i   → 색 = 기록[i]        (기록 = 최근 64색 고리, 화소마다 기록[n&63] = 직전 색)
    01 + 3비트 bgr → 직전 색 + (b·0x400 + g·0x20 + r·1)  (0 이면 직전 색 그대로)
    10 + 3비트 bgr → 직전 색 − 같은 값
    11 + 15비트    → 색 그대로
  색이 0 이 아니면 |0x8000, 0 이면 |(투명 끔 깃발<<15). 화소 수 = 너비/8 × 높이 × 8.
  python tools/wcgfx.py list | dump   (dump → work/gfx/src/<원본주소>.png + work/gfx/list.tsv)
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
BASE = 0x06010000
REG_FN = 0x06018326


def decode(src, w8, h, flag=1, prev=0, hist=None):
    """src: bytes(원본부터) → (u16 화소 목록, 쓴 비트 수)"""
    n = w8 * h * 8
    hist = list(hist or [0] * 64)
    pos = 0; out = []; cnt = 0

    def bits(p, k):
        b = int.from_bytes(src[p >> 3:(p >> 3) + 4].ljust(4, b'\0'), 'big')
        return (b >> (32 - (p & 7) - k)) & ((1 << k) - 1)
    for _ in range(n):
        op = bits(pos, 2); pos += 2
        if op == 0:
            c = hist[bits(pos, 6)]; pos += 6
        elif op == 3:
            c = bits(pos, 15); pos += 15
        else:
            v = bits(pos, 3); pos += 3
            d = (v >> 2 & 1) * 0x400 + (v >> 1 & 1) * 0x20 + (v & 1)
            if op == 1:
                c = prev if v == 0 else (prev + d) & 0x7FFF
            else:
                c = (prev - d) & 0x7FFF
        c &= 0xFFFF
        c = c | 0x8000 if c else c | (flag << 15)
        out.append(c)
        hist[cnt & 63] = prev; prev = c; cnt += 1
    return out, pos


def encode(px, flag=1):
    """u16 화소 목록 → 압축 바이트(욕심쟁이: 직전 같음·증감 5비트 < 기록 8비트 < 그대로 17비트).
    풀개의 기록·직전 색은 호출마다 초기화되지 않으므로(전역) 첫 화소는 그대로, 기록은 이번에 쓴 칸만 쓴다."""
    def fin(c):
        c &= 0xFFFF
        return c | 0x8000 if c else c | (flag << 15)
    out = []; prev = None; hist = [None] * 64; cnt = 0
    for c in px:
        assert c == fin(c), '그릴 수 없는 색 %04X' % c
        code = None
        if prev is not None:
            for op in (1, 2):
                for v in range(8):
                    dd = (v >> 2 & 1) * 0x400 + (v >> 1 & 1) * 0x20 + (v & 1)
                    if op == 1:
                        t = prev if v == 0 else (prev + dd) & 0x7FFF
                    else:
                        t = (prev - dd) & 0x7FFF
                    if fin(t) == c:
                        code = (op, v, 3); break
                if code:
                    break
        if code is None:
            for i in range(64):
                if hist[i] is not None and fin(hist[i]) == c:
                    code = (0, i, 6); break
        if code is None:
            code = (3, c & 0x7FFF, 15)
        op, val, n = code
        out.append((op << n | val, n + 2))
        hist[cnt & 63] = prev; prev = c; cnt += 1
    bitsv = 0; nb = 0; ba = bytearray()
    for v, n in out:
        bitsv = bitsv << n | v; nb += n
        while nb >= 8:
            nb -= 8; ba.append(bitsv >> nb & 255)
        bitsv &= (1 << nb) - 1
    if nb:
        ba.append(bitsv << (8 - nb) & 255)
    return bytes(ba)


def calls(d):
    """등록 함수 호출부 → [(호출 주소, R4, R5, R6, R7, 스택[처음 넣은 것부터])]"""
    lit = set(BASE + k for k in range(0, len(d) - 3, 4) if struct.unpack_from('>I', d, k)[0] == REG_FN)
    out = []
    for k in range(0, len(d) - 3, 2):
        w = struct.unpack_from('>H', d, k)[0]
        if w & 0xF0FF != 0x400B:
            continue
        rn = w >> 8 & 15
        # 거꾸로 따라가며 레지스터 값 모으기(앞 JSR 까지)
        seq = []
        j = k + 2                                   # 지연 슬롯 포함
        start = k
        while start > 0 and k - start < 80:
            x = struct.unpack_from('>H', d, start - 2)[0]
            if x & 0xF0FF in (0x400B, 0x402B) or x == 0x000B:
                break
            start -= 2
        R = {}; stack = []
        for p in list(range(start, k, 2)) + [k + 2]:
            x = struct.unpack_from('>H', d, p)[0]; a = BASE + p
            n = x >> 8 & 15; m = x >> 4 & 15
            if x >> 12 == 0xE:
                R[n] = (x & 0xFF) - 256 if x & 0x80 else x & 0xFF
            elif x >> 12 == 0xD:
                R[n] = struct.unpack_from('>I', d, ((a + 4) & ~3) + (x & 0xFF) * 4 - BASE)[0]
            elif x >> 12 == 0x9:
                v = struct.unpack_from('>H', d, a + 4 + (x & 0xFF) * 2 - BASE)[0]
                R[n] = v - 0x10000 if v & 0x8000 else v
            elif x >> 12 == 0x7 and R.get(n) is not None:             # ADD #imm,Rn (로고 높이 100+0x2A)
                R[n] = R[n] + ((x & 0xFF) - 256 if x & 0x80 else x & 0xFF)
            elif x & 0xF00F == 0x6003:
                R[n] = R.get(m)
            elif x & 0xF00F == 0x2006 and n == 15:
                stack.append(R.get(m))
        if R.get(rn) is None and rn >= 8:          # 함수 머리에서 실어 둔 R8~R14(JSR @R12 등)
            for q in range(start - 2, max(0, start - 1200), -2):
                x = struct.unpack_from('>H', d, q)[0]
                if x >> 12 == 0xD and (x >> 8 & 15) == rn:
                    R[rn] = struct.unpack_from('>I', d, ((BASE + q + 4) & ~3) + (x & 0xFF) * 4 - BASE)[0]; break
        if R.get(rn) != REG_FN:
            continue
        out.append((BASE + k, R.get(4), R.get(5), R.get(6), R.get(7), stack))
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    d = open(os.path.join(ROOT, 'work', 'iso', 'ACDMAIN.BIN'), 'rb').read()
    C = calls(d)
    if sys.argv[1:2] == ['list']:
        for c in C:
            print('%08X R4=%s R5=%s R6=%s R7=%s 스택=%s' % (c[0], c[1], c[2], None if c[3] is None else hex(c[3]),
                                                       None if c[4] is None else hex(c[4]), c[5]))
        return
    from PIL import Image
    od = os.path.join(ROOT, 'work', 'gfx', 'src'); os.makedirs(od, exist_ok=True)
    seen = {}; rows = []
    for a, r4, r5, r6, r7, st in C:
        if r4 is None or r7 is None or not (BASE <= r7 < BASE + len(d)) or len(st) < 2 or None in st[-2:]:
            continue
        h, w8 = st[-2], st[-1]                      # 먼저 넣은 것 = 높이 쪽(@(4)), 나중 = 너비/8(@(0))
        key = (r7, w8, h)
        if key in seen:
            seen[key].append(a); continue
        seen[key] = [a]
        if r4:
            px, nb = decode(d[r7 - BASE:], w8, h, r4 & 1)
        else:
            px = list(struct.unpack_from('>%dH' % (w8 * 8 * h), d, r7 - BASE)); nb = w8 * 8 * h * 16
        W = w8 * 8
        im = Image.new('RGB', (W, h))
        im.putdata([((p & 31) << 3, (p >> 5 & 31) << 3, (p >> 10 & 31) << 3) for p in px])
        fn = '%08X_%dx%d.png' % (r7, W, h)
        im.save(os.path.join(od, fn))
        rows.append((fn, '%08X' % r7, W, h, (nb + 7) // 8, '%05X' % r6 if r6 is not None else '?', r4))
    with open(os.path.join(ROOT, 'work', 'gfx', 'list.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('파일\t원본\t너비\t높이\t압축 바이트\tVRAM\tR4\t호출부\n')
        for r in rows:
            f.write('\t'.join(map(str, r)) + '\t' + ' '.join('%08X' % x for x in seen[(int(r[1], 16), r[2] // 8, r[3])]) + '\n')
    print('그림 %d개 → work/gfx/src' % len(rows))


if __name__ == '__main__':
    main()
