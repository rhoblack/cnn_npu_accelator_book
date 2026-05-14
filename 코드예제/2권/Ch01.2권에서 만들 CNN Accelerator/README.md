# Ch01. 2권에서 만들 CNN Accelerator — 코드 예제

## 파일 목록

### python/

| 파일 | 용도 |
|------|------|
| `train_mnist_cnn.py` | PyTorch MNIST CNN 학습 스크립트 |
| `quantize_weights.py` | Float32 Weight → INT8 Quantization |
| `generate_weight_files.py` | .mem / .h 파일 자동 생성 |

### rtl/

Ch01은 RTL 코드가 없습니다. RTL 설계는 Ch16(MAC Unit)부터 시작합니다.

### tb/

Ch01은 Testbench가 없습니다.

### sw/

Ch01 전용 Bare-metal C 코드는 없습니다. C 헤더 파일(`cnn_weights.h`)은
`generate_weight_files.py`로 자동 생성됩니다.

---

## 실행 순서

### 사전 요구사항

```
Python 3.9+
PyTorch 2.0+
torchvision
numpy
matplotlib (선택)
```

설치:
```
pip install torch torchvision numpy matplotlib
```

### Step 1: MNIST CNN 학습

```
cd python/
python train_mnist_cnn.py
```

출력: `mnist_cnn.pth` (학습된 모델)
소요 시간: CPU 기준 약 5~10분

### Step 2: INT8 Weight 변환

```
python quantize_weights.py
```

출력:
- `conv_weight_int8.npy`
- `conv_bias_int32.npy`
- `fc_weight_int8.npy`
- `fc_bias_int32.npy`
- `quant_params.npy`

### Step 3: RTL/C 파일 생성

```
python generate_weight_files.py
```

출력:
- `weight_conv.mem` (Vivado $readmemh 용)
- `bias_conv.mem`
- `weight_fc.mem`
- `bias_fc.mem`
- `cnn_weights.h` (Bare-metal C 내장용)

---

## Vivado Simulator에서 .mem 파일 사용법

```systemverilog
// Testbench 초기화 블록에서:
logic [7:0] weight_buf [0:71];  // 8 filters x 1ch x 9 = 72 bytes

initial begin
    $readmemh("weight_conv.mem", weight_buf);
    // 이후 weight_buf[0] ~ weight_buf[71] 사용 가능
end
```

---

## 기대 정확도

| 단계 | 정확도 |
|------|--------|
| Float32 모델 (MNIST test) | >= 99% |
| INT8 모델 (MNIST test) | >= 98% |
| 정확도 손실 | <= 1% |
