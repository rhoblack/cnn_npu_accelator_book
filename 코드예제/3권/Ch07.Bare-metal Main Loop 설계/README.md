# Ch07. Bare-metal Main Loop 설계 — 코드예제

## 파일 목록

| 폴더 | 파일 | 설명 |
|------|------|------|
| sw/ | main_loop.c | Frame 단위 처리 Main Loop 전체 구현 |

## 빌드 / 실행 방법

```
1. Vitis 프로젝트에 다음 파일 추가:
   - main_loop.c
   - memory_map.h (Ch05)
   - platform_init.h / platform_init.c (Ch06)
2. main() 함수에서 platform_init_all() → main_loop_run() 순서로 호출
3. UART 115200 baud 출력 확인
```

## 주요 함수

| 함수 | 역할 |
|------|------|
| main_loop_run() | 전체 Frame 처리 루프 (무한 반복) |
| wait_for_new_frame() | VDMA Park 레지스터 폴링, 새 Frame 인덱스 반환 |
| extract_roi_grayscale() | Center ROI + Nearest-Neighbor Resize + BT.601 Grayscale |
| quantize_to_cnn_input() | uint8 → int8 Quantization (zero_point=128) |
| argmax_fc_out() | FC 출력에서 최대 클래스 인덱스 반환 |
| confidence_percent() | Confidence 근사 (%) |
| update_overlay() | Overlay Buffer 업데이트 |
| safe_cnn_run() | CNN 실행 + 오류 복구 (최대 3회 재시도) |
| fps_update() / fps_get() | FPS 이동 평균 계산 |

## 설정 상수 (수정 가능)

| 상수 | 기본값 | 설명 |
|------|-------|------|
| ROI_SIZE | 200 | ROI 픽셀 크기 (정사각형) |
| CNN_IN_SIZE | 28 | CNN 입력 크기 (28×28) |
| LOG_INTERVAL | 10 | UART 출력 주기 (프레임 단위) |
| FPS_WINDOW | 16 | FPS 이동 평균 창 크기 |
