# Ch31. 최종 프로젝트 Level 3 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `level3_main.c` | Level 3 전체 구현 — 실시간 30fps CNN 추론 |

## 주요 함수

| 함수 | 역할 |
|------|------|
| `build_gray_lut()` | Grayscale 변환 LUT 초기화 (부팅 시 1회) |
| `preprocess_combined()` | ROI+Resize+Grayscale 통합 1루프 |
| `quantize()` | uint8 → INT8 변환 (zero_point=128) |
| `run_cnn()` | DMA + CNN START + DONE 폴링 |
| `check_new_frame()` | VDMA S2MM 프레임 포인터로 새 프레임 감지 |
| `update_led()` | 클래스 결과 → LD3~LD0 이진 표시 |

## 빌드 및 실행

1. Vitis Bare-metal 프로젝트에 `level3_main.c` 추가
2. Build → Program FPGA → Run
3. UART 터미널(115200bps) 열기
4. "[Realtime] FPS=30 | Class=X" 메시지 확인

## 합격 기준

- FPS ≥ 25
- LED 정상 출력
- 5분 연속 안정 동작
