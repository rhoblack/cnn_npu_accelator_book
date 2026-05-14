# Ch25. ReLU와 Max Pooling 설계 — 코드 예제

2권 Chapter 25 대응 코드 예제입니다.
Ch24에서 완성한 conv_padded의 출력을 받아 ReLU Activation(Leaky ReLU 포함)과
2×2 Max Pooling을 수행하는 activation_pool_top.sv를 구현하고
Python Golden Model과 비트 단위 일치를 확인합니다.

---

## 파일 목록

### rtl/
| 파일 | 설명 |
|------|------|
| `relu.sv` | ReLU / Leaky ReLU 겸용 모듈 — LEAKY 파라미터, shift right 3 근사(α≈0.125), INT8 signed Saturation |
| `max_pool_2x2.sv` | 2×2 Max Pooling — Line Buffer 1개 + 2×2 Window 레지스터, 4-Comparator 트리(1클럭), pool_valid 생성 |
| `activation_pool_top.sv` | relu.sv + max_pool_2x2.sv 통합 모듈 — conv_padded 출력과 직결, 3클럭 추가 지연 |

### tb/
| 파일 | 설명 |
|------|------|
| `tb_activation_pool.sv` | Self-checking Testbench — ReLU/Leaky ReLU/MaxPool 각각 및 통합 순차 검증, Python 기대값과 자동 비교 |

### python/
| 파일 | 설명 |
|------|------|
| `activation_pool_golden.py` | Activation + Pooling Golden Model — ReLU, Leaky ReLU(shift-right-3 근사), 2×2 MaxPool, INT8 Saturation 포함, .mem 기대 출력 생성 |

---

## 의존성

- SystemVerilog 시뮬레이터: Vivado Simulator 2022.x 이상
- Python: 3.8 이상, numpy
- Ch22 RTL: `line_buffer.sv`, `window_buffer.sv`, `line_window_top.sv`
- Ch23 RTL: `conv_core_3x3.sv`
- Ch24 RTL: `padding_ctrl.sv`, `stride_ctrl.sv`, `conv_padded.sv`

---

## 빌드 및 실행 방법

### Python Golden Model 실행

```bash
# 모든 테스트 케이스 실행 (ReLU/Leaky/Pool/통합)
python python/activation_pool_golden.py --all --out .

# ReLU만 검증
python python/activation_pool_golden.py --mode relu --out .

# Max Pooling만 검증
python python/activation_pool_golden.py --mode pool --out .
```

출력 파일: `relu_expect.mem`, `leaky_expect.mem`, `pool_expect.mem`, `combined_expect.mem`

### Vivado Simulator 실행

```bash
xvlog --sv \
    ../Ch22.Line\ Buffer와\ Window\ Buffer/rtl/line_buffer.sv \
    ../Ch22.Line\ Buffer와\ Window\ Buffer/rtl/window_buffer.sv \
    ../Ch22.Line\ Buffer와\ Window\ Buffer/rtl/line_window_top.sv \
    ../Ch23.3x3\ Convolution\ Core\ 설계/rtl/conv_core_3x3.sv \
    ../Ch24.Padding과\ Stride\ 처리/rtl/padding_ctrl.sv \
    ../Ch24.Padding과\ Stride\ 처리/rtl/stride_ctrl.sv \
    ../Ch24.Padding과\ Stride\ 처리/rtl/conv_padded.sv \
    rtl/relu.sv rtl/max_pool_2x2.sv rtl/activation_pool_top.sv \
    tb/tb_activation_pool.sv

xelab tb_activation_pool -debug typical
xsim tb_activation_pool --runall
```

---

## 파이프라인 지연 (activation_pool_top)

```
conv_padded 출력 (conv_valid)
  → +1클럭: ReLU / Saturation
  → +1클럭: Max Pooling Line Buffer 입력
  → +1클럭: 2×2 비교 완료, pool_valid 출력
총 추가 지연: 3클럭 (conv_padded 5클럭 + 3클럭 = 8클럭)
```

---

## 주요 파라미터

### relu.sv
| 파라미터 | 기본값 | 설명 |
|---------|-------|------|
| DATA_W | 8 | 입출력 비트폭 |
| LEAKY | 0 | 0 = ReLU, 1 = Leaky ReLU (shift-right-3 근사) |

### max_pool_2x2.sv
| 파라미터 | 기본값 | 설명 |
|---------|-------|------|
| DATA_W | 8 | 입출력 비트폭 |
| IMG_W | 28 | 입력 Feature Map 열 수 |

---

## 관련 챕터

- 이전: Ch24 (Padding과 Stride 처리)
- 현재: Ch25 (ReLU와 Max Pooling 설계)
- 다음: Ch26 (Multi-channel과 Multiple Filter)
