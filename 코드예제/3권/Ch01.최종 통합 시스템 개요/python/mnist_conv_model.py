"""
mnist_conv_model.py
--------------------
3권 Chapter 1 — MNIST 단일 Conv Layer 모델 정의, 학습, INT8 Quantization 및 가중치 저장

사용법:
    python mnist_conv_model.py

출력:
    weights/conv_weights_int8.npy  — Conv 가중치 (3,3,1,8) INT8
    weights/conv_bias_int32.npy    — Conv 편향 (8,) INT32
    weights/dense_weights_int8.npy — Dense 가중치 (8,10) INT8
    weights/dense_bias_int32.npy   — Dense 편향 (10,) INT32
    weights/quant_params.json      — Quantization 파라미터

의존성:
    pip install tensorflow numpy matplotlib
"""

import os
import json
import numpy as np

# TensorFlow 임포트 (없으면 더미 가중치 생성)
try:
    import tensorflow as tf
    from tensorflow import keras
    TF_AVAILABLE = True
except ImportError:
    TF_AVAILABLE = False
    print("[WARNING] TensorFlow를 찾을 수 없습니다. 더미 가중치를 생성합니다.")

# 출력 디렉토리 생성
os.makedirs("weights", exist_ok=True)


# ============================================================
# 1. 모델 정의
# ============================================================
def build_model():
    """
    3권 교재 기준 MNIST 단일 Conv Layer 모델
    입력: 28×28×1 float32 [0.0, 1.0]
    출력: 10개 클래스 Logit
    """
    inputs = keras.Input(shape=(28, 28, 1), name="input")

    # Conv Layer: 3×3 커널, 8 필터, stride=1, padding=VALID
    # 출력: 26×26×8
    x = keras.layers.Conv2D(
        filters=8,
        kernel_size=(3, 3),
        strides=(1, 1),
        padding="valid",
        activation="relu",
        use_bias=True,
        name="conv1"
    )(inputs)

    # GlobalAvgPooling: 26×26×8 → 8
    x = keras.layers.GlobalAveragePooling2D(name="gap")(x)

    # Dense: 8 → 10
    outputs = keras.layers.Dense(
        units=10,
        activation=None,  # Softmax는 추론 시 적용
        use_bias=True,
        name="dense1"
    )(x)

    model = keras.Model(inputs=inputs, outputs=outputs, name="mnist_single_conv")
    return model


# ============================================================
# 2. 학습 함수
# ============================================================
def train_model(model, epochs=5, batch_size=128):
    """
    MNIST 데이터셋으로 모델 학습
    """
    if not TF_AVAILABLE:
        return None, None

    # 데이터 로드
    (x_train, y_train), (x_test, y_test) = keras.datasets.mnist.load_data()

    # 정규화: [0, 255] → [0.0, 1.0]
    x_train = x_train.astype(np.float32) / 255.0
    x_test = x_test.astype(np.float32) / 255.0

    # 채널 차원 추가: (N, 28, 28) → (N, 28, 28, 1)
    x_train = np.expand_dims(x_train, axis=-1)
    x_test = np.expand_dims(x_test, axis=-1)

    # 컴파일
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=1e-3),
        loss=keras.losses.SparseCategoricalCrossentropy(from_logits=True),
        metrics=["accuracy"]
    )

    # 학습
    print("[INFO] 모델 학습 시작...")
    history = model.fit(
        x_train, y_train,
        epochs=epochs,
        batch_size=batch_size,
        validation_split=0.1,
        verbose=1
    )

    # 평가
    test_loss, test_acc = model.evaluate(x_test, y_test, verbose=0)
    print(f"[INFO] 테스트 정확도: {test_acc:.4f}")

    return history, (x_test, y_test)


# ============================================================
# 3. INT8 Quantization
# ============================================================
def quantize_weights(model):
    """
    Float 가중치를 INT8로 Symmetric Quantization 변환

    Symmetric Quantization 공식:
        scale = max(|W|) / 127.0
        W_int8 = round(W / scale).clip(-128, 127)
    """
    quant_params = {}

    # ---- Conv1 가중치 ----
    conv_layer = model.get_layer("conv1")
    conv_w_float = conv_layer.get_weights()[0]  # shape: (3, 3, 1, 8)
    conv_b_float = conv_layer.get_weights()[1]  # shape: (8,)

    # 가중치 Quantization
    conv_w_max = np.max(np.abs(conv_w_float))
    conv_w_scale = conv_w_max / 127.0 if conv_w_max > 0 else 1.0
    conv_w_int8 = np.round(conv_w_float / conv_w_scale).astype(np.int8)
    conv_w_int8 = np.clip(conv_w_int8, -128, 127).astype(np.int8)

    # 편향은 INT32 유지 (높은 정밀도 필요)
    # 편향 Scale = 입력 Scale × 가중치 Scale
    input_scale = 1.0 / 255.0
    conv_bias_scale = input_scale * conv_w_scale
    conv_b_int32 = np.round(conv_b_float / conv_bias_scale).astype(np.int32)

    quant_params["conv1"] = {
        "weight_scale": float(conv_w_scale),
        "bias_scale": float(conv_bias_scale),
        "input_scale": float(input_scale),
        "zero_point": 0  # Symmetric → Zero Point = 0
    }

    # ---- Dense1 가중치 ----
    dense_layer = model.get_layer("dense1")
    dense_w_float = dense_layer.get_weights()[0]  # shape: (8, 10)
    dense_b_float = dense_layer.get_weights()[1]  # shape: (10,)

    dense_w_max = np.max(np.abs(dense_w_float))
    dense_w_scale = dense_w_max / 127.0 if dense_w_max > 0 else 1.0
    dense_w_int8 = np.round(dense_w_float / dense_w_scale).astype(np.int8)
    dense_w_int8 = np.clip(dense_w_int8, -128, 127).astype(np.int8)

    # GAP 출력 Scale (Conv 출력 범위 추정)
    # 실제로는 Calibration Dataset으로 결정하지만 교재에서는 단순화
    gap_output_scale = conv_w_scale * input_scale * 26.0  # 26×26 평균
    dense_bias_scale = gap_output_scale * dense_w_scale
    dense_b_int32 = np.round(dense_b_float / dense_bias_scale).astype(np.int32)

    quant_params["dense1"] = {
        "weight_scale": float(dense_w_scale),
        "bias_scale": float(dense_bias_scale),
        "input_scale": float(gap_output_scale),
        "zero_point": 0
    }

    return {
        "conv_weights": conv_w_int8,
        "conv_bias": conv_b_int32,
        "dense_weights": dense_w_int8,
        "dense_bias": dense_b_int32,
        "quant_params": quant_params
    }


def create_dummy_weights():
    """
    TensorFlow 미설치 환경을 위한 더미 가중치 생성
    실제 FPGA 실습 전에 반드시 학습된 가중치로 교체할 것
    """
    np.random.seed(42)

    # 정규화된 난수로 초기화 후 INT8 변환
    conv_w_float = np.random.randn(3, 3, 1, 8).astype(np.float32) * 0.1
    conv_w_scale = np.max(np.abs(conv_w_float)) / 127.0
    conv_w_int8 = np.round(conv_w_float / conv_w_scale).astype(np.int8)

    dense_w_float = np.random.randn(8, 10).astype(np.float32) * 0.1
    dense_w_scale = np.max(np.abs(dense_w_float)) / 127.0
    dense_w_int8 = np.round(dense_w_float / dense_w_scale).astype(np.int8)

    quant_params = {
        "conv1": {
            "weight_scale": float(conv_w_scale),
            "bias_scale": float(conv_w_scale / 255.0),
            "input_scale": float(1.0 / 255.0),
            "zero_point": 0
        },
        "dense1": {
            "weight_scale": float(dense_w_scale),
            "bias_scale": float(dense_w_scale * 0.01),
            "input_scale": 0.01,
            "zero_point": 0
        }
    }

    return {
        "conv_weights": conv_w_int8,
        "conv_bias": np.zeros(8, dtype=np.int32),
        "dense_weights": dense_w_int8,
        "dense_bias": np.zeros(10, dtype=np.int32),
        "quant_params": quant_params
    }


# ============================================================
# 4. 가중치 저장 및 C 헤더 파일 생성
# ============================================================
def save_weights(weights_dict, output_dir="weights"):
    """
    가중치를 numpy 바이너리와 C 헤더 파일로 저장
    """
    os.makedirs(output_dir, exist_ok=True)

    # numpy 저장
    np.save(os.path.join(output_dir, "conv_weights_int8.npy"),
            weights_dict["conv_weights"])
    np.save(os.path.join(output_dir, "conv_bias_int32.npy"),
            weights_dict["conv_bias"])
    np.save(os.path.join(output_dir, "dense_weights_int8.npy"),
            weights_dict["dense_weights"])
    np.save(os.path.join(output_dir, "dense_bias_int32.npy"),
            weights_dict["dense_bias"])

    # JSON 파라미터 저장
    with open(os.path.join(output_dir, "quant_params.json"), "w") as f:
        json.dump(weights_dict["quant_params"], f, indent=2)

    # C 헤더 파일 생성
    generate_c_header(weights_dict, output_dir)

    print(f"[INFO] 가중치 저장 완료: {output_dir}/")
    print(f"  conv_weights: {weights_dict['conv_weights'].shape} INT8")
    print(f"  conv_bias   : {weights_dict['conv_bias'].shape} INT32")
    print(f"  dense_weights: {weights_dict['dense_weights'].shape} INT8")
    print(f"  dense_bias  : {weights_dict['dense_bias'].shape} INT32")


def generate_c_header(weights_dict, output_dir):
    """
    Vitis 베어메탈 프로젝트에서 직접 include할 수 있는 C 헤더 파일 생성
    """
    lines = []
    lines.append("/* mnist_weights.h — 자동 생성 파일, 직접 편집 금지 */")
    lines.append("/* mnist_conv_model.py에 의해 생성됨 */")
    lines.append("#ifndef MNIST_WEIGHTS_H")
    lines.append("#define MNIST_WEIGHTS_H")
    lines.append("")
    lines.append("#include <stdint.h>")
    lines.append("")

    # Quantization 파라미터
    qp = weights_dict["quant_params"]
    lines.append("/* Quantization 파라미터 */")
    lines.append(f"#define CONV1_INPUT_SCALE   {qp['conv1']['input_scale']:.10f}f")
    lines.append(f"#define CONV1_WEIGHT_SCALE  {qp['conv1']['weight_scale']:.10f}f")
    lines.append(f"#define DENSE1_INPUT_SCALE  {qp['dense1']['input_scale']:.10f}f")
    lines.append(f"#define DENSE1_WEIGHT_SCALE {qp['dense1']['weight_scale']:.10f}f")
    lines.append("")

    # Conv 가중치
    conv_w = weights_dict["conv_weights"]  # (3,3,1,8)
    flat = conv_w.flatten()
    lines.append(f"/* Conv1 가중치: {conv_w.shape} → {len(flat)} elements */")
    lines.append(f"#define CONV1_W_SIZE {len(flat)}")
    hex_vals = ", ".join([f"0x{v & 0xFF:02X}" for v in flat])
    lines.append(f"static const int8_t conv1_weights[CONV1_W_SIZE] = {{")
    lines.append(f"    {hex_vals}")
    lines.append("};")
    lines.append("")

    # Conv 편향
    conv_b = weights_dict["conv_bias"]  # (8,)
    lines.append(f"/* Conv1 편향: {conv_b.shape} → {len(conv_b)} elements */")
    lines.append(f"#define CONV1_B_SIZE {len(conv_b)}")
    bias_vals = ", ".join([str(v) for v in conv_b])
    lines.append(f"static const int32_t conv1_bias[CONV1_B_SIZE] = {{")
    lines.append(f"    {bias_vals}")
    lines.append("};")
    lines.append("")

    # Dense 가중치
    dense_w = weights_dict["dense_weights"]  # (8,10)
    flat_d = dense_w.flatten()
    lines.append(f"/* Dense1 가중치: {dense_w.shape} → {len(flat_d)} elements */")
    lines.append(f"#define DENSE1_W_SIZE {len(flat_d)}")
    hex_d = ", ".join([f"0x{v & 0xFF:02X}" for v in flat_d])
    lines.append(f"static const int8_t dense1_weights[DENSE1_W_SIZE] = {{")
    lines.append(f"    {hex_d}")
    lines.append("};")
    lines.append("")

    # Dense 편향
    dense_b = weights_dict["dense_bias"]
    lines.append(f"/* Dense1 편향: {dense_b.shape} → {len(dense_b)} elements */")
    lines.append(f"#define DENSE1_B_SIZE {len(dense_b)}")
    dbias_vals = ", ".join([str(v) for v in dense_b])
    lines.append(f"static const int32_t dense1_bias[DENSE1_B_SIZE] = {{")
    lines.append(f"    {dbias_vals}")
    lines.append("};")
    lines.append("")
    lines.append("#endif /* MNIST_WEIGHTS_H */")

    header_path = os.path.join(output_dir, "mnist_weights.h")
    with open(header_path, "w") as f:
        f.write("\n".join(lines))
    print(f"[INFO] C 헤더 파일 생성: {header_path}")


# ============================================================
# 5. 메인 실행
# ============================================================
if __name__ == "__main__":
    if TF_AVAILABLE:
        print("[INFO] TensorFlow 사용하여 실제 모델 학습 시작")
        model = build_model()
        model.summary()

        history, test_data = train_model(model, epochs=5)

        weights = quantize_weights(model)
    else:
        print("[INFO] 더미 가중치 생성 (TensorFlow 미설치)")
        weights = create_dummy_weights()

    save_weights(weights)
    print("\n[INFO] 완료. weights/ 폴더를 확인하세요.")
    print("[INFO] FPGA 실습 시 weights/mnist_weights.h를 Vitis 프로젝트에 복사하세요.")
