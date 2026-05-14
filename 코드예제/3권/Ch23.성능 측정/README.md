# Ch23. 성능 측정 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/performance_timer.h` | Zynq Global Timer 기반 성능 측정 헤더 |
| `sw/performance_timer.c` | 성능 측정 구현 (채널별 통계, FPS 벤치마크) |
| `python/perf_log_analyzer.py` | UART 로그 파싱 및 병목 분석 Python 스크립트 |

## 빌드 방법 (Vitis)

1. `sw/performance_timer.h`, `sw/performance_timer.c`를 Vitis 프로젝트 `src/` 폴더에 복사
2. BSP 의존성: `xtime_l`, `xil_printf`, `xil_cache` (Standalone BSP에 포함)
3. Makefile에 `performance_timer.c` 추가 또는 Vitis IDE에서 소스로 등록

## Python 실행 방법

```bash
# 의존성
pip install -r requirements.txt  # 표준 라이브러리만 사용, 별도 설치 불필요

# UART 로그 파일 분석
python perf_log_analyzer.py uart_log.txt

# 샘플 데이터로 동작 확인
python perf_log_analyzer.py nonexistent.txt
```

## 사용 예시 (C)

```c
#include "performance_timer.h"

int main(void) {
    perf_timer_init();

    for (int i = 0; i < 100; i++) {
        wait_for_new_frame();
        PERF_START(PERF_CH_FRAME_TOTAL);

        PERF_START(PERF_CH_ROI);
        roi_and_preprocess();
        PERF_STOP(PERF_CH_ROI);

        PERF_START(PERF_CH_DMA_IN);
        dma_send_input();
        PERF_STOP(PERF_CH_DMA_IN);

        PERF_START(PERF_CH_CNN_CORE);
        cnn_run();
        PERF_STOP(PERF_CH_CNN_CORE);

        PERF_START(PERF_CH_OVERLAY);
        overlay_update();
        PERF_STOP(PERF_CH_OVERLAY);

        PERF_STOP(PERF_CH_FRAME_TOTAL);
    }

    perf_print_report();
    return 0;
}
```

## 의존성

- Xilinx Standalone BSP (xtime_l.h, xil_printf.h, xil_cache.h)
- Zybo Z7-20 (Zynq-7020)
- Python 3.7+ (표준 라이브러리만 사용)
