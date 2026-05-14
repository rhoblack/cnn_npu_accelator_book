# Ch35. AXI4-Stream CNN Core — 코드예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `rtl/axis_cnn_wrapper.sv` | AXI4-Stream CNN Core 래퍼 (S_AXIS + CNN FSM + M_AXIS) |
| `tb/tb_axis_cnn.sv` | Random Backpressure 포함 Testbench |

## 빌드 (Vivado)

```tcl
add_files {rtl/axis_cnn_wrapper.sv tb/tb_axis_cnn.sv}
set_property top tb_axis_cnn [get_filesets sim_1]
launch_simulation
run all
```

## 의존성
- Vivado 2020.2 이상
- SystemVerilog-2012
