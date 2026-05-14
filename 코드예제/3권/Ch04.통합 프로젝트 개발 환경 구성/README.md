# Ch04. 통합 프로젝트 개발 환경 구성 — 코드 예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `tb/tb_axi_lite_regmap.sv` | CNN Accelerator AXI4-Lite 레지스터 접근 Behavioral Simulation Testbench |
| `tb/tb_axis_data_path.sv` | AXI4-Stream CNN 데이터 패스 (입력→CNN→출력) Behavioral Simulation |
| `sw/build_project.tcl` | Vivado 통합 프로젝트 빌드 자동화 TCL 스크립트 |

## 빌드 및 실행 방법

### Simulation (tb_axi_lite_regmap.sv)

Vivado Tcl Console에서:
```tcl
# sim_1 파일셋에 tb 파일 추가
add_files -fileset sim_1 ./tb/tb_axi_lite_regmap.sv
set_property top tb_axi_lite_regmap [get_filesets sim_1]

# Behavioral Simulation 실행
launch_simulation -simset sim_1 -mode behavioral
run all
```

**주의**: DUT(`cnn_accelerator_top`)가 Vivado 프로젝트에 포함되어 있어야 합니다.
  2권 CNN Accelerator RTL 소스가 없으면 빈 stub 모듈로 대체하여 인터페이스만 확인할 수 있습니다.

### Simulation (tb_axis_data_path.sv)

동일한 방법으로 `tb_axis_data_path.sv`를 Top 모듈로 설정하고 실행합니다.

### 빌드 스크립트 (build_project.tcl)

```bash
# Vivado batch 모드에서 실행
vivado -mode batch -source build_project.tcl
```

실행 전 준비사항:
1. `ip_repo/cnn_accelerator_v1_0/` 폴더에 패키징된 CNN IP가 있어야 함
2. `constraints/zybo_z7.xdc` 파일이 있어야 함
3. (선택) `bd/create_bd.tcl` Block Design 재생성 스크립트

## 의존성

- Vivado 2022.1
- 2권 CNN Accelerator RTL 소스 (`cnn_accelerator_top.sv` 등)
- Zybo Z7-20 보드 파일 (Digilent 보드 파일 설치 필요)

## 주의사항

- `tb_axi_lite_regmap.sv`의 DUT 포트 이름은 2권 설계의 실제 포트 이름과
  일치해야 합니다. `cnn_accelerator_top.sv` 헤더를 확인하세요.
- `build_project.tcl`은 Block Design이 없으면 최소 버전(PS만 포함)을
  자동 생성합니다. 실제 통합 Block Design은 GUI에서 수동으로 구성하세요.
- Timing Closure 실패(WNS < 0)는 경고로 처리되어 스크립트가 계속 실행됩니다.
  실제 FPGA 동작 전에 반드시 Part 6의 Timing Closure 방법을 적용하세요.
