# -*- coding: utf-8 -*-
r"""동영상 받아쓰기 (2026-12-06, 백물어 asr_vocal.py 에서) — work/audio/<이름>.wav(16 kHz) → work/asr/<이름>.json · .tsv
  large-v3 · VAD 끔(짧은 외침 버림 방지) · 낱말 시각.  C:\claude\utils\whisper-venv\Scripts\python.exe tools/asr.py [이름…]"""
import glob, json, os, sys, wave
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'work', 'asr')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    from faster_whisper import WhisperModel
    os.makedirs(OUT, exist_ok=True)
    keys = sys.argv[1:] or sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(ROOT, 'work', 'audio', '*.wav')))
    m = WhisperModel('large-v3', device='cuda', compute_type='float16')
    for k in keys:
        w = wave.open(os.path.join(ROOT, 'work', 'audio', k + '.wav'))
        a = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
        segs, _ = m.transcribe(a, language='ja', beam_size=5, condition_on_previous_text=False, vad_filter=False,
                               word_timestamps=True, no_speech_threshold=0.9)
        segs = [[round(s.start, 2), round(s.end, 2), s.text.strip(), round(s.no_speech_prob, 2), round(s.avg_logprob, 2),
                 [[round(x.start, 2), round(x.end, 2), x.word] for x in (s.words or [])]] for s in segs]
        json.dump({'key': k, 'segs': segs}, open(os.path.join(OUT, k + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        with open(os.path.join(OUT, k + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
            f.write('시작\t끝\t받아쓰기\t무음확률\tlogprob\n')
            for s in segs:
                f.write('%.2f\t%.2f\t%s\t%.2f\t%.2f\n' % tuple(s[:5]))
        print(k, len(segs), flush=True)


if __name__ == '__main__':
    main()
