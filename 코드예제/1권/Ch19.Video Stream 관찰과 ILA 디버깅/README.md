# Ch19. Video Stream 관찰과 ILA 디버깅 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/axis_video_filter_with_ila.sv` | mark_debug 속성으로 ILA Probe가 삽입된 Grayscale 필터 |
| `rtl/axis_video_stats.sv` | AXI4-Stream Video 통계 수집 모듈 (프레임/라인/BP 카운터) |
| `sw/video_debug.c` | VDMA 상태 레지스터 진단 및 ILA 가이드 출력 |
| `sw/video_debug.h` | video_debug.c 헤더 파일 |

## ILA 삽입 절차 (Vivado mark_debug 방식)

1. `axis_video_filter_with_ila.sv`를 프로젝트에 추가
2. Synthesis 실행 (Run Synthesis)
3. Open Synthesized Design
4. Tools -> Set Up Debug 클릭
5. "Find Nets to Add" 클릭 -> `dbg_in_*`, `dbg_out_*` 신호 자동 감지
6. 모두 선택 -> Add
7. ILA Core 설정:
   - Data Depth: 1024
   - Input Pipe Stages: 0
8. Next -> Finish -> Save Constraints
9. Implementation 재실행 -> Bitstream 생성

## ILA Trigger 설정 시나리오

### 시나리오 1: Frame Start 캡처

```text
Trigger Mode  : Basic
Probe         : TUSER (dbg_in_tuser)
Condition     : == 1
Data Depth    : 1024 (Frame Start 이후 관찰)
```

### 시나리오 2: Backpressure 캡처

```text
Trigger Mode  : Basic
Probe0        : TVALID (dbg_in_tvalid) == 1
Probe1        : TREADY (dbg_in_tready) == 0
Condition     : Probe0 AND Probe1
Trigger Pos   : 256 (Backpressure 전 상황도 저장)
```

### 시나리오 3: Line End 주기 측정

```text
Trigger Mode  : Basic
Probe         : TLAST (dbg_in_tlast) == 1
Data Depth    : 2048 (두 TLAST 사이 측정용)
```

## ILA Waveform 분석 체크리스트

| 확인 항목 | 정상값 (1280x720 60Hz) | 판정 기준 |
|----------|----------------------|---------|
| TUSER=1 후 첫 TLAST=1까지 클럭 수 | 1280 클럭 | +-2 클럭 이내 |
| TUSER 펄스 간격 (프레임 주기) | 1,237,500 클럭 | 74.25MHz / 60fps |
| TREADY=0 최대 지속 클럭 | 74,250 클럭 미만 | 1ms = 74,250 클럭 |
| TVALID이 TREADY=0 구간에서 유지 | 항상 1 | 프로토콜 규칙 |

## 빌드 방법 (Vitis Bare-metal)

Vitis 프로젝트에 다음 파일 추가:
- `video_debug.h`, `video_debug.c` (이 챕터)
- `vdma_ctrl.h` (Ch15, XPAR_AXI_VDMA_0_BASEADDR 정의)

사용 예:
```c
#include "video_debug.h"
#include "xparameters.h"

// BTN 누를 때 VDMA 전체 진단 출력
vdma_debug_full_report(XPAR_AXI_VDMA_0_BASEADDR);
```

## 예상 UART 출력 (정상 동작 시)

```
=== VDMA 상태 진단 ===
[MM2S (DDR->HDMI)] Status: 0x00000002
  [ ] Idle -- 정상 대기 상태.
  [OK] 오류 없음 -- 정상 동작 중.
[S2MM (CAM->DDR)] Status: 0x00000002
  [ ] Idle -- 정상 대기 상태.
  [OK] 오류 없음 -- 정상 동작 중.
======================

=== ILA 진단 가이드 ===
ILA Trigger 설정 시나리오:
  1. Frame Start 캡처: TUSER == 1
  2. Backpressure 감지: TVALID==1 AND TREADY==0
  3. Line End 주기 측정: TLAST == 1
...
```

## VDMA 오류 코드 해석

| 오류 | 의미 | ILA 진단 방법 |
|------|------|-------------|
| SOF Early | TUSER(Frame Start)가 너무 이름 | TUSER 주기 측정 |
| SOF Late | TUSER(Frame Start)가 너무 늦음 | 필터 파이프라인 지연 확인 |
| EOL Early | TLAST(Line End)가 너무 이름 | 라인 픽셀 카운터 확인 |
| EOL Late | TLAST(Line End)가 너무 늦음 | H_ACTIVE 파라미터 확인 |

## axis_video_stats 사용 예시 (Testbench)

```systemverilog
axis_video_stats #(.V_ACTIVE(720)) u_stats (
    .aclk        (aclk),
    .aresetn     (aresetn),
    .clear       (1'b0),
    .tvalid      (filter_tvalid),
    .tready      (filter_tready),
    .tlast       (filter_tlast),
    .tuser       (filter_tuser),
    .frame_count (stat_frame_count),
    .line_count  (stat_line_count),
    .pixel_count (stat_pixel_count),
    .bp_count    (stat_bp_count),
    .bp_max_len  (stat_bp_max_len)
);
```

## 관련 챕터

- Chapter 17: 영상 데이터 흐름 (pixel_counter 기반)
- Chapter 18: AXI4-Stream Video 신호 (axis_video_passthrough, axis_video_checker)
- Chapter 19: Video Stream 관찰과 ILA 디버깅 (이 챕터)
- Chapter 20: AXI4-Stream 비디오 필터 테스트벤치 (axis_video_stats 활용)
