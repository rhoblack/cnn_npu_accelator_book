# Ch11. Memory-mapped I/O와 volatile — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/video_filter_drv.h` | Video Filter 드라이버 헤더 (레지스터 맵, 비트 마스크, 프로토타입) |
| `sw/video_filter_drv.c` | Video Filter 드라이버 구현 (volatile, RMW, Timeout, 읽백 검증) |
| `python/volatile_sim.py` | volatile 유무 차이 및 RMW 패턴 동작 시뮬레이터 |

## 빌드 방법

### sw/video_filter_drv.c (Vitis Bare-metal)

1. Vitis -> New Application Project (Standalone BSP)
2. `video_filter_drv.h`와 `video_filter_drv.c`를 `src/` 폴더에 추가
3. `main.c`에서 드라이버 사용 예시:

```c
#include "video_filter_drv.h"

int main(void) {
    if (vf_init(128) != 0) { while (1); }
    vf_print_status();

    vf_set_mode(VF_MODE_GRAY);
    vf_print_status();

    vf_set_mode(VF_MODE_SOBEL);
    vf_set_threshold(64);
    vf_print_status();

    while (1) {}
}
```

4. `VF_BASE_ADDR` (0x43C00000)를 Vivado Address Editor에서 확인한 실제 주소로 수정
5. BSP 의존성: `xil_io.h`, `xil_printf.h`, `xtime_l.h` (Standalone BSP 기본 포함)

### python/volatile_sim.py

```powershell
cd python
python volatile_sim.py
```

## 예상 UART 출력 (video_filter_drv.c 사용 시)

```
[VF] 초기화 완료 (thresh=128)
[VF STATUS]
  CTRL   = 0x00000010  enable=1  mode=PASS
  THRESH = 128
  STATUS = 0x00000001  frame_active=1  sobel_ovf=0
[VF] 모드 -> GRAY  ctrl=0x00000011
[VF] 모드 -> SOBEL  ctrl=0x00000013
```

## 핵심 패턴

| 패턴 | 코드 위치 | 설명 |
|------|----------|------|
| `volatile` 필요성 | `vf_wait_frame_active()` | Xil_In32 내부에서 volatile 접근 보장 |
| Read-Modify-Write | `vf_enable()`, `vf_disable()`, `vf_set_mode()` | 특정 비트만 변경, 나머지 비트 보존 |
| 읽백 검증 | `vf_init()` | 쓴 후 읽어서 AXI 연결 오류 즉시 감지 |
| Timeout Polling | `vf_wait_frame_active()` | XTime 기반 정밀 타임아웃 (ms 단위) |
| `GET_BITS` 매크로 | `vf_print_status()` | 비트 필드 추출 가독성 향상 |

## 관련 챕터

- Chapter 11: Memory-mapped I/O와 volatile
- Chapter 8: PS 내부 구성과 메모리 맵 (기초 레지스터 접근)
- Chapter 10: Vitis Bare-metal 프로젝트 작성 (vitis_project_template.c)
- Chapter 12: PS에서 PL 제어하기 (이 드라이버를 실제 시스템에 통합)
