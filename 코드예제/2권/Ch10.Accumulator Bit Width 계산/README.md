# Ch10. Accumulator Bit Width 계산 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `python/overflow_demo.py` | INT8×INT8 오버플로우 데모 — INT16/INT32 정상 결과와 비교, 비트폭 공식 검증 |
| `python/acc_bitwidth_calc.py` | 비트폭 분석 종합 — Overflow 실험, Re-quant SHIFT 계산, RTL 사양서 자동 생성 |
| `python/kernel_bitwidth_table.py` | Kernel 크기×C_in 조합별 필요 bit width 계산표, DSP48E1 여유도 분석 |
| `python/truncation_vs_rounding.py` | Truncation vs Round-half-up 오차 비교, 누적 편향 시뮬레이션, 히스토그램(선택) |
| `rtl/truncation_vs_rounding.sv` | Truncation/Round-half-up 비교 RTL 모듈 + Testbench |

## 실행 방법

```bash
conda activate cnn_npu

# INT8 곱셈 오버플로우 데모
python python/overflow_demo.py

# 비트폭 종합 분석 + RTL 사양서 생성
python python/acc_bitwidth_calc.py

# Kernel 크기별 계산표
python python/kernel_bitwidth_table.py

# Truncation vs Round-half-up 오차 비교
python python/truncation_vs_rounding.py

# 히스토그램 포함 (matplotlib 필요)
python python/truncation_vs_rounding.py --plot
```

## 생성 파일

- `../rtl_spec_part2.txt` — RTL 설계 사양서 (Part 3~5 설계의 기준)
- `rounding_error_histogram.png` — 오차 분포 히스토그램 (`--plot` 옵션 시)

## 핵심 출력 (acc_bitwidth_calc.py)

- INT8×INT8 비트폭: 16bit
- 3×3 누산 최악값: 147,456 (19bit)
- INT32 Accumulator 여유도: 14,566배
- Re-quantization SHIFT: 14
- Rounding 방식: Round-half-up — 편향 없음

## DSP48E1 요약

| 포트 | 비트폭 | CNN 사용 |
|------|--------|---------|
| A | 30bit | 입력 픽셀 INT8 → A[7:0] |
| B | 18bit | Weight INT8 → B[7:0] |
| C | 48bit | Bias INT32 → C[31:0] |
| P | 48bit | 결과 INT32 → P[31:0] |

## kernel_bitwidth_table.py 핵심 결론

- 모든 현실적 INT8 CNN 모델에서 INT32 Accumulator는 충분하다.
- INT32 Overflow 조건: K²×C_in > 131,071 (현실에서 발생하지 않음)
- DSP48E1 P Register(48bit)는 INT32보다 16비트 여유가 더 있다.

## 의존성

- Python 3.10
- numpy == 1.26.4
- matplotlib >= 3.7 (히스토그램 선택 사항)
