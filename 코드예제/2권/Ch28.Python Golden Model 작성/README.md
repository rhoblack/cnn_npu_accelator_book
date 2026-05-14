# Ch28. Python Golden Model 작성 — Float 및 Fixed-point

## 파일 목록

| 경로 | 설명 |
|------|------|
| `python/float_model.py` | Floating-point CNN Golden Model (float32) |
| `python/int8_model.py` | INT8 RTL-exact CNN Golden Model |
| `python/gen_test_vectors.py` | 테스트 벡터 파일 생성 스크립트 |
| `python/validate_golden_model.py` | Golden Model 자체 검증 스크립트 |

## 실행 방법

```bash
cd python

# 1. INT8 모델 동작 확인
python int8_model.py

# 2. Float 모델 동작 확인
python float_model.py

# 3. 테스트 벡터 파일 생성 (./test_vectors/ 디렉토리에 저장)
python gen_test_vectors.py

# 4. Golden Model 자체 검증
python validate_golden_model.py
```

## 의존성

- Python 3.8 이상
- numpy >= 1.21

```bash
pip install numpy
```

PyTorch는 선택 사항 (검증 비교 시 사용):
```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
```

## 생성 파일 구조

`gen_test_vectors.py` 실행 시 다음 구조로 파일이 생성된다.

```
test_vectors/
    tc_0000/
        input_fmap.mem      INT8 입력 Feature Map (784줄 = 1×28×28)
        weight_ch0.mem      INT8 Weight 채널 0 (9줄 = 1×3×3)
        ...
        weight_ch7.mem      INT8 Weight 채널 7
        bias.mem            INT32 Bias (8줄)
        expected_conv.mem   INT32 Conv 출력 기대값 (6272줄 = 8×28×28)
        expected_relu.mem   INT8 ReLU 출력 기대값 (6272줄)
        expected_pool.mem   INT8 MaxPool 출력 기대값 (1568줄 = 8×14×14)
        config.txt          파라미터 메타 정보
    tc_0001/
        ...
```

## SystemVerilog에서 사용 방법

```systemverilog
// Testbench에서 기대값 파일 로드
logic [7:0] expected_relu [0:6271];
initial $readmemh("expected_relu.mem", expected_relu);

// RTL 출력과 비교
if (dut_output !== expected_relu[pixel_idx]) begin
    $display("FAIL: pixel[%0d] RTL=%02X Expected=%02X",
             pixel_idx, dut_output, expected_relu[pixel_idx]);
end
```

## 파라미터 설명

| 파라미터 | 기본값 | 설명 |
|---------|--------|------|
| shift_bits | 7 | Re-quantization 시프트 비트 수 (Scale = 1/128) |
| padding | 1 | Zero Padding 크기 |
| stride | 1 | Convolution 스트라이드 |
| n_filters | 8 | 출력 채널 수 |

## 오차 허용 기준

- Conv 누산 (INT32): bit-exact (오차 = 0)
- ReLU/Pooling: bit-exact (오차 = 0)
- Re-quantization (INT32→INT8): ±1 LSB 허용
