# Ch07. 2D Convolution 손계산 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `python/conv_handcalc_verify.py` | 7.1~7.10 손계산 결과 자동 검증 스크립트 |

## 제공 함수

| 함수 | 설명 |
|------|------|
| `conv2d(input_map, kernel, bias, stride, padding)` | 단일 채널 2D Convolution |
| `conv2d_multichannel(input_vol, kernels, bias, stride, padding)` | Multi-channel Conv (단일 출력 필터) |
| `relu(x)` | ReLU 활성화 |
| `max_pool2d(x, pool, stride)` | 2D Max Pooling |

## 검증 항목

| 함수 | 검증 내용 |
|------|---------|
| `verify_7_1()` | 4×4 입력 Sobel-X Kernel, 모든 출력 = -8 |
| `verify_7_2()` | Padding=1 항등 Kernel → 출력 = 입력 |
| `verify_7_3()` | Stride=1 vs Stride=2 출력 크기 및 관계 |
| `verify_7_5()` | Bias=3 추가 후 출력 변화 |
| `verify_7_6()` | ReLU 음수 클리핑 |
| `verify_7_7()` | 2×2 Max Pooling Stride=2 |
| `verify_7_8_multichannel()` | RGB 3채널 × 2×2 Kernel 채널 합산 |
| `verify_7_8()` | 5×5 통합 손계산 전체 (Conv + Bias + ReLU + MaxPool) |

## 실행 방법

```bash
conda activate cnn_npu
python python/conv_handcalc_verify.py
```

전체 [PASS] 출력이 목표입니다.

## 다른 스크립트에서 임포트

```python
from conv_handcalc_verify import conv2d, relu, max_pool2d, conv2d_multichannel
```

## 의존성

- Python 3.10+
- numpy >= 1.24
