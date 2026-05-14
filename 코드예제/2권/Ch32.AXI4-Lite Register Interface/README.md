# Ch32. AXI4-Lite Register Interface — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `rtl/axi4lite_slave.sv` | CNN 가속기 AXI4-Lite Slave 레지스터 인터페이스 완전 구현 |
| `tb/tb_axi4lite_slave.sv` | AXI4-Lite Slave 검증 Testbench (7개 테스트 케이스) |

## 빌드 및 실행 (Vivado xsim)

```tcl
# Vivado Tcl Console
create_project sim_ch32 ./sim_ch32 -part xc7z020clg400-1
add_files -norecurse {rtl/axi4lite_slave.sv tb/tb_axi4lite_slave.sv}
set_property top tb_axi4lite_slave [get_filesets sim_1]
launch_simulation
run all
```

## 테스트 케이스

| TC | 내용 |
|----|------|
| TC1 | REG_INPUT_ADDR 쓰기/읽기 |
| TC2 | REG_WEIGHT_ADDR 쓰기/읽기 |
| TC3 | REG_SIZE (H=28, W=28) |
| TC4 | START 비트 자동 클리어 확인 |
| TC5 | STATUS 레지스터 읽기 |
| TC6 | REG_CONFIG 쓰기/읽기 |
| TC7 | WSTRB 부분 바이트 쓰기 |

## 의존성
- Vivado 2020.2 이상 (xsim 포함)
- SystemVerilog-2012 문법
