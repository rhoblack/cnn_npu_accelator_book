# Ch11. ROI 추출 — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `sw/roi.c` | Bare-metal C — ROI 계산, 추출, 디버그 |
| `python/roi_verify.py` | Python — ROI 좌표 검증 및 시각화 |

## 빌드 / 실행

### Bare-metal
- `roi.c`와 `frame_buffer_read.c`(Ch10)를 함께 빌드
- `memory_map.h`(Ch08) 인클루드 경로 필요

### Python
```bash
pip install numpy Pillow
python roi_verify.py
python roi_verify.py --image frame_dump.png --out roi_viz.png
```

## 의존성
- Ch10 `frame_buffer_read.c` (copy_roi, read_pixel, pixel_addr)
- Ch08 `memory_map.h`
