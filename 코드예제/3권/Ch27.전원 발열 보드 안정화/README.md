# Ch27. 전원, 발열, 보드 안정화 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/thermal_monitor.c` | XADC 기반 온도 모니터링 및 열 관리 |

## 사용 방법

### thermal_monitor.c 통합

1. `thermal_monitor.c`를 Vitis 프로젝트 `src/`에 복사
2. BSP 의존성: `xadcps` (Standalone BSP → XADCPS)
3. BSP에서 XADCPS 드라이버 활성화 확인:
   - Vitis BSP Settings → standalone → xadcps 체크
4. main.c에 통합:

```c
#include "thermal_monitor.h"  // 헤더 파일 별도 작성 필요

int main(void) {
    thermal_monitor_init();

    while (1) {
        wait_for_new_frame();

        int thermal_status = thermal_management_loop();
        if (thermal_status < 0) {
            // 강제 중지 — CNN/VDMA 이미 종료됨
            while (1) {}  // 대기 (실제로는 안전 루프)
        }

        process_one_frame();
    }
}
```

## 온도 임계값 조정

`thermal_monitor.c` 상단의 매크로를 수정:
```c
#define TEMP_WARNING_C   80.0f   // 경고 온도 (기본: 80°C)
#define TEMP_SHUTDOWN_C  95.0f   // 강제 중지 (기본: 95°C)
```

## 콜백 함수 재정의

CNN/VDMA 중지 동작을 실제 함수와 연결:
```c
// main.c에서 override
void on_thermal_shutdown(float temp) {
    cnn_stop();
    vdma_stop();
    xil_printf("Emergency stop at %.1fC\r\n", temp);
}
```

## 의존성

- Xilinx Standalone BSP (xadcps.h, xil_printf.h, xtime_l.h)
- Zybo Z7-20 (Zynq-7020, XADC 내장)
