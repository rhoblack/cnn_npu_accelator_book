# Ch36. AXI DMA와 DDR 데이터 전송 — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `sw/dma_driver.c` | AXI DMA Simple Mode 완전 드라이버 (MM2S/S2MM/양방향) |
| `python/dma_size_calculator.py` | DMA 전송 크기 및 버퍼 정렬 자동 계산기 |

## 실행 방법

### Python 계산기
```bash
cd python
python dma_size_calculator.py
# MNIST CNN DMA 파라미터와 C 매크로 정의 출력
```

### C 드라이버 통합
```c
#include "dma_driver.h"
XAxiDma dma;
dma_init(&dma);
dma_bidirectional_transfer(&dma, input_buf, 784, output_buf, 512);
```

## 의존성
- Python: 표준 라이브러리만 사용
- C: Xilinx Vitis BSP (xaxidma.h, xil_cache.h)
