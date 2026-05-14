# Ch09. 통합 Register Map 설계 — 코드예제

## 파일 목록

| 폴더 | 파일 | 설명 |
|------|------|------|
| sw/ | register_map.h | 통합 AXI4-Lite 레지스터 맵 + 인라인 제어 함수 |
| sw/ | register_map_verify.c | 레지스터 주소 일치 및 R/W 검증 코드 |

## 빌드 / 실행 방법

```
1. register_map.h와 register_map_verify.c를 Vitis 프로젝트에 추가
2. memory_map_final.h (Ch08)도 함께 포함 필요
3. main.c에서:
     register_map_verify_all();
   를 memory_map_test_all() 후, main_loop_run() 전에 호출
4. 모든 [PASS] 확인 후 Main Loop 시작
```

## 주요 인라인 함수

| 함수 | 역할 |
|------|------|
| cnn_soft_reset() | CNN Accelerator 소프트 리셋 |
| cnn_set_addresses(in,wt,out) | 입력/가중치/출력 주소 설정 |
| cnn_set_image_config(h,w,ic,oc) | 이미지 크기 및 채널 설정 |
| cnn_start_and_wait() | CNN 실행 + Done 폴링 |
| cnn_reg_dump() | 레지스터 덤프 UART 출력 |
| vfilter_set_mode(mode) | 영상 필터 모드 설정 |
| register_map_verify_all() | 전체 레지스터 맵 검증 |
| print_error_status() | 오류 상태 UART 출력 |

## 레지스터 주소 상수 사용법

```c
#include "register_map.h"

/* CNN Accelerator 초기화 */
cnn_soft_reset();
cnn_set_addresses(CNN_INPUT_BASE, CNN_WEIGHT_BASE, CNN_OUTPUT_BASE);
cnn_set_image_config(28, 28, 1, 8);

/* CNN 실행 */
int ret = cnn_start_and_wait();
if (ret == 0) { /* 성공 */ }
else if (ret == -1) { /* 하드웨어 오류 */ }
else if (ret == -2) { /* 타임아웃 */ }

/* 영상 필터 Grayscale 모드 */
vfilter_set_mode(VF_MODE_GRAYSCALE);
```
