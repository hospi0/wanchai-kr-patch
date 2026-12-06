# -*- coding: utf-8 -*-
"""동영상(FILM .CPK) 소리 (완차이 12-06: 두 디스크 전부, 이름 없으면 전부) → work/audio/<이름>.wav (16 kHz 모노, 받아쓰기용) + work/audio_src/ 원래 표본율 wav
  (D의 식탁 tools/extract_audio.py 에서 가져옴 2026-11-28 — 1장, 스테레오도 받음)
  python tools/extract_audio.py [이름 …]   (기본 OPENING)
  FILM 소리: 16비트 = 빅 엔디언 부호 · 8비트 = 부호 있음. 스테레오는 조각 안에서 왼쪽 절반·오른쪽 절반(새턴 FILM) → 평균."""
import os, struct, subprocess, sys, wave
import numpy as np
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(__file__))
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
import disc
import filmcpk
FF = r'C:/claude/utils/ffmpeg-9.0.1-essentials_build/bin/ffmpeg.exe'
OUT = os.path.join(ROOT, 'work', 'audio'); SRC = os.path.join(ROOT, 'work', 'audio_src')
os.makedirs(OUT, exist_ok=True); os.makedirs(SRC, exist_ok=True)
names = sys.argv[1:]
for n in (0, 1):
  for p in sorted(disc.files(n)):
    key = p[:-4]
    if not p.endswith('.CPK') or (names and key not in names): continue
    f = filmcpk.read(disc.read(n, p))
    fd = f['head'][16:48]; rate = struct.unpack_from('>H', fd, 24)[0]; ch, bits = fd[21], fd[22]
    print(p, 'rate', rate, 'ch', ch, 'bits', bits, '조각', len(f['chunks']))
    if not rate or not bits: continue
    parts = []
    for c, e in zip(f['chunks'], f['stab']):
        if e[2] != 0xFFFFFFFF: continue
        a = np.frombuffer(c[:len(c) // 2 * 2], '>i2').astype(np.int32) if bits == 16 else np.frombuffer(c, 'i1').astype(np.int32) << 8
        if ch == 2:
            h = len(a) // 2; a = (a[:h] + a[h:2 * h]) // 2
        parts.append(a)
    a = np.concatenate(parts).astype('<i2')
    sp = os.path.join(SRC, key + '.wav'); dst = os.path.join(OUT, key + '.wav')
    w = wave.open(sp, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(a.tobytes()); w.close()
    subprocess.run([FF, '-v', 'error', '-y', '-i', sp, '-ar', '16000', '-ac', '1', dst], check=True)
    print(key, rate, bits, '%.1f초' % (len(a) / rate), dst)
