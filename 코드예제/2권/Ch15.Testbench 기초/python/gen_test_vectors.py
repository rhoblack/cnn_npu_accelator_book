#!/usr/bin/env python3
"""
gen_test_vectors.py
CNN NPU RTL 검증용 테스트 벡터 생성 스크립트
2권 Chapter 15 — Testbench 기초

생성 파일:
  mac_input_a.mem    — MAC 입력 A (INT8, 부호 있음)
  mac_input_b.mem    — MAC 입력 B (INT8, 부호 있음)
  mac_expected.mem   — MAC 기대 출력 (INT16, 부호 있음)
  conv_input.mem     — 3x3 Convolution 입력 픽셀 (INT8)
  conv_weight.mem    — 3x3 Convolution 가중치 (INT8)
  conv_expected.mem  — Convolution 기대 출력 (INT32)
"""

import numpy as np
from pathlib import Path

# ─────────────────────────────────────────────────────────────────────────────
# 유틸리티 함수
# ─────────────────────────────────────────────────────────────────────────────
def to_unsigned(val: int, bits: int) -> int:
    """부호 있는 정수를 비트 폭에 맞는 양수 값으로 변환 (2의 보수)"""
    if val < 0:
        return val + (1 << bits)
    return val


def save_mem(data: np.ndarray, filename: str, bits: int = 8) -> None:
    """numpy 배열을 .mem 파일로 저장 (16진수, 1값/줄)"""
    hex_digits = bits // 4
    path = Path(filename)
    with open(path, 'w') as f:
        for val in data.flat:
            u_val = to_unsigned(int(val), bits)
            f.write(f"{u_val:0{hex_digits}X}\n")
    print(f"[저장] {path} ({len(data.flat)}개, {bits}비트)")


def load_mem(filename: str, bits: int = 8, signed: bool = True) -> np.ndarray:
    """$readmemh 형식 .mem 파일 로드"""
    with open(filename, 'r') as f:
        lines = [l.strip() for l in f if l.strip() and not l.strip().startswith('//')]
    values = [int(l, 16) for l in lines]
    arr = np.array(values, dtype=np.int64)
    if signed:
        mask = 1 << (bits - 1)
        arr = np.where(arr >= mask, arr - (1 << bits), arr)
    return arr


# ─────────────────────────────────────────────────────────────────────────────
# MAC Unit 테스트 벡터 생성
# ─────────────────────────────────────────────────────────────────────────────
def gen_mac_vectors(n_tests: int = 100, seed: int = 42) -> None:
    """MAC Unit 검증용 벡터 생성: a * b = expected (INT8 × INT8 → INT16)"""
    rng = np.random.default_rng(seed)

    a = rng.integers(-128, 128, size=n_tests, dtype=np.int8)
    b = rng.integers(-128, 128, size=n_tests, dtype=np.int8)
    expected = a.astype(np.int32) * b.astype(np.int32)  # INT16 범위 내

    # 경계 케이스 추가
    a = np.append(a, np.array([-128, 127, 0, -1, 1], dtype=np.int8))
    b = np.append(b, np.array([-128, 127, 0, -1, 1], dtype=np.int8))
    expected = np.append(expected, a[-5:].astype(np.int32) * b[-5:].astype(np.int32))

    save_mem(a,        'mac_input_a.mem',  8)
    save_mem(b,        'mac_input_b.mem',  8)
    save_mem(expected, 'mac_expected.mem', 16)

    print(f"MAC 테스트 벡터 생성: {len(a)}개")
    print(f"  A 범위: [{a.min()}, {a.max()}]")
    print(f"  B 범위: [{b.min()}, {b.max()}]")
    print(f"  기대값 범위: [{expected.min()}, {expected.max()}]")


# ─────────────────────────────────────────────────────────────────────────────
# 3×3 Convolution 테스트 벡터 생성
# ─────────────────────────────────────────────────────────────────────────────
def gen_conv_vectors(n_tests: int = 20, seed: int = 123) -> None:
    """3x3 Convolution 검증용 벡터 생성"""
    rng = np.random.default_rng(seed)
    kernel_sq = 9

    pixels   = rng.integers(-128, 128, size=(n_tests, kernel_sq), dtype=np.int8)
    weights  = rng.integers(-128, 128, size=(n_tests, kernel_sq), dtype=np.int8)
    expected = np.sum(
        pixels.astype(np.int32) * weights.astype(np.int32), axis=1
    )  # INT32 부분합

    # 파일 저장 (모든 테스트를 순서대로 flatten)
    save_mem(pixels.flatten(),  'conv_input.mem',    8)
    save_mem(weights.flatten(), 'conv_weight.mem',   8)
    save_mem(expected,          'conv_expected.mem', 32)

    print(f"\n3×3 Convolution 테스트 벡터 생성: {n_tests}개")
    print(f"  부분합 범위: [{expected.min()}, {expected.max()}]")

    # 검증: Python 계산 확인
    print("\n처음 3개 테스트 확인:")
    for i in range(3):
        p = pixels[i].astype(np.int32)
        w = weights[i].astype(np.int32)
        psum = np.sum(p * w)
        print(f"  test[{i}]: psum = {psum} (기대: {expected[i]})")


# ─────────────────────────────────────────────────────────────────────────────
# 결과 비교 함수
# ─────────────────────────────────────────────────────────────────────────────
def compare_results(expected_file: str, actual_file: str,
                    bits: int = 16, tolerance: int = 1) -> bool:
    """RTL 출력과 Python 기대값 비교"""
    expected = load_mem(expected_file, bits)
    actual   = load_mem(actual_file,   bits)

    if len(expected) != len(actual):
        print(f"[ERROR] 길이 불일치: expected={len(expected)}, actual={len(actual)}")
        return False

    mismatch = 0
    for i, (e, a) in enumerate(zip(expected, actual)):
        diff = abs(int(a) - int(e))
        if diff > tolerance:
            print(f"[FAIL] index={i}: expected={e}, actual={a}, diff={a-e}")
            mismatch += 1

    total = len(expected)
    print(f"\n비교 결과: {total}개 중 {mismatch}개 불일치 (허용 오차 ±{tolerance} LSB)")
    if mismatch == 0:
        print("결과: PASS")
    else:
        print(f"결과: FAIL ({mismatch}개 오류)")
    return mismatch == 0


# ─────────────────────────────────────────────────────────────────────────────
# 메인 실행
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 50)
    print("CNN NPU RTL 검증 테스트 벡터 생성")
    print("=" * 50)

    gen_mac_vectors(n_tests=100, seed=42)
    gen_conv_vectors(n_tests=20,  seed=123)

    print("\n생성 완료. Vivado 시뮬레이션 후 compare_results()로 결과 검증.")
    print("사용 예:")
    print('  compare_results("mac_expected.mem", "rtl_mac_output.mem", bits=16)')
