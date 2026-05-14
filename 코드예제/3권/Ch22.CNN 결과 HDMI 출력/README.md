# Ch22. CNN 결과 HDMI 출력 — 코드 예제

## 파일 목록

| 파일 | 언어 | 설명 |
|------|------|------|
| sw/hdmi_overlay_manager.h | C | Overlay 관리자 헤더 (구조체, 함수 선언) |
| sw/hdmi_overlay_manager.c | C | 전체 Overlay 통합 관리자 구현 |
| python/overlay_performance.py | Python | Overlay 성능 모델 + FPS 시뮬레이션 + 화면 시각화 |

## 핵심 함수

| 함수 | 설명 |
|------|------|
| `overlay_manager_init()` | Overlay 모듈 초기화, 시작 화면 표시 |
| `overlay_update_full()` | 매 프레임 CNN 결과 Overlay 전체 갱신 |
| `overlay_draw_corner_markers()` | ROI 코너 마커 그리기 |
| `overlay_draw_top3()` | 상위 3개 클래스 리스트 표시 |
| `overlay_draw_processing_time()` | CNN/DMA 처리 시간 패널 표시 |
| `fps_update()` | FPS 이동 평균 계산 |

## 빌드 방법 (Vitis Bare-metal)

1. sw/ 폴더의 hdmi_overlay_manager.h, hdmi_overlay_manager.c를 Vitis 프로젝트 src/ 에 복사
2. Ch20의 overlay.h/c, Ch21의 font.h/c, text_overlay.c도 함께 포함
3. main.c에서 `#include "hdmi_overlay_manager.h"` 추가
4. 사용 예:
   ```c
   overlay_manager_init(FRAME_BUFFER_BASE);
   fps_counter_init(&fps_ctr);
   /* ... CNN 추론 ... */
   overlay_update_full(&roi, &result, &timing, fps_update(&fps_ctr));
   ```

## Python 성능 분석 실행

```
cd python
pip install numpy Pillow
python overlay_performance.py
```

출력:
- Overlay 연산별 처리 시간 분해 (콘솔)
- Flush 전략 비교 (전체 vs 영역별)
- FPS 시뮬레이션 표
- test_final_screen.png (최종 화면 레이아웃 미리보기)

## 의존성

- Ch20: overlay.h / overlay.c
- Ch21: font.h / font.c / text_overlay.c
- Xilinx xtime_l.h (Vitis BSP)
- numpy >= 1.20
- Pillow >= 8.0
