# Ch10. Frame Buffer에서 영상 데이터 읽기 — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `sw/frame_buffer_read.c` | Bare-metal C — 픽셀 읽기, ROI 복사, UART Dump |
| `python/frame_dump_receiver.py` | PC Python — UART Dump 수신 및 PNG 저장 |

## 빌드 / 실행 방법

### Bare-metal (Vitis)
1. Vitis에서 3권 통합 프로젝트에 `frame_buffer_read.c` 추가
2. `memory_map.h`(Ch08)가 인클루드 경로에 있어야 함
3. BSP에서 `xil_cache`, `xil_printf` 제공 확인

### Python
```bash
pip install pyserial numpy Pillow
# 실제 보드 연결 후
python frame_dump_receiver.py --port COM3 --baud 115200
# UART 없이 시뮬레이션 테스트
python frame_dump_receiver.py --sim --out test.png
```

## 의존성
- Vitis 2022.2 / Bare-metal BSP (Zynq-7020)
- Python 3.8+, pyserial, numpy, Pillow
