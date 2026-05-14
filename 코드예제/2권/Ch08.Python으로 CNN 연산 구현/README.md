# Ch08. Python으로 CNN 연산 구현 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `python/cnn_numpy_impl.py` | numpy CNN 연산 전체 구현 + Batch 처리 + 전체 분류기 + Test Vector 생성 + .mem 파일 저장 |
| `python/train_mnist_extract_weights.py` | MNIST 학습 및 INT8 Weight 추출 (PyTorch 필요) |

## 주요 함수 목록

| 함수 | 절 | 설명 |
|------|-----|------|
| `conv2d_single_channel` | 8.2 | 단일 채널 2D Convolution |
| `conv2d_multi_channel` | 8.3 | Multi-channel Conv (단일 필터) |
| `conv2d_full` | 8.4 | 완전한 Conv2d (C_out 필터) |
| `add_bias` | 8.5 | Bias 추가 |
| `relu` | 8.6 | ReLU 활성화 |
| `max_pool2d` | 8.7 | Max Pooling 2×2 |
| `mnist_cnn_pipeline_float` | 8.8 | PL 파이프라인 통합 (verbose 지원) |
| `batch_inference_pipeline` | 8.9 | N개 샘플 Batch 추론 |
| `batch_accuracy_check` | 8.9 | Batch 정확도 측정 |
| `softmax` | 8.10 | 수치 안정 Softmax |
| `mnist_full_classifier` | 8.10 | PL+PS 통합 분류기 |
| `generate_all_test_files` | 8.11 | RTL Testbench용 .mem 파일 생성 |
| `int8_array_to_mem` | 8.13 | INT8 배열 → .mem 저장 |
| `int32_array_to_mem` | 8.13 | INT32 배열 → .mem 저장 |
| `mem_to_int8_array` | 8.13 | .mem → INT8 배열 복원 |
| `quantize_weight_int8` | 8.16 | Float32 Weight → INT8 양자화 |

## 실행 방법

### 기본 CNN 연산 및 Test Vector 생성

```bash
conda activate cnn_npu
python python/cnn_numpy_impl.py
```

생성 파일:
- `test_vectors/input_data.mem` — INT8 입력 (28×28)
- `test_vectors/weight.mem` — INT8 Weight (8×1×3×3)
- `test_vectors/bias.mem` — INT32 Bias (8)
- `test_vectors/expected_conv.mem` — 기대 출력 (Conv+Bias, 8×26×26)
- `test_vectors/expected_pool.mem` — 기대 출력 (ReLU+Pool, 8×13×13)

### MNIST 학습 및 Weight 추출

```bash
python python/train_mnist_extract_weights.py
```

생성 파일:
- `trained_weights/conv_weight.mem` — 학습된 INT8 Conv Weight
- `trained_weights/conv_bias.mem` — INT32 Bias
- `trained_weights/fc_weight.npy` — FC Layer float32 Weight
- `trained_weights/scale_info.txt` — 양자화 스케일 정보

## numpy → RTL 대응 관계

| numpy 함수 | RTL 모듈 | 비고 |
|-----------|---------|------|
| `conv2d_single_channel` 내부 `np.sum` | `mac_unit.sv` | INT8×INT8→INT32 |
| `conv2d_multi_channel` C_in 루프 | `conv_core.sv` Accumulator | INT32 누산 |
| `conv2d_full` C_out 루프 | `layer_ctrl.sv` FSM | 필터 인덱스 제어 |
| `add_bias` | `bias_add.sv` | INT32 덧셈 |
| `relu` | `relu.sv` | MSB 검사 |
| `max_pool2d` 내부 `np.max` | `pool_unit.sv` | 비교기 트리 |
| `int8_array_to_mem` | BRAM 초기화 (`$readmemh`) | — |

## Vivado Testbench에서 .mem 로드

```systemverilog
logic [7:0] input_mem [0:783];
initial $readmemh("test_vectors/input_data.mem", input_mem);
```

## 의존성

- Python 3.10
- numpy == 1.26.4
- torch == 2.1.2 (train_mnist_extract_weights.py 실행 시)
- torchvision == 0.16.2
