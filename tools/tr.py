# -*- coding: utf-8 -*-
r"""완차이 번역 병합 (2026-12-06) — my files/번역/wanchai_*.tsv → work/tr/ko.tsv (번호·위치·JP·KO) + work/tr/changes.tsv(자동 고침 기록)
  자동 고침(기록함):
   1. 따옴표 → 원문 괄호: 번역의 '…' / "…" 짝을 원문 「」『』 순서대로 되돌림(원문에 없으면 「」). 글꼴에 ' " 없음 + 원문 토큰 유지.
  손 고침: work/tr/manual.tsv (번호 \t 바꿀 것 \t 바꿀 말 \t 까닭) — 그 줄에 정확히 한 번 있어야 함.
  python tools/tr.py
"""
import csv, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import qa

OUT = os.path.join(ROOT, 'work', 'tr')
QUOTE = re.compile(r"'([^']*)'|\"([^\"]*)\"")


def fix_quotes(jp, ko):
    pairs = re.findall(r'([「『])', jp)
    k = [0]

    def rep(m):
        o = pairs[k[0]] if k[0] < len(pairs) else '「'
        k[0] += 1
        return o + (m.group(1) if m.group(1) is not None else m.group(2)) + {'「': '」', '『': '』'}[o]
    return QUOTE.sub(rep, ko)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    S = qa.load(qa.SRC); T = qa.load(qa.TR)
    os.makedirs(OUT, exist_ok=True)
    ch = []
    rows = {}
    for n, s in S.items():
        ko = T[n]['ko']
        assert T[n]['jp'] == s['jp'] and T[n]['pos'] == s['pos'], n
        new = fix_quotes(s['jp'], ko)
        if new != ko:
            ch.append((n, '따옴표→원문괄호', ko, new)); ko = new
        rows[n] = [n, s['pos'], s['jp'], ko]
    mp = os.path.join(OUT, 'manual.tsv')
    if os.path.exists(mp):
        for l in open(mp, encoding='utf-8').read().split('\n')[1:]:
            if not l.strip() or l.startswith('#'):
                continue
            n, a, b, why = (l.split('\t') + [''] * 4)[:4]
            r = rows[n]
            assert r[3].count(a) == 1, (n, a, r[3])
            ch.append((n, '손:' + why, a, b)); r[3] = r[3].replace(a, b)
    with open(os.path.join(OUT, 'ko.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('번호\t위치\tJP\tKO\n')
        for r in rows.values():
            f.write('\t'.join(r) + '\n')
    with open(os.path.join(OUT, 'changes.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('번호\t종류\t전\t후\n')
        for c in ch:
            f.write('\t'.join(c) + '\n')
    print('번역 %d줄 → work/tr/ko.tsv · 고침 %d' % (len(rows), len(ch)))
    import collections
    print(collections.Counter(c[1] for c in ch))


if __name__ == '__main__':
    main()
