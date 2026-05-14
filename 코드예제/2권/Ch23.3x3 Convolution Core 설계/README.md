# Ch23. 3×3 Convolution Core 설계 — 코드 예제

2권 Chapter 23 대응 코드 예제입니다.
Ch22에서 완성한 line_window_top이 공급하는 3×3 윈도우를 받아
9개 MAC + Adder Tree + Bias + Saturation을 파이프라인으로 처리하는
conv_core_3x3.sv를 구현하고 Python Golden Model로 검증합니다.

---

## 파일 목록

### rtl/
| 파일 | 설명 |
|------|------|
| `conv_core_3x3.sv` | 3×3 Convolution Core — 9-MAC 병렬 곱셈, 4단계 Adder Tree (9→5→3→1), Bias 가산, INT8 Saturation, 5클럭 파이프라인 |

### tb/
| 파일 | 설명 |
|------|------|
| `tb_conv_core.sv` | Self-checking Testbench — `test_in.mem`, `test_weight.mem`, `test_bias.mem`을 읽어 DUT 실행 후 `expect_out.mem`과 자동 비교, Pass/Fail 판정 |

### python/
| 파일 | 설명 |
|------|------|
| `conv_core_golden.py` | Float / Fixed-point / INT8 3단계 Conv Core Golden Model — .mem 테스트 벡터 및 기대 출력 생성, RTL 대비 bit-exact 검증 |

---

## 의존성

- SystemVerilog 시뮬레이터: Vivado Simulator 2022.x 이상
- Python: 3.8 이상, numpy
- Ch22 RTL: `line_buffer.sv`, `window_buffer.sv`, `line_window_top.sv` (통합 시뮬레이션 시 필요)

---

## 빌드 및 실행 방법

### Python Golden Model 실행

```bash
# 기본 테스트 벡터 생성 (5×5 Feature Map, 단일 필터)
python python/conv_core_golden.py --w 5 --h 5 --filters 1 --out .

# MNIST 크기 (28×28, padding=1, 8 filters)
python python/conv_core_golden.py --w 28 --h 28 --pad 1 --filters 8 --out .
```

출력 파일: `test_in.mem`, `test_weight.mem`, `test_bias.mem`, `expect_out.mem`

### Vivado Simulator 실행

```bash
# Ch22 RTL 포함 컴파일 (통합 시뮬레이션)
xvlog --sv \
    ../Ch22.Line\ Buffer와\ Window\ Buffer/rtl/line_buffer.sv \
    ../Ch22.Line\ Buffer와\ Window\ Buffer/rtl/window_buffer.sv \
    ../Ch22.Line\ Buffer와\ Window\ Buffer/rtl/line_window_top.sv \
    rtl/conv_core_3x3.sv tb/tb_conv_core.sv

xelab tb_conv_core -debug typical
xsim tb_conv_core --runall
```

---

## 파이프라인 구조 (5클럭)

```
클럭 1: 9-MAC 병렬 곱셈 (INT8 × INT8 → INT16)
클럭 2: Adder Tree 1단계 (9 → 5)
클럭 3: Adder Tree 2단계 (5 → 3)
클럭 4: Adder Tree 3단계 (3 → 1) + Bias 가산
클럭 5: Saturation (INT32 → INT8) + out_valid 출력
```

win_valid 입력에서 conv_valid 출력까지 정확히 5클럭 지연.

---

## 주요 파라미터 (conv_core_3x3)

| 파라미터 | 기본값 | 설명 |
|---------|-------|------|
| DATA_W | 8 | 입력 픽셀 비트폭 |
| WEIGHT_W | 8 | 가중치 비트폭 |
| BIAS_W | 16 | 바이어스 비트폭 |
| ACC_W | 32 | 누산기 비트폭 |

---

## 관련 챕터

- 이전: Ch22 (Line Buffer와 Window Buffer)
- 현재: Ch23 (3×3 Convolution Core 설계)
- 다음: Ch24 (Padding과 Stride 처리)
