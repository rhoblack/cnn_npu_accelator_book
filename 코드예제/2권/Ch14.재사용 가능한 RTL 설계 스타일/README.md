# Ch14. 재사용 가능한 RTL 설계 스타일 — 코드 예제

## 파일 목록

### rtl/
| 파일 | 설명 |
|------|------|
| `ff2_sync.sv` | 2FF Synchronizer (CDC 단일 비트 동기화, ASYNC_REG 속성 포함) |
| `generate_mac_array.sv` | generate for로 9-MAC Array 자동 생성 + Adder Tree |

### tb/
| 파일 | 설명 |
|------|------|
| `tb_generate_mac_array.sv` | MAC Array 3가지 입력 패턴 자동 검증 |

## 시뮬레이션 실행 순서

```
1. ff2_sync.sv
2. generate_mac_array.sv  (mac_cell 서브모듈 포함)
3. tb_generate_mac_array.sv  (Simulation Only)
```

## generate_mac_array 파라미터

| 파라미터 | 기본값 | 설명 |
|---------|-------|------|
| `DATA_WIDTH` | 8 | INT8 데이터 비트 폭 |
| `KERNEL_SQ` | 9 | MAC 셀 수 (3×3=9, 5×5=25) |
| `MUL_WIDTH` | 16 | 곱셈 결과 비트 폭 (자동 계산) |
| `ACC_WIDTH` | 21 | 누산 결과 비트 폭 (자동 계산) |

## ff2_sync 사용 방법

```systemverilog
// 예: clkA 도메인의 done_flag를 clkB 도메인으로 동기화
ff2_sync #(.WIDTH(1)) u_sync_done (
    .clk_dst (clkB),
    .rst_dst (rst_b),
    .d       (done_flag_clkA),
    .q       (done_flag_clkB)
);
```

## ASYNC_REG 속성

`ff2_sync.sv`에 적용된 `(* ASYNC_REG = "TRUE" *)` 속성은 Vivado에게 해당 플립플롭이 비동기 입력을 받음을 알리고, 플로어플래닝 시 두 FF를 가까이 배치하도록 지시한다. 이를 통해 메타안정성 해결 시간(MTBF)을 향상시킨다.
