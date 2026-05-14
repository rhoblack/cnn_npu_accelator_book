# Ch28. 최종 프로젝트 Level 1 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `level1_main.c` | Level 1 전체 main 함수 — Pcam 초기화, VDMA 설정, 필터 제어, ROI Draw, FPS 출력 |

## 빌드 방법

1. Vitis 2021.1 에서 Bare-metal Application 프로젝트 생성
2. BSP: Zybo Z7-20 Zynq-7020, FreeRTOS 없음
3. `level1_main.c` 를 `src/` 에 복사
4. BSP 라이브러리: `xaxivdma`, `xiic`, `xuartps` 포함 확인
5. Build → Program FPGA → Run

## 실행 방법

1. UART 터미널: 115200 bps, 8N1
2. FPGA Bitstream 로드 후 Vitis에서 Run
3. 터미널에 "System running..." 메시지 확인
4. 키 입력으로 필터 전환:
   - `0`: Bypass (컬러 그대로)
   - `1`: Grayscale
   - `2`: Threshold
   - `3`: Sobel edge
   - `4`: Invert

## 의존성

- Xilinx SDK / Vitis 2021.1
- AXI VDMA Xilinx IP (XPAR_AXI_VDMA_0_DEVICE_ID)
- AXI IIC IP (XPAR_IIC_0_DEVICE_ID)
- UARTPs (XPAR_XUARTPS_0_BASEADDR)
- DDR: 최소 16 MB (Frame Buffer 3장 × 2.76 MB)
