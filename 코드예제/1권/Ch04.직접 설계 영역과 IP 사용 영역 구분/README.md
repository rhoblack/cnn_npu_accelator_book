# Ch04. 직접 설계 영역과 IP 사용 영역 구분 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/video_filter_top.sv` | Video Filter 최상위 모듈 (Passthrough 뼈대) |
| `sw/filter_ctrl.h` | Video Filter 레지스터 접근 C 헤더 |

## 레지스터 맵

```
Offset | 이름   | R/W | 설명
-------|--------|-----|-------------------------------
0x00   | CTRL   | R/W | [2]=ENABLE, [1:0]=MODE
0x04   | THRESH | R/W | [7:0]=threshold value (0~255)
0x08   | STATUS | R   | [0]=frame_active, [1]=overflow
```

MODE 값:
- `00` (0): Passthrough — 원본 영상 그대로 통과
- `01` (1): Grayscale — RGB → Grayscale 변환
- `10` (2): Threshold — 이진화
- `11` (3): Sobel Edge Detection

## 시뮬레이션 (video_filter_top.sv)

이 파일은 Ch12에서 완성될 `axi_lite_regs.sv`에 의존합니다.
독립 시뮬레이션을 위해서는 Ch12의 axi_lite_regs.sv를 먼저 완성하거나,
Ch20의 Testbench를 참고하십시오.

## 빌드 방법 (Vitis C 코드)

```c
#include "filter_ctrl.h"
#include "xparameters.h"

// Grayscale 모드 설정 예시
filter_set_mode(XPAR_VIDEO_FILTER_0_BASEADDR, FILTER_MODE_GRAY);
filter_set_threshold(XPAR_VIDEO_FILTER_0_BASEADDR, 128);
filter_enable(XPAR_VIDEO_FILTER_0_BASEADDR);
```

## 관련 챕터

- Chapter 4: 직접 설계 영역과 IP 사용 영역 구분
- 실습 4-B: Video Filter 레지스터 맵 C 헤더 작성
- Chapter 12 (Part2): axi_lite_regs.sv 구현
- Chapter 20~25 (Part5): 실제 필터 로직 구현
