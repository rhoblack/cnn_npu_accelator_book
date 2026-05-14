# Ch03. CNN Accelerator 전체 구조 — 코드 예제

## 파일 목록

### rtl/

| 파일 | 용도 |
|------|------|
| `cnn_accel_top_pkg.sv` | CNN 가속기 전체 파라미터 패키지 (2권 공통 사용) |

### sw/

| 파일 | 용도 |
|------|------|
| `cnn_driver_skeleton.c` | PS Bare-metal CNN Driver 스켈레톤 (추론 시퀀스 전체) |

### python/

Ch03는 별도 Python 파일 없음.

---

## 주요 파일 설명

### cnn_accel_top_pkg.sv

2권 전체 CNN 가속기 모듈에서 공통으로 `import cnn_accel_pkg::*;`로 포함하는 파라미터 패키지입니다.

포함 내용:
- 모델 파라미터 (INPUT_H/W/CH, NUM_FILTERS 등)
- 데이터 비트폭 (DATA_W=8, ACCUM_W=32 등)
- AXI4-Lite 레지스터 주소 오프셋
- Layer Controller FSM 상태 `typedef enum`
- DSP48E1용 sign_ext_8to18 function

### cnn_driver_skeleton.c

CNN 추론의 전체 10단계 시퀀스를 C 의사코드로 구현합니다.
실제 Vitis 프로젝트에서 사용하려면 Xil_* API를 언커멘트하고
AXI DMA를 실제 초기화해야 합니다.

---

## 2권 전체에서 이 패키지를 사용하는 방법

```systemverilog
// 모든 CNN 가속기 모듈 상단에:
`timescale 1ns/1ps
import cnn_accel_pkg::*;

module my_module (
    // DATA_W, ACCUM_W 등 패키지 파라미터 직접 사용 가능
    input logic signed [DATA_W-1:0] data_in,
    ...
);
```

---

## Part별 코드 파일 연결

| Part | 챕터 | 이 패키지 활용 방법 |
|------|------|-----------------|
| Part 4 | Ch16 MAC Unit | DSP_P_W, sign_ext_8to18 |
| Part 4 | Ch18 BRAM Buffer | FM_BUF_DEPTH, WT_BUF_DEPTH |
| Part 5 | Ch23 Conv Core | 모든 모델 파라미터 |
| Part 7 | Ch32 AXI4-Lite | REG_CTRL~REG_SCALE_OUT |
| Part 7 | Ch33 Driver | FSM 상태 이름 |
