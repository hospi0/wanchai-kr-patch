# -*- coding: utf-8 -*-
"""work/movie/tr_src.tsv(id·원문 복원·번역·비고, 번역 «-» = 자막 없음) + work/movie/script_asr.tsv(시각) → data/movie_subs.tsv (2026-12-06)"""
import csv, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
asr = {r[0]: r for r in list(csv.reader(open(os.path.join(ROOT, 'work/movie/script_asr.tsv'), encoding='utf-8'), delimiter='\t'))[1:]}
tr = list(csv.reader(open(os.path.join(ROOT, 'work/movie/tr_src.tsv'), encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))[1:]
assert len(tr) == len(asr) and all(r[0] in asr for r in tr)
n = 0
with open(os.path.join(ROOT, 'data/movie_subs.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    f.write('id\t영상\t시작\t끝\t원문\t번역\t비고\n')
    for r in tr:
        r = (r + [''] * 4)[:4]
        if r[2] == '-':
            continue
        a = asr[r[0]]
        f.write('\t'.join([r[0], a[1], a[2], a[3], r[1], r[2], r[3]]) + '\n'); n += 1
print('자막', n)
