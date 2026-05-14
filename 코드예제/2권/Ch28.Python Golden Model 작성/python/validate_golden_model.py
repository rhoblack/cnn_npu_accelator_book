# validate_golden_model.py — Golden Model 자체 검증 스크립트
# Chapter 28 - Python Golden Model 작성
# 2권 SystemVerilog CNN NPU 가속기 설계

import numpy as np
from float_model import cnn_float_inference
from int8_model import cnn_int8_inference


def validate_against_float(n_tests=50, seed=42, shift_bits=7, tolerance=2):
    """
    INT8 Golden Model과 Float 모델의 출력 차이를 측정한다.

    Parameters
    ----------
    n_tests    : int, 테스트 케이스 수
    seed       : int, 랜덤 시드
    shift_bits : int, INT8 모델의 Re-quantization 시프트 비트 수
    tolerance  : int, 허용 최대 오차 (LSB 단위)

    Returns
    -------
    bool : True=PASS, False=FAIL
    """
    np.random.seed(seed)
    max_diff = 0
    fail_count = 0
    # Re-quantization 스케일 (Float 출력을 INT8로 변환할 때 사용)
    scale_out = 1.0 / (2 ** shift_bits)

    print(f"검증 시작: {n_tests}개 케이스, shift_bits={shift_bits}, tolerance=±{tolerance}")
    print("-" * 55)

    for i in range(n_tests):
        # 랜덤 입력/Weight 생성
        input_int8   = np.random.randint(-128, 127, (1, 28, 28), dtype=np.int8)
        weight_int8  = np.random.randint(-32, 32, (8, 1, 3, 3), dtype=np.int8)
        bias_int32   = np.zeros(8, dtype=np.int32)

        # Float 추론 (입력/Weight를 float로 변환 후 추론)
        input_scale  = 1.0 / 128.0
        weight_scale = 1.0 / 128.0
        input_float  = input_int8.astype(np.float32) * input_scale
        weight_float = weight_int8.astype(np.float32) * weight_scale
        bias_float   = np.zeros(8, dtype=np.float32)

        _, _, pool_float = cnn_float_inference(input_float, weight_float, bias_float)

        # Float 출력을 INT8 양자화 (비교 기준)
        pool_float_quant = np.round(pool_float / scale_out).astype(np.int32)
        pool_float_int8  = np.clip(pool_float_quant, -128, 127).astype(np.int8)

        # INT8 추론
        _, _, pool_int8 = cnn_int8_inference(
            input_int8, weight_int8, bias_int32, shift_bits
        )

        # 비교
        diff = np.abs(
            pool_float_int8.astype(np.int32) - pool_int8.astype(np.int32)
        )
        curr_max = int(diff.max())
        max_diff = max(max_diff, curr_max)

        if curr_max > tolerance:
            fail_count += 1
            print(f"TC {i:03d}: 최대 오차 {curr_max} LSB > 허용 {tolerance} LSB  [FAIL]")
        else:
            if i % 10 == 0:
                print(f"TC {i:03d}: 최대 오차 {curr_max} LSB  [PASS]")

    print("-" * 55)
    print(f"검증 결과 ({n_tests} 케이스)")
    print(f"  최대 오차  : {max_diff} LSB")
    print(f"  허용 오차  : ±{tolerance} LSB")
    print(f"  FAIL 케이스: {fail_count}")
    print(f"  결론       : {'PASS' if fail_count == 0 else 'FAIL'}")
    return fail_count == 0


def compare_shift_bits(n_tests=30, seed=42, tolerance=3):
    """
    shift_bits 값에 따른 오차 변화를 분석한다.
    """
    print("=" * 55)
    print("shift_bits 변화에 따른 오차 분석")
    print("=" * 55)
    print(f"{'shift_bits':<12} {'scale_factor':<16} {'결과'}")
    print("-" * 40)

    for shift in [4, 6, 7, 8]:
        scale = 1.0 / (2 ** shift)
        ok = validate_against_float(
            n_tests=n_tests, seed=seed,
            shift_bits=shift, tolerance=tolerance
        )
        print(f"{shift:<12} {scale:<16.6f} {'PASS' if ok else 'FAIL'}")
        print()


if __name__ == "__main__":
    print("Golden Model 기본 검증 (shift_bits=7, tolerance=±2)")
    ok = validate_against_float(n_tests=50, seed=42, shift_bits=7, tolerance=2)
    print(f"\nGolden Model 검증 결과: {'통과' if ok else '실패'}\n")

    print()
    compare_shift_bits(n_tests=20, seed=42, tolerance=3)
