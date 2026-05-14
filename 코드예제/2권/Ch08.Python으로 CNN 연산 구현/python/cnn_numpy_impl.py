"""
cnn_numpy_impl.py
CNN NPU 가속기 교재 — 2권 Ch08. Python으로 CNN 연산 구현

numpy 기반 CNN 연산 전체 구현
- Single-channel / Multi-channel / Multiple Filter Convolution
- Bias Add, ReLU, Max Pooling
- Test Vector 생성
- .mem 파일 저장 (INT8, INT32)
- MNIST 추론 파이프라인 (float 버전)

실행: python cnn_numpy_impl.py
"""

import numpy as np
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__),
    '..', '..', 'Ch05.Python 개발 환경 설정', 'python'))
try:
    from fixed_point_utils import rtl_round, saturate_array
except ImportError:
    def rtl_round(x): return int(np.floor(x + 0.5))
    def saturate_array(arr, bit_width=8, signed=True):
        lo = -(1<<(bit_width-1)) if signed else 0
        hi =  (1<<(bit_width-1))-1 if signed else (1<<bit_width)-1
        return np.clip(arr, lo, hi)


# ──────────────────────────────────────────────────────────────────────────────
# 8.2  Single-channel Convolution
# ──────────────────────────────────────────────────────────────────────────────

def conv2d_single_channel(input_2d: np.ndarray,
                           kernel_2d: np.ndarray,
                           bias: float = 0.0,
                           stride: int = 1,
                           padding: int = 0) -> np.ndarray:
    """
    단일 채널 2D Convolution (float 정밀도).

    Parameters
    ----------
    input_2d  : (H_in, W_in)
    kernel_2d : (K_h, K_w)
    bias      : float
    stride    : int
    padding   : int

    Returns
    -------
    np.ndarray  (H_out, W_out), dtype=float64
    """
    H_in, W_in = input_2d.shape
    K_h,  K_w  = kernel_2d.shape
    inp = np.pad(input_2d, padding, mode='constant', constant_values=0
                 ).astype(np.float64) if padding > 0 else input_2d.astype(np.float64)
    H_out = (H_in + 2*padding - K_h) // stride + 1
    W_out = (W_in + 2*padding - K_w) // stride + 1
    out   = np.zeros((H_out, W_out), dtype=np.float64)
    for h in range(H_out):
        for w in range(W_out):
            out[h, w] = np.sum(
                inp[h*stride : h*stride+K_h,
                    w*stride : w*stride+K_w] * kernel_2d
            ) + bias
    return out


# ──────────────────────────────────────────────────────────────────────────────
# 8.3  Multi-channel Convolution
# ──────────────────────────────────────────────────────────────────────────────

def conv2d_multi_channel(input_map: np.ndarray,
                          weight_3d: np.ndarray,
                          bias: float = 0.0,
                          stride: int = 1,
                          padding: int = 0) -> np.ndarray:
    """
    Multi-channel 2D Convolution (단일 필터).

    Parameters
    ----------
    input_map : (C_in, H_in, W_in)
    weight_3d : (C_in, K_h, K_w)
    bias      : float
    stride    : int
    padding   : int

    Returns
    -------
    np.ndarray  (H_out, W_out), dtype=float64
    """
    C_in = input_map.shape[0]
    H_in, W_in = input_map.shape[1], input_map.shape[2]
    K_h, K_w   = weight_3d.shape[1], weight_3d.shape[2]
    H_out = (H_in + 2*padding - K_h) // stride + 1
    W_out = (W_in + 2*padding - K_w) // stride + 1
    out   = np.zeros((H_out, W_out), dtype=np.float64)
    for c in range(C_in):
        out += conv2d_single_channel(input_map[c], weight_3d[c],
                                      bias=0.0, stride=stride, padding=padding)
    return out + bias


# ──────────────────────────────────────────────────────────────────────────────
# 8.4  Multiple Filter Convolution (완전한 Conv2d)
# ──────────────────────────────────────────────────────────────────────────────

def conv2d_full(input_map: np.ndarray,
                weight_4d: np.ndarray,
                bias_1d:   np.ndarray,
                stride:    int = 1,
                padding:   int = 0) -> np.ndarray:
    """
    완전한 2D Convolution (Multi-channel + Multiple Filter).

    Parameters
    ----------
    input_map : (C_in, H_in, W_in)
    weight_4d : (C_out, C_in, K_h, K_w)
    bias_1d   : (C_out,)
    stride    : int
    padding   : int

    Returns
    -------
    np.ndarray  (C_out, H_out, W_out), dtype=float64
    """
    C_out = weight_4d.shape[0]
    C_in, H_in, W_in = input_map.shape
    K_h, K_w = weight_4d.shape[2], weight_4d.shape[3]
    H_out = (H_in + 2*padding - K_h) // stride + 1
    W_out = (W_in + 2*padding - K_w) // stride + 1
    out = np.zeros((C_out, H_out, W_out), dtype=np.float64)
    for c_out in range(C_out):
        out[c_out] = conv2d_multi_channel(
            input_map, weight_4d[c_out],
            bias=float(bias_1d[c_out]),
            stride=stride, padding=padding
        )
    return out


# ──────────────────────────────────────────────────────────────────────────────
# 8.5~8.7  Bias Add, ReLU, Max Pooling
# ──────────────────────────────────────────────────────────────────────────────

def add_bias(feature_map: np.ndarray, bias_1d: np.ndarray) -> np.ndarray:
    """(C_out, H, W) + (C_out,) → (C_out, H, W)"""
    return feature_map + bias_1d[:, np.newaxis, np.newaxis]


def relu(x: np.ndarray) -> np.ndarray:
    """ReLU: max(0, x)"""
    return np.maximum(0, x)


def max_pool2d(x: np.ndarray, pool_size: int = 2,
               stride: int = 2) -> np.ndarray:
    """
    2D Max Pooling.
    x : (C, H, W)
    반환: (C, H_out, W_out)
    """
    C, H, W = x.shape
    H_out = (H - pool_size) // stride + 1
    W_out = (W - pool_size) // stride + 1
    out = np.zeros((C, H_out, W_out), dtype=x.dtype)
    for c in range(C):
        for i in range(H_out):
            for j in range(W_out):
                hs, ws = i*stride, j*stride
                out[c, i, j] = np.max(x[c, hs:hs+pool_size, ws:ws+pool_size])
    return out


# ──────────────────────────────────────────────────────────────────────────────
# 8.8  Test Vector 생성
# ──────────────────────────────────────────────────────────────────────────────

def generate_test_vector(seed: int = 42, n_samples: int = 1,
                          input_shape: tuple = (1, 28, 28)) -> np.ndarray:
    """
    랜덤 INT8 테스트 벡터 생성.

    Parameters
    ----------
    seed         : int     랜덤 시드 (재현성)
    n_samples    : int     샘플 수
    input_shape  : tuple   (C, H, W)

    Returns
    -------
    np.ndarray  (N, C, H, W), dtype=int8
    """
    rng = np.random.default_rng(seed)
    # -128 ~ 127 균일 분포
    data = rng.integers(-128, 128, size=(n_samples,) + input_shape, dtype=np.int8)
    return data


def generate_weight_bias(seed: int = 0,
                          c_out: int = 8, c_in: int = 1,
                          k: int = 3) -> tuple:
    """
    INT8 Weight 및 INT32 Bias 생성.

    Returns
    -------
    (weight_int8, bias_int32)
    weight_int8 : (C_out, C_in, K, K), dtype=int8
    bias_int32  : (C_out,), dtype=int32
    """
    rng = np.random.default_rng(seed)
    w = rng.integers(-64, 65, size=(c_out, c_in, k, k), dtype=np.int8)
    b = rng.integers(-512, 513, size=(c_out,), dtype=np.int32)
    return w, b


# ──────────────────────────────────────────────────────────────────────────────
# 8.10  .mem 파일 저장 함수
# ──────────────────────────────────────────────────────────────────────────────

def int8_array_to_mem(arr: np.ndarray, filepath: str):
    """
    INT8 numpy 배열 → .mem 파일 (8비트 16진수, 한 줄에 하나).

    Parameters
    ----------
    arr      : numpy array (임의 shape), dtype=int8 또는 uint8
    filepath : str   저장 파일 경로
    """
    os.makedirs(os.path.dirname(os.path.abspath(filepath)) or '.', exist_ok=True)
    flat = arr.flatten().astype(np.int8)
    with open(filepath, 'w') as f:
        for val in flat:
            f.write(f"{val & 0xFF:02X}\n")


def int32_array_to_mem(arr: np.ndarray, filepath: str):
    """
    INT32 numpy 배열 → .mem 파일 (32비트 16진수, 한 줄에 하나).

    Parameters
    ----------
    arr      : numpy array, dtype=int32
    filepath : str
    """
    os.makedirs(os.path.dirname(os.path.abspath(filepath)) or '.', exist_ok=True)
    flat = arr.flatten().astype(np.int32)
    with open(filepath, 'w') as f:
        for val in flat:
            f.write(f"{val & 0xFFFFFFFF:08X}\n")


def mem_to_int8_array(filepath: str) -> np.ndarray:
    """
    .mem 파일 → INT8 numpy 배열.
    """
    values = []
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('//'):
                v = int(line, 16)
                # 8비트 부호 있는 변환
                if v > 127:
                    v -= 256
                values.append(v)
    return np.array(values, dtype=np.int8)


# ──────────────────────────────────────────────────────────────────────────────
# 8.12  MNIST 학습 모델 정의 (PyTorch)
# ──────────────────────────────────────────────────────────────────────────────

def get_mnist_cnn_model():
    """
    MNIST CNN 모델 정의 (2권 기준 모델).
    PyTorch가 설치된 경우에만 동작.
    """
    try:
        import torch
        import torch.nn as nn

        class MnistCNN(nn.Module):
            def __init__(self):
                super().__init__()
                self.conv = nn.Conv2d(1, 8, kernel_size=3,
                                       stride=1, padding=0, bias=True)
                self.pool = nn.MaxPool2d(2, 2)
                self.fc   = nn.Linear(8 * 13 * 13, 10)

            def forward(self, x):
                x = self.pool(torch.relu(self.conv(x)))
                x = x.view(x.size(0), -1)
                return self.fc(x)

        return MnistCNN()
    except ImportError:
        print("  PyTorch 미설치: get_mnist_cnn_model() 사용 불가")
        return None


def train_mnist_and_extract_weights(epochs: int = 3, save_path: str = 'mnist_cnn.pth'):
    """
    MNIST 데이터셋으로 CNN 학습 후 Weight 저장 및 numpy 반환.

    Returns
    -------
    dict with keys: 'conv_weight', 'conv_bias', 'fc_weight', 'fc_bias'
    또는 학습 불가 시 None
    """
    try:
        import torch, torch.nn as nn, torch.optim as optim
        import torchvision, torchvision.transforms as transforms

        print(f"  MNIST 학습 시작 (epochs={epochs})...")
        transform = transforms.Compose([transforms.ToTensor()])
        trainset  = torchvision.datasets.MNIST('./data', train=True,
                                                download=True, transform=transform)
        loader    = torch.utils.data.DataLoader(trainset, batch_size=64, shuffle=True)

        model     = get_mnist_cnn_model()
        criterion = nn.CrossEntropyLoss()
        optimizer = optim.Adam(model.parameters(), lr=0.001)

        model.train()
        for epoch in range(epochs):
            total_loss = 0.0
            for imgs, labels in loader:
                optimizer.zero_grad()
                out  = model(imgs)
                loss = criterion(out, labels)
                loss.backward()
                optimizer.step()
                total_loss += loss.item()
            print(f"  Epoch {epoch+1}/{epochs}  loss={total_loss/len(loader):.4f}")

        torch.save(model.state_dict(), save_path)
        print(f"  모델 저장: {save_path}")

        # Weight 추출
        model.eval()
        return {
            'conv_weight': model.conv.weight.detach().numpy(),   # (8,1,3,3) f32
            'conv_bias':   model.conv.bias.detach().numpy(),     # (8,) f32
            'fc_weight':   model.fc.weight.detach().numpy(),     # (10,1352) f32
            'fc_bias':     model.fc.bias.detach().numpy(),       # (10,) f32
        }
    except ImportError:
        print("  PyTorch 미설치: 랜덤 Weight 사용")
        return None


# ──────────────────────────────────────────────────────────────────────────────
# 8.13  INT8 Weight 파일 생성
# ──────────────────────────────────────────────────────────────────────────────

def quantize_weight_int8(weight_float: np.ndarray,
                          scale: float = None) -> tuple:
    """
    Float32 Weight → INT8 양자화.

    Parameters
    ----------
    weight_float : np.ndarray (임의 shape), dtype=float32
    scale        : float 또는 None (자동 계산)

    Returns
    -------
    (weight_int8, scale)
    weight_int8 : dtype=int8
    scale       : float
    """
    if scale is None:
        max_abs = np.max(np.abs(weight_float))
        scale   = 127.0 / max_abs if max_abs > 0 else 1.0
    scaled      = weight_float * scale
    weight_int8 = saturate_array(
        np.array([rtl_round(v) for v in scaled.flatten()]).reshape(scaled.shape),
        bit_width=8, signed=True
    ).astype(np.int8)
    return weight_int8, scale


def quantize_bias_int32(bias_float: np.ndarray,
                         input_scale: float,
                         weight_scale: float) -> np.ndarray:
    """
    Bias를 INT32로 양자화. (입력 scale × weight scale 사용)
    bias_float   : (C_out,) float32
    input_scale  : 입력 양자화 scale
    weight_scale : weight 양자화 scale
    """
    combined_scale = input_scale * weight_scale
    bias_scaled    = bias_float * combined_scale
    bias_int32     = np.array([rtl_round(v) for v in bias_scaled], dtype=np.int32)
    return bias_int32


# ──────────────────────────────────────────────────────────────────────────────
# MNIST CNN 전체 파이프라인 (float, Golden Model 기반)
# ──────────────────────────────────────────────────────────────────────────────

def mnist_cnn_pipeline_float(input_img:   np.ndarray,
                              conv_weight: np.ndarray,
                              conv_bias:   np.ndarray,
                              verbose:     bool = False) -> dict:
    """
    MNIST CNN 파이프라인 (PL 부분, float 버전).
    Conv → ReLU → MaxPool 세 단계를 순서대로 실행한다.
    코드 예제 8-7 참조.

    Parameters
    ----------
    input_img   : (1, 28, 28) float32 또는 int8
    conv_weight : (8, 1, 3, 3) float32
    conv_bias   : (8,) float32
    verbose     : bool — 단계별 shape 및 통계 출력

    Returns
    -------
    dict  {
      'conv_out': (8,26,26) float64,
      'relu_out': (8,26,26) float64,
      'pool_out': (8,13,13) float64,
    }
    """
    inp_f = input_img.astype(np.float64)
    w_f   = conv_weight.astype(np.float64)
    b_f   = conv_bias.astype(np.float64)

    # Step 1: Conv Layer
    conv_out = conv2d_full(inp_f, w_f, b_f, stride=1, padding=0)
    if verbose:
        print(f"  [Conv]    입력 {inp_f.shape} → 출력 {conv_out.shape}"
              f"  (원소 {conv_out.size})")

    # Step 2: ReLU
    relu_out = relu(conv_out)
    if verbose:
        neg_ratio = (conv_out < 0).sum() / conv_out.size * 100
        print(f"  [ReLU]    출력 {relu_out.shape}"
              f"  (음수 {neg_ratio:.1f}% 제거)")

    # Step 3: MaxPool 2×2
    pool_out = max_pool2d(relu_out, pool_size=2, stride=2)
    if verbose:
        print(f"  [MaxPool] 출력 {pool_out.shape}"
              f"  (원소 {pool_out.size})")

    return {
        'conv_out': conv_out,
        'relu_out': relu_out,
        'pool_out': pool_out,
    }


# ──────────────────────────────────────────────────────────────────────────────
# 8.9  Batch 처리 — N개 샘플 일괄 추론 (코드 예제 8-8)
# ──────────────────────────────────────────────────────────────────────────────

def batch_inference_pipeline(input_batch: np.ndarray,
                              conv_weight: np.ndarray,
                              conv_bias:   np.ndarray,
                              verbose:     bool = False) -> dict:
    """
    N개 샘플에 대한 일괄 추론 (Batch Size = N).
    FPGA는 Batch=1로 동작하지만 정확도 측정 시 Batch 처리가 효율적이다.

    Parameters
    ----------
    input_batch : (N, 1, 28, 28)  int8 또는 float32
    conv_weight : (8, 1, 3, 3)    float32
    conv_bias   : (8,)            float32
    verbose     : bool

    Returns
    -------
    dict {
      'pool_outputs': list of N개 (8,13,13) float64,
      'n_samples'   : int,
    }
    """
    N = input_batch.shape[0]
    pool_outputs = []

    for n in range(N):
        sample = input_batch[n]             # (1, 28, 28)
        result = mnist_cnn_pipeline_float(
            sample, conv_weight, conv_bias, verbose=False
        )
        pool_outputs.append(result['pool_out'])

    if verbose:
        print(f"  Batch 처리 완료: {N}개 샘플")
        print(f"  각 샘플 pool_out shape: {pool_outputs[0].shape}")

    return {
        'pool_outputs': pool_outputs,
        'n_samples'   : N,
    }


def batch_accuracy_check(input_batch: np.ndarray,
                          labels:      np.ndarray,
                          conv_weight: np.ndarray,
                          conv_bias:   np.ndarray,
                          fc_weight:   np.ndarray,
                          fc_bias:     np.ndarray) -> float:
    """
    Batch 추론 후 FC Layer까지 실행하여 분류 정확도를 계산한다.

    Parameters
    ----------
    input_batch : (N, 1, 28, 28)  int8
    labels      : (N,)            int (정답 레이블 0~9)
    conv_weight : (8, 1, 3, 3)    float32
    conv_bias   : (8,)            float32
    fc_weight   : (10, 1352)      float32
    fc_bias     : (10,)           float32

    Returns
    -------
    float  분류 정확도 (0.0 ~ 1.0)
    """
    N = input_batch.shape[0]
    correct = 0

    for n in range(N):
        result   = mnist_cnn_pipeline_float(
            input_batch[n], conv_weight, conv_bias
        )
        pool_out = result['pool_out']                       # (8, 13, 13)
        flat     = pool_out.flatten().astype(np.float64)   # (1352,)
        logits   = fc_weight.astype(np.float64) @ flat \
                   + fc_bias.astype(np.float64)             # (10,)
        pred     = int(np.argmax(logits))
        if pred == int(labels[n]):
            correct += 1

    return correct / N


# ──────────────────────────────────────────────────────────────────────────────
# 8.10  MNIST 전체 분류기 — PL+PS 통합 (코드 예제 8-9)
# ──────────────────────────────────────────────────────────────────────────────

def softmax(x: np.ndarray) -> np.ndarray:
    """수치 안정 Softmax (overflow 방지를 위해 최대값 빼기)"""
    e = np.exp(x - np.max(x))
    return e / e.sum()


def mnist_full_classifier(input_img:   np.ndarray,
                           conv_weight: np.ndarray,
                           conv_bias:   np.ndarray,
                           fc_weight:   np.ndarray,
                           fc_bias:     np.ndarray,
                           verbose:     bool = False) -> dict:
    """
    MNIST 전체 분류기: PL(Conv→ReLU→Pool) + PS(Flatten→FC→Softmax→Argmax).
    코드 예제 8-9 참조.

    Parameters
    ----------
    input_img   : (1, 28, 28)    int8 또는 float32
    conv_weight : (8, 1, 3, 3)   float32
    conv_bias   : (8,)           float32
    fc_weight   : (10, 1352)     float32
    fc_bias     : (10,)          float32
    verbose     : bool

    Returns
    -------
    dict {
      'conv_out'  : (8,26,26) float64,
      'relu_out'  : (8,26,26) float64,
      'pool_out'  : (8,13,13) float64,
      'flat'      : (1352,)   float64,
      'logits'    : (10,)     float64,
      'probs'     : (10,)     float64,
      'pred_class': int,
    }
    """
    # PL 구간
    pl_result = mnist_cnn_pipeline_float(
        input_img, conv_weight, conv_bias, verbose=verbose
    )
    pool_out = pl_result['pool_out']              # (8, 13, 13)

    # PS 구간: Flatten
    flat = pool_out.flatten().astype(np.float64)  # (1352,)
    if verbose:
        print(f"  [Flatten] {pool_out.shape} → {flat.shape}")

    # PS 구간: FC Layer
    logits = fc_weight.astype(np.float64) @ flat \
             + fc_bias.astype(np.float64)          # (10,)
    if verbose:
        print(f"  [FC]      logits = {logits.round(2)}")

    # PS 구간: Softmax → Argmax
    probs      = softmax(logits)                   # (10,)
    pred_class = int(np.argmax(probs))
    if verbose:
        print(f"  [Softmax] 최고 확률 = {probs[pred_class]*100:.1f}%"
              f"  → 분류 결과: {pred_class}")

    return {
        **pl_result,
        'flat'      : flat,
        'logits'    : logits,
        'probs'     : probs,
        'pred_class': pred_class,
    }


# ──────────────────────────────────────────────────────────────────────────────
# 전체 Test Vector 생성 및 .mem 파일 저장
# ──────────────────────────────────────────────────────────────────────────────

def generate_all_test_files(output_dir: str = 'test_vectors',
                             seed: int = 42) -> dict:
    """
    RTL Testbench용 .mem 파일 전체 생성.

    생성 파일:
    - input_data.mem  : (1, 28, 28) INT8
    - weight.mem      : (8, 1, 3, 3) INT8
    - bias.mem        : (8,) INT32
    - expected_conv.mem : (8, 26, 26) INT8 (Conv+Bias 후 Re-quantize)
    - expected_pool.mem : (8, 13, 13) INT8 (ReLU+Pool 후)

    Returns
    -------
    dict  {'input', 'weight', 'bias', 'expected_conv', 'expected_pool'}
    """
    os.makedirs(output_dir, exist_ok=True)

    # 랜덤 INT8 입력 (1샘플)
    rng = np.random.default_rng(seed)
    inp_int8 = rng.integers(-128, 128, size=(1, 28, 28), dtype=np.int8)

    # 랜덤 INT8 Weight / INT32 Bias
    w_int8 = rng.integers(-64, 65,  size=(8, 1, 3, 3), dtype=np.int8)
    b_int32 = rng.integers(-512, 513, size=(8,),        dtype=np.int32)

    # float 변환 후 Conv 실행
    inp_f = inp_int8[0].astype(np.float64)   # (1,28,28)
    w_f   = w_int8.astype(np.float64)        # (8,1,3,3)
    b_f   = b_int32.astype(np.float64)       # (8,)

    conv_out_f = conv2d_full(inp_f, w_f, b_f, stride=1, padding=0)  # (8,26,26) float
    relu_out_f = relu(conv_out_f)                                     # (8,26,26)
    pool_out_f = max_pool2d(relu_out_f, pool_size=2, stride=2)       # (8,13,13)

    # INT8 Re-quantize (단순 포화 클램핑)
    conv_int8 = saturate_array(
        np.vectorize(rtl_round)(conv_out_f), bit_width=8
    ).astype(np.int8)
    pool_int8 = saturate_array(
        np.vectorize(rtl_round)(pool_out_f), bit_width=8
    ).astype(np.int8)

    # 파일 저장
    int8_array_to_mem(inp_int8[0],  os.path.join(output_dir, 'input_data.mem'))
    int8_array_to_mem(w_int8,       os.path.join(output_dir, 'weight.mem'))
    int32_array_to_mem(b_int32,     os.path.join(output_dir, 'bias.mem'))
    int8_array_to_mem(conv_int8,    os.path.join(output_dir, 'expected_conv.mem'))
    int8_array_to_mem(pool_int8,    os.path.join(output_dir, 'expected_pool.mem'))

    print(f"\n  [Test Vector 생성 완료]")
    print(f"  저장 경로  : {os.path.abspath(output_dir)}")
    print(f"  input_data.mem  : {inp_int8[0].size} bytes (INT8)")
    print(f"  weight.mem      : {w_int8.size} bytes (INT8)")
    print(f"  bias.mem        : {b_int32.size * 4} bytes (INT32)")
    print(f"  expected_conv.mem: {conv_int8.size} bytes (INT8)")
    print(f"  expected_pool.mem: {pool_int8.size} bytes (INT8)")

    return {
        'input':         inp_int8[0],
        'weight':        w_int8,
        'bias':          b_int32,
        'expected_conv': conv_int8,
        'expected_pool': pool_int8,
    }


# ──────────────────────────────────────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  CNN NPU 가속기 교재 — Ch08. Python으로 CNN 연산 구현")
    print("=" * 60)

    np.random.seed(42)

    # 1) Single-channel Conv 테스트
    print("\n[Single-channel Conv 테스트]")
    inp2d = np.arange(1, 26, dtype=np.float64).reshape(5, 5)
    ker2d = np.array([[1,0,-1],[2,0,-2],[1,0,-1]], dtype=np.float64)
    out2d = conv2d_single_channel(inp2d, ker2d, stride=1)
    print(f"  입력 (5×5) → 출력 {out2d.shape}")

    # 2) Multi-channel Conv 테스트
    print("\n[Multi-channel Conv 테스트]")
    rng = np.random.default_rng(0)
    inp3d = rng.integers(-10, 11, (3, 5, 5)).astype(np.float64)
    ker3d = rng.standard_normal((3, 3, 3))
    out_mc = conv2d_multi_channel(inp3d, ker3d, bias=1.0)
    print(f"  입력 (3,5,5) + kernel (3,3,3) → 출력 {out_mc.shape}")

    # 3) Full Conv (8 filters) + verbose 파이프라인 테스트
    print("\n[Full Conv 8 filters 테스트]")
    inp_mnist = rng.integers(0, 128, (1, 28, 28)).astype(np.float64)
    w4d = rng.standard_normal((8, 1, 3, 3)) * 0.1
    b1d = np.zeros(8)
    result = mnist_cnn_pipeline_float(inp_mnist, w4d, b1d, verbose=True)
    print(f"  최종 pool_out shape: {result['pool_out'].shape}")

    # 4) Feature Map 크기 변화 추적
    print("\n[Feature Map 크기 변화 추적]")
    def trace_feature_map_shapes(input_shape=(1, 28, 28)):
        print(f"  입력           : {input_shape}")
        C_in, H_in, W_in = input_shape
        K, C_out, stride, padding = 3, 8, 1, 0
        H_conv = (H_in + 2*padding - K) // stride + 1
        W_conv = (W_in + 2*padding - K) // stride + 1
        print(f"  Conv(3×3,8)    : ({C_out}, {H_conv}, {W_conv})"
              f"  원소={C_out*H_conv*W_conv}")
        pool_size, pool_stride = 2, 2
        H_pool = (H_conv - pool_size) // pool_stride + 1
        W_pool = (W_conv - pool_size) // pool_stride + 1
        print(f"  ReLU           : ({C_out}, {H_conv}, {W_conv})  (불변)")
        print(f"  MaxPool(2×2)   : ({C_out}, {H_pool}, {W_pool})"
              f"  원소={C_out*H_pool*W_pool}")
        flat = C_out * H_pool * W_pool
        print(f"  Flatten        : ({flat},)")
        print(f"  FC(→10)        : (10,)")
        print(f"  Softmax/Argmax : 분류 결과 (정수 0~9)")
    trace_feature_map_shapes()

    # 5) Batch 추론 테스트
    print("\n[Batch 추론 테스트 (N=4)]")
    batch_inp = rng.integers(-128, 128, (4, 1, 28, 28)).astype(np.int8)
    batch_res = batch_inference_pipeline(batch_inp, w4d, b1d, verbose=True)
    print(f"  pool_outputs 개수: {len(batch_res['pool_outputs'])}")

    # 6) Test Vector 생성
    print("\n[Test Vector 생성]")
    vecs = generate_all_test_files('test_vectors', seed=42)

    # 7) .mem 파일 읽기 검증
    print("\n[.mem 파일 읽기 검증]")
    loaded = mem_to_int8_array('test_vectors/input_data.mem')
    original = vecs['input'].flatten()
    match = np.array_equal(loaded, original)
    print(f"  저장 후 읽기 일치: {'PASS' if match else 'FAIL'}")
    print(f"  파일 원소 수: {len(loaded)} (예상: {original.size})")

    print("\n" + "=" * 60)
    print("  Ch08 완료")
    print("=" * 60)
