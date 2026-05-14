# Ch22. Line Buffer와 Window Buffer — 코드 예제

2권 Chapter 22 대응 코드 예제입니다.
AXI4-Stream으로 입력되는 래스터 스캔 픽셀 스트림에서 3×3 슬라이딩 윈도우를 추출하는
Line Buffer + Window Buffer 구조를 SystemVerilog로 구현합니다.

---

## 파일 목록

### rtl/
| 파일 | 설명 |
|------|------|
| `line_buffer.sv` | Shift Register / BRAM Circular Buffer 겸용 Line Buffer (USE_BRAM 파라미터로 선택) |
| `window_buffer.sv` | 3행 × 3열 시프트 레지스터 + Zero Padding 마스킹 + win_valid 생성 |
| `line_window_top.sv` | line_buffer × 2 + window_buffer 통합 최상위 모듈 |

### tb/
| 파일 | 설명 |
|------|------|
| `tb_line_window.sv` | Self-checking Testbench — Python 생성 .mem 파일과 RTL 출력 자동 비교, Pass/Fail 판정 |

### python/
| 파일 | 설명 |
|------|------|
| `window_gen_golden.py` | 3×3 슬라이딩 윈도우 Golden Model — 입력 .mem 및 기대 출력 .mem 생성, 4가지 테스트 케이스 지원 |

---

## 의존성

- SystemVerilog 시뮬레이터: Vivado Simulator 2022.x 이상 (xvlog/xelab/xsim)
- Python: 3.8 이상, numpy

---

## 빌드 및 실행 방법

### Python Golden Model 실행

```bash
# TC1: 5×5 Feature Map, no padding
python python/window_gen_golden.py --w 5 --h 5 --pad 0 --out .

# TC2: 28×28 Feature Map, padding=1 (MNIST 크기)
python python/window_gen_golden.py --w 28 --h 28 --pad 1 --out .

# 모든 테스트 케이스 일괄 실행
python python/window_gen_golden.py --all-tc --out .
```

출력 파일: `tcN_input.mem`, `tcN_expect.mem`

### Vivado Simulator 실행

```bash
# 컴파일
xvlog --sv rtl/line_buffer.sv rtl/window_buffer.sv rtl/line_window_top.sv tb/tb_line_window.sv

# 정교화
xelab tb_line_window -debug typical

# 시뮬레이션 실행
xsim tb_line_window --runall
```

콘솔에 `[PASS]` 또는 `[FAIL]` 메시지가 출력됩니다.

---

## 주요 파라미터 (line_window_top)

| 파라미터 | 기본값 | 설명 |
|---------|-------|------|
| DATA_W | 8 | 픽셀 비트폭 (INT8) |
| IMG_W | 28 | Feature Map 열 수 |
| IMG_H | 28 | Feature Map 행 수 |
| PAD | 1 | 0 = valid mode, 1 = same mode (zero padding) |
| USE_BRAM | 0 | 0 = Shift Register 기반, 1 = BRAM Circular Buffer |

---

## 관련 챕터

- 이전: Ch21 (Part 4 중간 통합 검증 마일스톤)
- 현재: Ch22 (Line Buffer와 Window Buffer)
- 다음: Ch23 (3×3 Convolution Core 설계)
