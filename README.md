# 완차이 커넥션 (세가 새턴 일본판 2장) 한글 패치

ワンチャイコネクション 의 시험 단계(v0.9) 한글 패치입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.

- 적용 대상: WanChai Connection (Japan) (Disc A)·(Disc B) (3A, 3C) 의 트랙 1
- 원본 md5: 디스크 A `1A64372C44A5B4D79BC2CA23301E3D9E` · 디스크 B `F0419141DF1495A05AE063957FC1F919`

## 폴더

- `tools/` — 추출·빌드·그림 글자·메뉴 폭·동영상 자막·배포 스크립트 (`build.py` 빌더, `gfxkr.py` 그림 글자, `winmenu.py` 명령 상자 폭, `moviesub.py` 동영상 자막, `make_dist.py` 배포 묶음)
- `work/tr/` — 번역(ko.tsv)·손 수정(manual.tsv)·자동 고침 기록(changes.tsv)
- `work/movie/tr_src.tsv` — 동영상 대사 원문 복원·번역, `data/movie_subs.tsv` — 자막 시간표
- `docs/` — 조사·작업 기록

원본 게임 데이터(ROM·그림·음성·영상)는 들어 있지 않습니다.
