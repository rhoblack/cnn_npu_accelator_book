# Ch37. DDR DMA CNN Accelerator 통합 — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `sw/main_integration.c` | 전체 통합 메인 (DMA+CNN+FC+Softmax+Argmax) |
| `python/uart_compare.py` | FPGA UART 출력 vs Python Golden Model 자동 비교 |

## 실행 방법

### C 통합 코드 (Vitis)
`main_integration.c`를 Vitis 프로젝트에 추가 후 빌드 및 실행.
UART 출력에서 `[RESULT] Predicted digit: X` 확인.

### Python UART 비교 (보드 연결 시)
```bash
cd python
pip install pyserial numpy
python uart_compare.py --port COM3 --baud 115200
```

### 시뮬레이션 모드 (보드 없이 테스트)
```bash
python uart_compare.py --sim
```

## 의존성
- C: Xilinx Vitis BSP
- Python: pyserial, numpy
