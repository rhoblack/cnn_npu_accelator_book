# Ch12. Grayscale 변환과 정규화 — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `sw/grayscale.c` | Bare-metal C — BT.601 변환 + INT8 정규화 |
| `python/grayscale_golden.py` | Python Golden Model — C 코드 검증 |

## 빌드 / 실행

### Bare-metal
- `grayscale.c`를 프로젝트에 추가
- `roi.c`(Ch11), `frame_buffer_read.c`(Ch10) 의존

### Python
```bash
pip install numpy Pillow
python grayscale_golden.py --sim                     # 더미 테스트
python grayscale_golden.py --input roi_dump.png      # 실제 이미지
python grayscale_golden.py --input roi.png --compare gray_dump.bin  # 비교
```

## 변환 공식 요약
- Grayscale: `gray = (77R + 150G + 29B) >> 8`  (BT.601 정수 근사)
- 정규화: `norm = gray >> 1`  (0~127, INT8)
