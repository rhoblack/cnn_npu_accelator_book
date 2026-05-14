# Ch20. HDMI Overlay 개념 — 코드 예제

## 파일 목록

| 파일 | 언어 | 설명 |
|------|------|------|
| sw/overlay.h | C | Overlay 모듈 헤더 (공개 인터페이스) |
| sw/overlay.c | C | Overlay 구현 (draw_pixel, draw_box, flush 등) |
| python/overlay_sim.py | Python | Overlay 로직 시뮬레이터 및 주소 계산 검증 |

## 빌드 방법 (Vitis Bare-metal)

1. sw/ 폴더의 overlay.h, overlay.c를 Vitis 프로젝트 src/ 에 복사
2. memory_map.h에서 FB_WIDTH, FB_HEIGHT, FRAME_BUFFER_BASE 매크로 확인
3. 프로젝트 빌드 후 FPGA에 다운로드

## Python 시뮬레이터 실행

```
cd python
pip install numpy Pillow
python overlay_sim.py
```

출력:
- 주소 계산 검증 결과 (콘솔)
- test_draw_box.png (ROI 박스 Overlay 시각화)

## 의존성

- Xilinx xil_cache.h (Vitis BSP 포함)
- numpy >= 1.20
- Pillow >= 8.0
