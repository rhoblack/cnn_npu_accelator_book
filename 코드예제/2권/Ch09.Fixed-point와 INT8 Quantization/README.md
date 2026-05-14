# Ch09. Fixed-point와 INT8 Quantization — 코드 예제

## 파일 목록

| 파일 | 절 | 설명 |
|------|-----|------|
| `python/quantization.py` | 9.4~9.11 | Scale Factor, 양자화, 역양자화, Symmetric/Asymmetric 비교, 오차 분석 |
| `python/per_channel_quantization.py` | 9.11 | Per-tensor vs Per-channel Quantization 비교, 채널별 오차 분석, RTL 의사코드 |
| `python/saturation_rtl.py` | 9.12 | RTL Saturation 방식 A/B 검증, Rounding 방식 비교, 누적 편향 분석 |
| `python/qformat_utils.py` | 9.3, 9.11 | Q-format 비트 해석, Fixed-point 비트폭 계산, SNR 이론값, 정밀도 손실 분석 |

## 실행 방법

```bash
conda activate cnn_npu
cd "코드예제\2권\Ch09.Fixed-point와 INT8 Quantization\python"

python quantization.py
python per_channel_quantization.py
python saturation_rtl.py
python qformat_utils.py
```

## 의존성

- Python 3.10
- numpy == 1.26.4
- Ch05의 `fixed_point_utils.py` (없으면 내장 폴백 함수 사용)

## 각 파일 주요 함수

### quantization.py

| 함수 | 설명 |
|------|------|
| `compute_scale_symmetric(data, bit_width)` | Symmetric Scale Factor 계산 |
| `compute_scale_asymmetric(data, bit_width)` | Asymmetric Scale Factor + Zero Point |
| `quantize_symmetric(x, scale, bit_width)` | Symmetric INT8 양자화 |
| `quantize_asymmetric(x, scale, zp, bit_width)` | Asymmetric INT8 양자화 |
| `dequantize_symmetric(q, scale)` | Symmetric 역양자화 |
| `dequantize_asymmetric(q, scale, zp)` | Asymmetric 역양자화 |
| `analyze_quantization_error(n_samples, seed, bit_width)` | 양자화 오차 SNR 통계 |
| `compare_symmetric_asymmetric()` | 두 방식 오차 비교 |
| `uint8_to_int8_camera(pixel, zero_point)` | 카메라 uint8 → INT8 변환 |

### per_channel_quantization.py

| 함수 | 설명 |
|------|------|
| `quantize_per_tensor(weights, bit_width)` | Per-tensor 양자화 |
| `quantize_per_channel(weights, bit_width)` | Per-channel 양자화 |
| `print_comparison_report(weights)` | 두 방식 오차 비교 리포트 |
| `simulate_rtl_per_channel_requantize(acc, scale_in, scales_w, shift)` | Per-channel RTL 의사코드 |

### saturation_rtl.py

| 함수 | 설명 |
|------|------|
| `saturate_method_a(val, lo, hi)` | Saturation 방식 A (비교 후 MUX) |
| `saturate_method_b(val)` | Saturation 방식 B (부호 비트 검사) |
| `verify_saturation_methods(n_random, seed)` | 두 방식 동작 동일성 검증 |
| `requantize_int32_to_int8(acc, shift, method)` | INT32→INT8 Re-quantization |
| `analyze_accumulated_rounding_bias()` | Rounding 방식별 누적 편향 |

### qformat_utils.py

| 함수 | 설명 |
|------|------|
| `qformat_to_float(int_val, frac_bits)` | Q-format 정수 → 실수 |
| `float_to_qformat(val, int_bits, frac_bits)` | 실수 → Q-format 정수 |
| `qformat_range(int_bits, frac_bits)` | Qm.n 표현 범위 계산 |
| `print_qformat_bit_weights(int_bits, frac_bits)` | 비트별 가중치 출력 |
| `print_bitwidth_analysis()` | CNN INT8 MAC 비트폭 분석 |
| `theoretical_snr_db(n_bits)` | 이론적 SNR 계산 |
| `analyze_precision_loss()` | 세 가지 정밀도 손실 원인 정량화 |

## 교재 연결

- **9.3절**: Q-format 비트 해석 → `qformat_utils.py`의 `print_qformat_bit_weights()`
- **9.11절**: Per-tensor vs Per-channel → `per_channel_quantization.py`의 `print_comparison_report()`
- **9.12절**: RTL Saturation 패턴 → `saturation_rtl.py`의 `verify_saturation_methods()`
- **실습 9-2**: Per-tensor vs Per-channel 오차 비교 → `per_channel_quantization.py` 전체
- **실습 9-3**: RTL Saturation 검증 → `saturation_rtl.py` 전체

## 다음 챕터 연결

Ch10에서는 이 파일들에서 구현한 INT8 × INT8 곱셈 결과가 INT32 Accumulator에 누산될 때의 정확한 비트폭을 계산하고, RTL 설계 사양서로 변환한다.
