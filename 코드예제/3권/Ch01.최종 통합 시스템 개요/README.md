# Ch01. 최종 통합 시스템 개요 — 코드 예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `python/mnist_conv_model.py` | MNIST 단일 Conv Layer 모델 정의, 학습, INT8 Quantization, 가중치 저장 |
| `sw/system_overview_check.c` | 통합 시스템 초기화 순서 및 레지스터 맵 참조 코드 |

## 빌드 및 실행 방법

### Python (mnist_conv_model.py)

```
cd python
pip install tensorflow numpy
python mnist_conv_model.py
```

출력 파일 (weights/ 폴더 생성):
- `conv_weights_int8.npy`
- `conv_bias_int32.npy`
- `dense_weights_int8.npy`
- `dense_bias_int32.npy`
- `quant_params.json`
- `mnist_weights.h` (Vitis include용 C 헤더)

TensorFlow 미설치 환경에서는 더미 가중치를 생성합니다.
실제 FPGA 실습 전에 TensorFlow로 학습된 가중치를 사용하세요.

### C (system_overview_check.c)

Xilinx Vitis IDE에서 새 Application Project 생성 후:
1. BSP에 `xil_io`, `xil_cache`, `sleep` 라이브러리 포함 확인
2. `xparameters.h`에서 CNN Accelerator 베이스 주소 확인
3. 필요 시 `CNN_ACCEL_BASEADDR` 등 주소 상수를 실제 값으로 수정

이 코드는 하드웨어 참조 코드로, 실제 IP가 없어도 초기화 순서를 이해할 수 있습니다.

## 의존성

- Python: tensorflow>=2.10, numpy>=1.21
- C: Xilinx Vitis 2022.1, Zynq-7020 BSP

## 주의사항

- `system_overview_check.c`의 주소 상수는 예시 값입니다.
  실제 Vivado Block Design에서 자동 생성된 `xparameters.h`의 값을 사용하세요.
- 3권 Ch.05에서 최종 메모리 맵이 확정되면 주소 상수를 업데이트하세요.
