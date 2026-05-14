# Chapter 26. Multi-channel과 Multiple Filter — 코드 예제

2권 Chapter 26 코드 예제 디렉터리입니다.

## 파일 목록

### RTL (`rtl/`)

| 파일 | 설명 |
|------|------|
| `weight_buffer.sv` | 4D Weight BRAM 접근 모듈 — 26.5절 |
| `psum_bram.sv` | Partial Sum INT32 BRAM — 26.2절 |
| `multi_channel_ctrl.sv` | Input Channel Loop FSM — 26.3절 |
| `layer_controller.sv` | Output Channel Loop FSM — 26.4, 26.6절 |
| `conv_layer.sv` | 레이어 전체 통합 최상위 모듈 — 26.9절 |

### Testbench (`tb/`)

| 파일 | 설명 |
|------|------|
| `tb_conv_layer.sv` | 4개 시나리오 통합 테스트벤치 — 26.7, 26.8절 |

### Python (`python/`)

| 파일 | 설명 |
|------|------|
| `conv_layer_golden.py` | INT8 Golden Model + HEX 파일 생성기 |

## 사용법

### 1. Python Golden 파일 생성

```bash
cd python
python conv_layer_golden.py --scenario 1 --outdir ../sim_files
python conv_layer_golden.py --scenario 2 --analyze --outdir ../sim_files
```

### 2. Vivado Simulator 실행

```tcl
# Vivado Tcl Console
add_files {rtl/weight_buffer.sv rtl/psum_bram.sv rtl/multi_channel_ctrl.sv rtl/layer_controller.sv rtl/conv_layer.sv}
add_files -fileset sim_1 {tb/tb_conv_layer.sv}
set_property top tb_conv_layer [get_filesets sim_1]
launch_simulation
```

### 3. 비교 검증

```bash
python conv_layer_golden.py --compare sim_output.hex scenario1_golden.hex
```

## 의존성

- Ch23: `conv_core_3x3.sv` (시뮬레이션 시 BFM으로 대체됨)
- Ch18: `sdp_ram.sv`
- numpy, Python 3.8+
