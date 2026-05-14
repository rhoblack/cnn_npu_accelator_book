"""
padding_stride_golden.py
=========================
Ch24. Padding과 Stride 처리 - Python Golden Model

목적:
    RTL 검증을 위한 기준(Golden) 출력 데이터를 생성한다.
    tb_padding_stride.sv의 expected_padding_stride.txt 파일을 출력한다.

지원 모드:
    - Valid Conv (P=0, S=1)
    - Same Conv  (P=1, S=1)
    - Strided Conv (P=0 또는 P=1, S=2)
    - 홀수 크기 입력 Corner Case

INT8 연산 규칙:
    - weight: signed INT8 (-128 ~ 127)
    - input:  signed INT8 (-128 ~ 127)
    - accumulator: INT32 (overflow 방지)
    - bias: signed INT32
    - 최종 출력: INT8 saturation (-128 ~ 127)
"""

import numpy as np
import argparse
import os


# =============================================================================
# INT8 포화 함수
# =============================================================================
def saturate_int8(x: int) -> int:
    """INT32 값을 INT8 범위 [-128, 127]로 포화한다."""
    if x > 127:
        return 127
    elif x < -128:
        return -128
    return x


# =============================================================================
# Zero Padding 적용 함수
# =============================================================================
def apply_zero_padding(feature_map: np.ndarray, pad: int) -> np.ndarray:
    """
    2D 특징 맵에 Zero Padding을 적용한다.

    Args:
        feature_map: 입력 배열 (H, W), dtype=int8
        pad: 패딩 폭

    Returns:
        패딩 적용된 배열 (H+2*pad, W+2*pad)
    """
    if pad == 0:
        return feature_map
    h, w = feature_map.shape
    padded = np.zeros((h + 2 * pad, w + 2 * pad), dtype=np.int32)
    padded[pad:pad+h, pad:pad+w] = feature_map
    return padded


# =============================================================================
# 2D Convolution 함수 (단일 채널, INT8 정밀도)
# =============================================================================
def conv2d_int8(
    input_map: np.ndarray,
    kernel: np.ndarray,
    bias: int,
    pad: int,
    stride: int
) -> np.ndarray:
    """
    2D Convolution을 INT8 정밀도로 수행한다.

    Args:
        input_map: 입력 특징 맵 (H, W), dtype=int8 또는 int32
        kernel:    3×3 가중치 커널, dtype=int8 또는 int32
        bias:      INT32 바이어스 스칼라
        pad:       패딩 폭
        stride:    스트라이드

    Returns:
        출력 특징 맵 (H_out, W_out), dtype=int8 (포화 적용)

    Note:
        내부 누산은 INT32로 수행하여 오버플로를 방지한다.
        최종 출력에만 INT8 포화를 적용한다.
    """
    h, w = input_map.shape
    k = kernel.shape[0]
    assert kernel.shape == (k, k), "커널은 정사각형이어야 합니다"

    # 출력 크기 계산
    h_out = (h + 2 * pad - k) // stride + 1
    w_out = (w + 2 * pad - k) // stride + 1
    assert h_out > 0 and w_out > 0, f"잘못된 파라미터: 출력 크기 {h_out}x{w_out}"

    # Zero Padding 적용
    padded = apply_zero_padding(input_map.astype(np.int32), pad)

    # 출력 배열 초기화
    output = np.zeros((h_out, w_out), dtype=np.int32)

    # Convolution 수행
    for r in range(h_out):
        for c in range(w_out):
            r_start = r * stride
            c_start = c * stride
            # INT32 누산
            acc = int(bias)
            for kr in range(k):
                for kc in range(k):
                    acc += int(padded[r_start + kr, c_start + kc]) * \
                           int(kernel[kr, kc])
            output[r, c] = saturate_int8(acc)

    return output.astype(np.int8)


# =============================================================================
# 테스트 케이스 정의
# =============================================================================
def get_test_cases():
    """
    Testbench와 동일한 테스트 케이스 정의를 반환한다.
    """
    test_cases = {
        'TC-01': {'H': 5, 'W': 5, 'K': 3, 'PAD': 0, 'STRIDE': 1,
                  'desc': '5×5 Valid Conv'},
        'TC-02': {'H': 5, 'W': 5, 'K': 3, 'PAD': 1, 'STRIDE': 1,
                  'desc': '5×5 Same Conv'},
        'TC-03': {'H': 5, 'W': 5, 'K': 3, 'PAD': 0, 'STRIDE': 2,
                  'desc': '5×5 Stride 2 Valid'},
        'TC-04': {'H': 5, 'W': 5, 'K': 3, 'PAD': 1, 'STRIDE': 2,
                  'desc': '5×5 Stride 2 Same'},
        'TC-05': {'H': 7, 'W': 7, 'K': 3, 'PAD': 1, 'STRIDE': 2,
                  'desc': '7×7 홀수 Stride 2'},
        'TC-06': {'H': 28, 'W': 28, 'K': 3, 'PAD': 1, 'STRIDE': 1,
                  'desc': '28×28 MNIST Same Conv'},
        'TC-07': {'H': 28, 'W': 28, 'K': 3, 'PAD': 0, 'STRIDE': 1,
                  'desc': '28×28 MNIST Valid Conv'},
        'TC-08': {'H': 28, 'W': 28, 'K': 3, 'PAD': 1, 'STRIDE': 2,
                  'desc': '28×28 MNIST Stride 2'},
    }
    return test_cases


# =============================================================================
# 테스트 이미지 생성
# =============================================================================
def make_test_image(H: int, W: int, pattern: str = 'sequential') -> np.ndarray:
    """
    테스트 이미지를 생성한다.

    Args:
        H, W: 이미지 크기
        pattern: 'sequential' (1~H*W) 또는 'random' 또는 'checkerboard'
    """
    if pattern == 'sequential':
        img = np.arange(1, H * W + 1, dtype=np.int32).reshape(H, W)
        # INT8 범위 초과 방지 (포화)
        img = np.clip(img, -128, 127).astype(np.int8)
    elif pattern == 'random':
        rng = np.random.default_rng(seed=42)
        img = rng.integers(-128, 127, size=(H, W), dtype=np.int8)
    elif pattern == 'checkerboard':
        img = np.zeros((H, W), dtype=np.int8)
        img[::2, ::2] = 1
        img[1::2, 1::2] = 1
    else:
        raise ValueError(f"지원하지 않는 패턴: {pattern}")
    return img


# =============================================================================
# 단위 가중치 생성
# =============================================================================
def make_unit_kernel(K: int) -> np.ndarray:
    """모든 값이 1인 K×K 단위 커널."""
    return np.ones((K, K), dtype=np.int8)


def make_identity_kernel(K: int) -> np.ndarray:
    """중앙이 1이고 나머지가 0인 항등 커널."""
    kernel = np.zeros((K, K), dtype=np.int8)
    kernel[K // 2, K // 2] = 1
    return kernel


# =============================================================================
# 출력 크기 계산
# =============================================================================
def calc_output_size(N: int, K: int, P: int, S: int) -> int:
    """출력 크기 공식: floor((N + 2P - K) / S) + 1"""
    return (N + 2 * P - K) // S + 1


# =============================================================================
# 패딩 마스킹 검증 (Corner Case)
# =============================================================================
def verify_padding_corner_cases(input_map, kernel, pad, stride):
    """
    패딩 Corner Case를 검증하고 결과를 출력한다.

    검증 항목:
    1. (0,0) 위치의 윈도우에서 패딩 부분이 0인지 확인
    2. (H-1, W-1) 위치의 윈도우에서 패딩 부분이 0인지 확인
    """
    H, W = input_map.shape
    H_out = calc_output_size(H, kernel.shape[0], pad, stride)
    W_out = calc_output_size(W, kernel.shape[1], pad, stride)

    print("\n=== Padding Corner Case 검증 ===")
    print(f"입력: {H}×{W}, 커널: {kernel.shape[0]}×{kernel.shape[1]}, "
          f"PAD: {pad}, STRIDE: {stride}")
    print(f"출력: {H_out}×{W_out}")

    # 패딩 적용
    padded = apply_zero_padding(input_map.astype(np.int32), pad)
    K = kernel.shape[0]

    # TC: (0,0) 위치 윈도우 검사
    r0, c0 = 0, 0  # 출력 좌표
    r_start, c_start = r0 * stride, c0 * stride
    win_00 = padded[r_start:r_start+K, c_start:c_start+K]
    print(f"\n출력 (0,0) 위치의 윈도우 (패딩 포함):")
    print(win_00)
    print(f"  상단 행: {win_00[0, :]} → {'OK (0이어야 함)' if all(win_00[0,:]==0) else 'ERROR'}")
    if pad > 0:
        print(f"  좌측 열: {win_00[:, 0]} → {'OK (0이어야 함)' if all(win_00[:,0]==0) else 'ERROR'}")

    # TC: (H_out-1, W_out-1) 위치 윈도우 검사
    r_last, c_last = H_out - 1, W_out - 1
    r_start, c_start = r_last * stride, c_last * stride
    win_last = padded[r_start:r_start+K, c_start:c_start+K]
    print(f"\n출력 ({r_last},{c_last}) 위치의 윈도우 (패딩 포함):")
    print(win_last)
    if pad > 0 and r_start + K > H + pad:
        print(f"  하단 행: {win_last[-1, :]} → {'OK (0이어야 함)' if all(win_last[-1,:]==0) else 'ERROR'}")
    if pad > 0 and c_start + K > W + pad:
        print(f"  우측 열: {win_last[:, -1]} → {'OK (0이어야 함)' if all(win_last[:,-1]==0) else 'ERROR'}")


# =============================================================================
# 파일 출력
# =============================================================================
def write_golden_file(output: np.ndarray, filename: str):
    """Golden 출력을 텍스트 파일로 저장한다 (한 줄에 값 하나)."""
    flat = output.flatten()
    with open(filename, 'w') as f:
        for val in flat:
            f.write(f"{int(val)}\n")
    print(f"Golden 데이터 저장: {filename} ({len(flat)} 픽셀)")


# =============================================================================
# 메인
# =============================================================================
def main():
    parser = argparse.ArgumentParser(description='Ch24 Padding/Stride Golden Model')
    parser.add_argument('--tc', type=str, default='TC-02',
                        help='테스트 케이스 (TC-01 ~ TC-08, 또는 all)')
    parser.add_argument('--pattern', type=str, default='sequential',
                        choices=['sequential', 'random', 'checkerboard'],
                        help='테스트 이미지 패턴')
    parser.add_argument('--kernel', type=str, default='unit',
                        choices=['unit', 'identity'],
                        help='테스트 커널 종류')
    parser.add_argument('--bias', type=int, default=0,
                        help='바이어스 값 (INT32)')
    parser.add_argument('--output_dir', type=str, default='.',
                        help='출력 파일 저장 디렉터리')
    parser.add_argument('--corner', action='store_true',
                        help='Corner Case 상세 검증 출력')
    args = parser.parse_args()

    test_cases = get_test_cases()
    os.makedirs(args.output_dir, exist_ok=True)

    if args.tc == 'all':
        tc_list = list(test_cases.keys())
    else:
        if args.tc not in test_cases:
            print(f"오류: 알 수 없는 테스트 케이스 {args.tc}")
            print(f"사용 가능: {', '.join(test_cases.keys())}")
            return
        tc_list = [args.tc]

    print("=" * 60)
    print("Ch24. Padding과 Stride 처리 - Python Golden Model")
    print("=" * 60)

    for tc_name in tc_list:
        tc = test_cases[tc_name]
        H, W, K, PAD, STRIDE = tc['H'], tc['W'], tc['K'], tc['PAD'], tc['STRIDE']
        desc = tc['desc']

        print(f"\n[{tc_name}] {desc}")
        print(f"  H={H}, W={W}, K={K}, PAD={PAD}, STRIDE={STRIDE}")

        # 입력 생성
        img = make_test_image(H, W, args.pattern)

        # 커널 생성
        if args.kernel == 'unit':
            kernel = make_unit_kernel(K)
        else:
            kernel = make_identity_kernel(K)

        # 출력 크기
        H_out = calc_output_size(H, K, PAD, STRIDE)
        W_out = calc_output_size(W, K, PAD, STRIDE)
        print(f"  출력: {H_out}×{W_out} = {H_out*W_out} 픽셀")

        # Convolution 수행
        output = conv2d_int8(img, kernel, args.bias, PAD, STRIDE)

        # 결과 출력
        print(f"  출력 행렬 (INT8):")
        print(output)

        # Corner Case 검증
        if args.corner:
            verify_padding_corner_cases(img, kernel, PAD, STRIDE)

        # 파일 저장
        fname = os.path.join(args.output_dir, f"expected_padding_stride.txt")
        write_golden_file(output, fname)

        # Testbench 기본 파일명 (TC-02용)
        if tc_name == 'TC-02':
            tb_fname = os.path.join(args.output_dir, "expected_padding_stride.txt")
            if fname != tb_fname:
                write_golden_file(output, tb_fname)

    print("\n" + "=" * 60)
    print("완료: Golden 데이터 파일이 생성되었습니다.")
    print("사용 방법:")
    print("  Vivado Simulator 실행 디렉터리에 expected_padding_stride.txt 복사")
    print("  tb_padding_stride.sv 실행 후 Pass/Fail 확인")
    print("=" * 60)


# =============================================================================
# 내장 검증 (모듈 직접 실행 시)
# =============================================================================
def run_self_test():
    """내장 자가 검증 테스트."""
    print("\n=== 내장 자가 검증 ===")

    # TC-02: 5×5 Same Conv
    img = np.array([
        [1,  2,  3,  4,  5],
        [6,  7,  8,  9, 10],
        [11, 12, 13, 14, 15],
        [16, 17, 18, 19, 20],
        [21, 22, 23, 24, 25]
    ], dtype=np.int8)
    kernel = np.ones((3, 3), dtype=np.int8)
    bias = 0

    # Same Conv: P=1, S=1
    out_same = conv2d_int8(img, kernel, bias, pad=1, stride=1)
    print("TC-02 (5×5 Same Conv, P=1, S=1):")
    print(out_same)
    assert out_same.shape == (5, 5), f"출력 크기 오류: {out_same.shape}"

    # Valid Conv: P=0, S=1
    out_valid = conv2d_int8(img, kernel, bias, pad=0, stride=1)
    print("\nTC-01 (5×5 Valid Conv, P=0, S=1):")
    print(out_valid)
    assert out_valid.shape == (3, 3), f"출력 크기 오류: {out_valid.shape}"

    # Stride 2: P=1, S=2
    out_stride2 = conv2d_int8(img, kernel, bias, pad=1, stride=2)
    print("\nTC-04 (5×5 Stride 2 Same, P=1, S=2):")
    print(out_stride2)
    assert out_stride2.shape == (3, 3), f"출력 크기 오류: {out_stride2.shape}"

    # 특정 픽셀 검증: (0,0) 위치는 좌상단 3픽셀 + 패딩 6픽셀 합산
    # win = [[0,0,0],[0,1,2],[0,6,7]], sum = 0+0+0+0+1+2+0+6+7 = 16
    expected_00 = saturate_int8(1 + 2 + 6 + 7)  # 패딩 제외 실제 합
    print(f"\n[검증] out_same[0,0] = {out_same[0,0]} (기댓값: {expected_00})")
    assert int(out_same[0, 0]) == expected_00, \
        f"(0,0) 픽셀 불일치: {out_same[0,0]} vs {expected_00}"

    print("\n[PASS] 내장 자가 검증 통과")


if __name__ == '__main__':
    run_self_test()
    main()
