# Ch40. 3권 통합을 위한 인터페이스 정리와 IP Packaging — 코드 예제

## 파일 목록

### rtl/ — SystemVerilog RTL
| 파일 | 설명 |
|------|------|
| `cnn_accel_pkg.sv` | 공통 파라미터 패키지 (IMG 크기, 레지스터 오프셋, FSM 상태) |
| `cnn_accel_top_wrapper.sv` | IP 최상위 래퍼 (AXI4-Lite Slave + AXI4-Stream Master/Slave) |

### python/ — Python 도구
| 파일 | 설명 |
|------|------|
| `export_weights.py` | PyTorch 모델 → INT8 Weight 추출 → .mem/.bin 파일 생성 |

### tb/ — Testbench
| 파일 | 설명 |
|------|------|
| `tb_ip_interface_check.sv` | AXI4-Lite 레지스터 R/W + AXI4-Stream 핸드쉐이크 검증 |

## 빌드 및 실행 방법

### Python Weight 추출
```bash
pip install numpy torch
cd python/
# 더미 weight (테스트용)
python export_weights.py --dummy
# 실제 학습 모델
python export_weights.py --model mnist_cnn.pth
# 출력: exported_weights/weight.mem, bias.mem, fc_weight.mem, weight_scale.h
```

### Vivado IP Packager
1. Tools > Create and Package New IP
2. "Package your current project" 선택
3. Ports and Interfaces 탭: S_AXI, S_AXIS_INPUT, M_AXIS_OUTPUT 인터페이스 선언
4. Addressing and Memory: S_AXI, Range=64
5. Review and Package > Package IP

### Vivado Testbench
1. RTL Sources: cnn_accel_top_wrapper.sv + conv_core_top.sv
2. Simulation Sources: tb/tb_ip_interface_check.sv
3. Run Behavioral Simulation > run 10us

## IP 인터페이스 요약

| 인터페이스 | 타입 | 모드 | 설명 |
|-----------|------|------|------|
| S_AXI | AXI4-Lite | Slave | 레지스터 제어 (Base: 0x43C00000) |
| S_AXIS_INPUT | AXI4-Stream | Slave | 입력 Feature Map 수신 (DMA MM2S에서) |
| M_AXIS_OUTPUT | AXI4-Stream | Master | 출력 Feature Map 송신 (DMA S2MM으로) |
| ACLK | Clock | - | 100MHz |
| ARESETN | Reset | - | Active-low |

## 3권 재사용 방법

3권 프로젝트에서 이 IP를 재사용할 때:
1. IP Catalog에서 `cnn_accelerator` IP 추가
2. Block Design에서 S_AXIS_INPUT을 Video Pipeline Resize 출력에 연결
3. 레지스터 맵은 2권과 동일하게 사용 (변경 없음)
4. 추가 필요: Video CLK → CNN CLK 도메인 경계에 FIFO 삽입
