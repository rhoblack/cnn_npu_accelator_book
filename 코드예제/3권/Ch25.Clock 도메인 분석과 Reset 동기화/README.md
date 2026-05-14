# Ch25. Clock 도메인 분석과 Reset 동기화 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/reset_sync.sv` | Async Assert / Sync De-assert Reset 동기화 모듈 |
| `rtl/cdc_sync_1bit.sv` | 단일 비트 CDC 2-Flop Synchronizer + system_reset_ctrl |
| `tb/tb_reset_cdc.sv` | reset_sync + cdc_sync_1bit 통합 Testbench |

## 시뮬레이션 실행 (Vivado)

1. Vivado 프로젝트 생성 후 rtl/, tb/ 파일 추가
2. Simulation Sources에 `tb_reset_cdc.sv` 설정
3. Behavioral Simulation 실행
4. 파형 창에서 `arst_n`, `axi_rst_n`, `pixel_rst_n`, `src_pulse`, `dst_sync` 추가

## 예상 출력

```
=== Reset Sync + CDC 1-bit Testbench ===
CLK100 = 100 MHz, CLK148 = 148.5 MHz
[TEST1] Async Reset Assert
PASS: axi_rst_n goes LOW immediately (async)
[TEST2] Sync Reset De-assert
PASS: axi_rst_n goes HIGH after 2 clocks (sync)
[TEST3] CDC 1-bit Synchronizer (100MHz → 148.5MHz)
PASS: CDC propagation successful
=== Testbench Summary ===
PASS: 3, FAIL: 0
STATUS: ALL TESTS PASSED
```

## CDC 분석 (Vivado)

합성 완료 후 Vivado에서:
```tcl
report_cdc -file cdc_report.rpt -details
```

`ASYNC_REG = "TRUE"` 속성이 올바르게 적용된 경우 `safe` 판정이 나타나야 한다.

## 의존성

- Vivado 2020.2+ (Behavioral Simulation)
- SystemVerilog 2012 이상
