# Ch11. Vivado Simulator 환경 구성과 RTL 워밍업 — 코드 예제

## 파일 목록

### rtl/
| 파일 | 설명 |
|------|------|
| `counter_sv.sv` | SystemVerilog N비트 Up-counter (parameter WIDTH, 동기 리셋) |
| `prescaler.sv` | 클럭 분주기 (DIV_RATIO parameter, tick 펄스 출력) |
| `counter_top.sv` | 보드용 Top 모듈 (Prescaler + Counter + LED) |

### tb/
| 파일 | 설명 |
|------|------|
| `tb_counter_sv.sv` | 카운터 Testbench, 자동 Pass/Fail 검증 포함 |

## Vivado 시뮬레이션 실행 방법

1. Vivado에서 RTL Project 생성 (Do not specify sources 체크)
2. Add Sources → Add or Create Simulation Sources
3. 소스 추가 순서 (중요):
   - `rtl/counter_sv.sv`
   - `rtl/prescaler.sv`
   - `rtl/counter_top.sv`
   - `tb/tb_counter_sv.sv` (Simulation Only 체크)
4. Flow Navigator → Run Simulation → Run Behavioral Simulation
5. TCL Console에서 결과 확인:
   - `RESULT: PASS (0 errors)` → 정상
   - `RESULT: FAIL (N errors)` → 오류 수 확인 후 수정

## 보드 실습 (Zybo Z7-20)

counter_top.sv를 합성·구현 프로젝트에 추가한 뒤, 아래 XDC 제약을 적용합니다.

```xdc
# 125 MHz 클럭
set_property PACKAGE_PIN K17 [get_ports clk]
set_property IOSTANDARD LVCMOS33 [get_ports clk]
create_clock -period 8.000 -name sys_clk_pin -waveform {0.000 4.000} [get_ports clk]

# BTN0 (리셋)
set_property PACKAGE_PIN K18 [get_ports rst]
set_property IOSTANDARD LVCMOS33 [get_ports rst]

# LED
set_property PACKAGE_PIN M14 [get_ports {led[0]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[0]}]
set_property PACKAGE_PIN M15 [get_ports {led[1]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[1]}]
set_property PACKAGE_PIN G14 [get_ports {led[2]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[2]}]
set_property PACKAGE_PIN D18 [get_ports {led[3]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[3]}]
```

## 파라미터 변경 방법

8비트 카운터로 변경:
```systemverilog
counter_sv #(.WIDTH(8)) u_counter ( ... );
```

분주 속도 변경 (0.25초 주기):
```systemverilog
prescaler #(.DIV_RATIO(31_250_000)) u_prescaler ( ... );
```
