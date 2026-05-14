# Ch13. Resize / Downsampling — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `sw/resize.c` | Bare-metal C — NN Resize, Block Average, 파이프라인 |
| `python/resize_golden.py` | Python Golden Model — C 코드 결과 검증 |

## 빌드 / 실행

### Bare-metal
- `resize.c`를 프로젝트에 추가
- `grayscale.c`(Ch12) 의존

### Python
```bash
pip install numpy Pillow
python resize_golden.py --sim
python resize_golden.py --input gray224.bin --compare resize_c.bin
```

## 알고리즘 요약
- `nearest_neighbor_resize()`: Q8.8 고정소수점 배율, 범용
- `pixel_skip_8x()`: 224→28 전용, 최소 연산
- `block_average_resize()`: 8×8 평균, 앨리어싱 감소
- `resize_224_to_28_staged()`: 3단계 2× 축소 파이프라인
