# gen_test_vectors.py — CNN NPU 테스트 벡터 파일 생성 스크립트
# Chapter 28 - Python Golden Model 작성
# 2권 SystemVerilog CNN NPU 가속기 설계

import numpy as np
import os
from int8_model import cnn_int8_inference


def save_mem_file_int8(array, filepath):
    """
    INT8 배열을 .mem 파일로 저장.
    형식: 한 줄에 2자리 16진수 (2의 보수 표현)
    음수: -1 → FF, -128 → 80
    양수: 127 → 7F
    """
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    flat = np.array(array).flatten().astype(np.int8)
    with open(filepath, 'w') as f:
        for val in flat:
            unsigned_val = int(val) & 0xFF
            f.write(f"{unsigned_val:02X}\n")


def save_mem_file_int32(array, filepath):
    """
    INT32 배열을 .mem 파일로 저장.
    형식: 한 줄에 8자리 16진수 (32비트 2의 보수)
    """
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    flat = np.array(array).flatten().astype(np.int32)
    with open(filepath, 'w') as f:
        for val in flat:
            unsigned_val = int(val) & 0xFFFFFFFF
            f.write(f"{unsigned_val:08X}\n")


def generate_test_vectors(output_dir, test_id=0, seed=42,
                           shift_bits=7, n_filters=8,
                           img_h=28, img_w=28):
    """
    단일 테스트 케이스의 입력/기대값 파일 세트를 생성한다.

    Parameters
    ----------
    output_dir : str, 파일 저장 루트 디렉토리
    test_id    : int, 테스트 케이스 ID
    seed       : int, 랜덤 시드 베이스 (실제 시드 = seed + test_id)
    shift_bits : int, Re-quantization 시프트 비트 수
    n_filters  : int, 출력 채널 수 (기본: 8)
    img_h, img_w : int, 입력 이미지 크기 (기본: 28×28)

    Returns
    -------
    dict: 생성된 numpy 배열들
    """
    actual_seed = seed + test_id
    np.random.seed(actual_seed)

    # 입력 Feature Map (1채널, Grayscale, INT8)
    input_fmap = np.random.randint(-128, 127, (1, img_h, img_w), dtype=np.int8)

    # Weight (n_filters개 필터, 단일 입력 채널, 3×3 커널, INT8)
    weight = np.random.randint(-64, 64, (n_filters, 1, 3, 3), dtype=np.int8)

    # Bias (INT32, 0으로 초기화 — 실제 학습된 Bias는 별도 로드)
    bias = np.zeros(n_filters, dtype=np.int32)

    # Golden Model 실행
    conv_out, relu_out, pool_out = cnn_int8_inference(
        input_fmap, weight, bias, shift_bits, padding=1, stride=1
    )

    # 저장 디렉토리
    tc_dir = os.path.join(output_dir, f"tc_{test_id:04d}")
    os.makedirs(tc_dir, exist_ok=True)

    # 입력 파일 저장
    save_mem_file_int8(input_fmap, os.path.join(tc_dir, "input_fmap.mem"))

    # Weight 파일 저장 (채널별 — RTL에서 채널별로 로드하는 구조 대응)
    for co in range(n_filters):
        save_mem_file_int8(
            weight[co],
            os.path.join(tc_dir, f"weight_ch{co}.mem")
        )

    # Bias 파일 저장
    save_mem_file_int32(bias, os.path.join(tc_dir, "bias.mem"))

    # 기대값 파일 저장
    save_mem_file_int32(conv_out, os.path.join(tc_dir, "expected_conv.mem"))
    save_mem_file_int8(relu_out,  os.path.join(tc_dir, "expected_relu.mem"))
    save_mem_file_int8(pool_out,  os.path.join(tc_dir, "expected_pool.mem"))

    # 메타 정보 저장 (SystemVerilog Testbench 파라미터 참조용)
    h_out = img_h  # padding=1, stride=1 → 출력 크기 = 입력 크기
    w_out = img_w
    ph_out = h_out // 2
    pw_out = w_out // 2

    with open(os.path.join(tc_dir, "config.txt"), 'w') as f:
        f.write(f"test_id={test_id}\n")
        f.write(f"seed={actual_seed}\n")
        f.write(f"input_shape=1,{img_h},{img_w}\n")
        f.write(f"weight_shape={n_filters},1,3,3\n")
        f.write(f"padding=1\n")
        f.write(f"stride=1\n")
        f.write(f"shift_bits={shift_bits}\n")
        f.write(f"conv_out_shape={n_filters},{h_out},{w_out}\n")
        f.write(f"relu_out_shape={n_filters},{h_out},{w_out}\n")
        f.write(f"pool_out_shape={n_filters},{ph_out},{pw_out}\n")

    print(f"TC {test_id:04d}: 완료 → {tc_dir}")

    return {
        'input_fmap': input_fmap,
        'weight': weight,
        'bias': bias,
        'conv_out': conv_out,
        'relu_out': relu_out,
        'pool_out': pool_out
    }


def generate_batch(output_dir, n_tests=10, seed=100, shift_bits=7):
    """다수 테스트 케이스를 배치로 생성한다."""
    print(f"테스트 벡터 배치 생성: {n_tests}개 (seed_base={seed})")
    for i in range(n_tests):
        generate_test_vectors(output_dir, test_id=i, seed=seed, shift_bits=shift_bits)
    print(f"\n모든 파일 저장: {os.path.abspath(output_dir)}")
    print("\n생성된 파일 구조 (각 tc_XXXX/ 디렉토리):")
    print("  input_fmap.mem      — INT8 입력 (784줄 = 1×28×28)")
    print("  weight_ch0..7.mem   — INT8 Weight (각 9줄 = 1×3×3)")
    print("  bias.mem            — INT32 Bias (8줄)")
    print("  expected_conv.mem   — INT32 Conv 출력 (6272줄 = 8×28×28)")
    print("  expected_relu.mem   — INT8 ReLU 출력 (6272줄)")
    print("  expected_pool.mem   — INT8 Pool 출력 (1568줄 = 8×14×14)")
    print("  config.txt          — 파라미터 메타 정보")


if __name__ == "__main__":
    generate_batch(output_dir="./test_vectors", n_tests=5, seed=100, shift_bits=7)
