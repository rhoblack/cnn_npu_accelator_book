# Ch06. PS 통합 제어 구조 — 코드예제

## 파일 목록

| 폴더 | 파일 | 설명 |
|------|------|------|
| sw/ | platform_init.h | 모든 HW 초기화 함수 선언, 레지스터 맵, 디버그 매크로 |
| sw/ | platform_init.c | 전체 플랫폼 초기화 구현 (역순 초기화 패턴) |

## 빌드 / 실행 방법

```
1. Vitis 2022.1 프로젝트의 src/ 폴더에 다음 파일 복사:
   - platform_init.h / platform_init.c
   - memory_map.h (Ch05 코드예제에서 복사)
2. BSP 라이브러리 확인: xaxidma, xaxivdma, xiicps, xil_cache
3. xparameters.h에서 DEVICE_ID 및 BASEADDR 값 확인 후 일치 여부 점검
4. Build → Program FPGA → Run
5. UART 115200 baud 출력 확인
```

## 의존성

| 항목 | 비고 |
|------|------|
| memory_map.h | Ch05 코드예제 필요 |
| xaxidma.h | Vitis BSP (axidma) |
| xaxivdma.h | Vitis BSP (axivdma) |
| xiicps.h | Vitis BSP (xiicps) |
| xil_cache.h | Vitis BSP (standalone) |

## 주요 함수

| 함수 | 역할 |
|------|------|
| platform_init_all() | 전체 HW 역순 초기화 |
| init_hdmi_overlay() | Overlay Buffer 클리어 |
| init_axi_dma() | DMA Simple Mode 초기화 |
| init_cnn_accelerator() | CNN Accel 레지스터 설정 |
| init_video_filter() | 필터 Bypass 설정 |
| init_vdma() | VDMA 트리플 버퍼 시작 |
| init_pcam() | OV5640 I2C 레지스터 배열 전송 |
| cnn_run_and_wait() | CNN 실행 및 Done 폴링 |
| dma_send_to_cnn() | MM2S 전송 + Cache Flush |
| dma_recv_from_cnn() | S2MM 수신 + Cache Invalidate |
