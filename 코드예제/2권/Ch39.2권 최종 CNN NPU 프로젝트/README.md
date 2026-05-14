# Ch39. 2권 최종 CNN NPU 프로젝트 — 코드 예제

## 파일 목록

### tb/ — SystemVerilog Testbench
| 파일 | 설명 |
|------|------|
| `tb_conv_core_top.sv` | Level 1: Conv Core 단독 Testbench (.mem 파일 로드 + Pass/Fail 자동 판정) |

### sw/ — C Bare-metal 드라이버
| 파일 | 설명 |
|------|------|
| `cnn_driver.h` | AXI4-Lite 레지스터 맵, CnnConfig 구조체, 함수 선언 |
| `cnn_driver.c` | cnn_init / cnn_configure / cnn_start / cnn_wait_done / cnn_print_regs |
| `cnn_inference.c` | Level 3: 전체 추론 파이프라인 (DMA MM2S + CNN + DMA S2MM + FC + Softmax) |

### python/ — Python Golden Model 및 분석 도구
| 파일 | 설명 |
|------|------|
| `level1_verify.py` | Golden Model 생성 + .mem 파일 출력 + RTL 시뮬레이션 결과 비교 |
| `level3_compare.py` | UART 수신 또는 파일 기반 FPGA 출력 vs Golden Model 자동 비교 |
| `level4_perf_report.py` | Vivado Utilization Report 파싱 + 성능 계산 + 최종 보고서 생성 |

## 빌드 및 실행 방법

### Python (Level 1 Golden Model)
```bash
pip install numpy
cd python/
python level1_verify.py
# → sim_files/ 폴더에 .mem 파일 4개 생성
```

### Vivado Simulation (Level 1)
1. Vivado에서 시뮬레이션 프로젝트 생성
2. tb/tb_conv_core_top.sv + RTL 소스 추가
3. Simulation Settings: Working directory = sim_files/
4. Run Behavioral Simulation → `run 10ms`
5. Tcl console에서 Pass/Fail 확인

### Vitis (Level 2/3 보드 실습)
1. Hardware: Implementation 후 Export Hardware (.xsa)
2. New Application → Bare Metal C Project
3. sw/cnn_driver.c, cnn_driver.h, cnn_inference.c 추가
4. BSP: xaxidma, xil_cache 포함 확인
5. Build → Program FPGA → Run

### Python Level 3 비교
```bash
# UART 없이 파일 비교
python level3_compare.py --no-uart

# 실시간 UART 비교 (Windows)
python level3_compare.py --port COM3
```

### Python Level 4 보고서
```bash
python level4_perf_report.py \
  --report path/to/utilization.rpt \
  --clk 6288 \
  --name 홍길동 --id 20240001
```

## 의존성

| 패키지 | 버전 | 용도 |
|--------|------|------|
| numpy | >= 1.21 | Golden Model 연산 |
| pyserial | >= 3.5 | UART 통신 (level3_compare.py) |
| Vivado | 2019.2 이상 | 합성/시뮬레이션 |
| Vitis/SDK | 2019.2 이상 | Bare-metal 빌드 |

## DDR 메모리 맵

| 영역 | 주소 | 크기 |
|------|------|------|
| Input Feature Map | 0x00100000 | 784 B |
| Conv Weight | 0x00200000 | 72 B |
| Conv Bias | 0x00201000 | 32 B |
| Conv Output | 0x00300000 | 1568 B |
| FC Weight | 0x00400000 | 8320 B |
| FC Output | 0x00500000 | 40 B |

## AXI4-Lite 레지스터 맵

Base: 0x43C00000

| Offset | 이름 | 설명 |
|--------|------|------|
| 0x00 | CTRL | bit[0]=START |
| 0x04 | STATUS | bit[0]=BUSY, bit[1]=DONE, bit[2]=ERROR |
| 0x08 | INPUT_ADDR | DDR 입력 주소 |
| 0x0C | WEIGHT_ADDR | DDR 가중치 주소 |
| 0x10 | OUTPUT_ADDR | DDR 출력 주소 |
| 0x14 | SIZE_CFG | [15:8]=H, [7:0]=W |
| 0x18 | FILTER_CFG | [15:8]=CH, [7:0]=FILTERS |
| 0x1C | DEBUG_CNT | 내부 클럭 카운터 |
