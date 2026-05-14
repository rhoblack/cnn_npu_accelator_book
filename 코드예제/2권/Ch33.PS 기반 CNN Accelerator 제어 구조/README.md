# Ch33. PS 기반 CNN Accelerator 제어 구조 — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `sw/cnn_driver.h` | CNN Accelerator 드라이버 헤더 |
| `sw/cnn_driver.c` | CNN Accelerator 드라이버 전체 구현 |

## 사용법

```c
#include "cnn_driver.h"
#include "xaxidma.h"

XAxiDma dma_inst;
// ... DMA 초기화 ...
cnn_accel_init(&dma_inst);
cnn_accel_set_weight((uint32_t)weight_buf);
int ret = cnn_run_conv_layer(input_data, 28, 28, output, output_size, 8);
if (ret != 0) xil_printf("Error: %d\r\n", ret);
```

## 의존성
- Xilinx Vitis / SDK
- xil_cache.h, xaxidma.h, xparameters.h (BSP 자동 포함)
