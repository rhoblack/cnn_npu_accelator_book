# Ch24. Padding과 Stride 처리 — 코드 예제

2권 Chapter 24 대응 코드 예제입니다.
Ch23의 conv_core_3x3에 Zero Padding과 Stride 제어를 추가하여
Same Convolution(출력 크기 = 입력 크기)과 Stride 2 (출력 크기 절반)를
지원하는 conv_padded.sv를 구현하고 Python Golden Model로 검증합니다.

---

## 파일 목록

### rtl/
| 파일 | 설명 |
|------|------|
| `padding_ctrl.sv` | Zero Padding 제어 모듈 — 입력 픽셀 좌표 (row, col) 기반 Border 마스킹, same/valid 모드 파라미터 선택 |
| `stride_ctrl.sv` | Stride 제어 모듈 — Stride=1/2 선택, generate 블록으로 분기, stride=2 시 홀수 출력 좌표 억제 |
| `conv_padded.sv` | conv_core_3x3 + padding_ctrl + stride_ctrl 통합 최상위 모듈 |

### tb/
| 파일 | 설명 |
|------|------|
| `tb_padding_stride.sv` | Self-checking Testbench — TC-01~TC-08 (8개 코너 케이스) 순차 실행, padding_stride_golden.py 기대값과 자동 비교, Pass/Fail 판정 |

### python/
| 파일 | 설명 |
|------|------|
| `padding_stride_golden.py` | Padding + Stride Golden Model — INT8 Quantization 포함, 8개 테스트 케이스(Valid/Same × Stride1/2 × 정상/경계) 기대 출력 생성 |

---

## 의존성

- SystemVerilog 시뮬레이터: Vivado Simulator 2022.x 이상
- Python: 3.8 이상, numpy
- Ch22 RTL: `line_buffer.sv`, `window_buffer.sv`, `line_window_top.sv`
- Ch23 RTL: `conv_core_3x3.sv`

---

## 빌드 및 실행 방법

### Python Golden Model 실행

```bash
# 모든 테스트 케이스 실행
python python/padding_stride_golden.py --all --out .

# 특정 케이스만 실행 (e.g., TC-03: same padding + stride 2)
python python/padding_stride_golden.py --tc 3 --out .
```

출력 파일: `tcNN_input.mem`, `tcNN_weight.mem`, `tcNN_expect.mem` (NN = 01~08)

### Vivado Simulator 실행

```bash
xvlog --sv \
    ../Ch22.Line\ Buffer와\ Window\ Buffer/rtl/line_buffer.sv \
    ../Ch22.Line\ Buffer와\ Window\ Buffer/rtl/window_buffer.sv \
    ../Ch22.Line\ Buffer와\ Window\ Buffer/rtl/line_window_top.sv \
    ../Ch23.3x3\ Convolution\ Core\ 설계/rtl/conv_core_3x3.sv \
    rtl/padding_ctrl.sv rtl/stride_ctrl.sv rtl/conv_padded.sv \
    tb/tb_padding_stride.sv

xelab tb_padding_stride -debug typical
xsim tb_padding_stride --runall
```

---

## 출력 크기 계산 공식

| 모드 | 공식 |
|------|------|
| Valid (PAD=0), Stride=1 | (N - K + 1) |
| Same (PAD=1), Stride=1 | N |
| Valid (PAD=0), Stride=2 | floor((N - K) / 2) + 1 |
| Same (PAD=1), Stride=2 | ceil(N / 2) |

MNIST 예제 (N=28, K=3): Same+Stride1 → 28×28, Same+Stride2 → 14×14

---

## 주요 파라미터 (conv_padded)

| 파라미터 | 기본값 | 설명 |
|---------|-------|------|
| DATA_W | 8 | 입력 비트폭 |
| IMG_W | 28 | Feature Map 열 수 |
| IMG_H | 28 | Feature Map 행 수 |
| PAD | 1 | 0 = valid, 1 = same |
| STRIDE | 1 | 1 또는 2 |

---

## 관련 챕터

- 이전: Ch23 (3×3 Convolution Core 설계)
- 현재: Ch24 (Padding과 Stride 처리)
- 다음: Ch25 (ReLU와 Max Pooling 설계)
