# Ch12. SystemVerilog RTL 핵심 문법 — 코드 예제

## 파일 목록

### rtl/
| 파일 | 설명 |
|------|------|
| `cnn_npu_pkg.sv` | CNN NPU 공통 파라미터 패키지 (DATA_WIDTH, ACC_WIDTH, KERNEL_SIZE 등) |
| `layer_controller_enum.sv` | typedef enum + always_ff/comb 완전 구현 (Layer Controller FSM) |
| `signed_mac_demo.sv` | signed/unsigned 혼합 버그 데모 + 올바른 $signed() 수정 예시 |

### tb/
| 파일 | 설명 |
|------|------|
| `tb_layer_controller_enum.sv` | Layer Controller FSM 자동 Pass/Fail 검증 |

## 시뮬레이션 실행 순서

```
1. cnn_npu_pkg.sv          (패키지 먼저)
2. layer_controller_enum.sv
3. signed_mac_demo.sv
4. tb_layer_controller_enum.sv  (Simulation Only)
```

## cnn_npu_pkg 사용 방법

```systemverilog
// 패키지 임포트 방식 1: 전체 임포트
module my_module import cnn_npu_pkg::*; ( ... );

// 패키지 임포트 방식 2: 개별 항목
module my_module (
    input logic [cnn_npu_pkg::DATA_WIDTH-1:0] data
);
```

## signed/unsigned 버그 확인

`tb_signed_mac_demo`를 작성하여 아래 값을 입력하고 결과를 비교하라.

| pixel_u | weight_s | result_wrong (예상) | result_ok (예상) |
|---------|---------|--------------------|--------------------|
| 8'hFF (255) | 8'hFF (-1) | 65025 (버그) | -255 (올바름) |
| 8'h80 (128) | 8'h80 (-128) | 16384 (버그) | -16384 (올바름) |
