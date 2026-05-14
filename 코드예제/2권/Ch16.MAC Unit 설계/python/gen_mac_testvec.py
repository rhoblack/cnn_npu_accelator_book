"""
gen_mac_testvec.py — MAC Unit 테스트 벡터 생성
2권 Chapter 16: MAC Unit 설계

기능:
  - 랜덤 INT8 signed 입력 (a, b) 생성
  - 기대 누산 결과 (a * b) 계산
  - 결과를 .txt 파일로 저장
    -> mac_input_a.txt, mac_input_b.txt, mac_expected.txt
  - Vivado Simulator에서 $fscanf로 읽기 가능한 형식

사용법:
  python gen_mac_testvec.py
  (결과 파일을 Vivado 시뮬레이션 작업 디렉토리에 복사)
"""

import numpy as np
import os

# =============================================================================
# 설정
# =============================================================================
N_TEST   = 20        # 테스트 벡터 수
SEED     = 42        # 재현 가능한 난수 시드
DATA_W   = 8         # INT8
ACC_W    = 32        # INT32 누산기

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))

# =============================================================================
# 난수 생성
# =============================================================================
rng = np.random.default_rng(SEED)

# INT8 signed 범위: -128 ~ 127
a_vals = rng.integers(-128, 128, size=N_TEST, dtype=np.int8)
b_vals = rng.integers(-128, 128, size=N_TEST, dtype=np.int8)

# 단일 MAC (a * b) 기대값 — INT32 누산
expected = a_vals.astype(np.int32) * b_vals.astype(np.int32)

# =============================================================================
# 결과 출력 (터미널)
# =============================================================================
print("=" * 60)
print(f"MAC Unit 테스트 벡터 생성 (N={N_TEST}, seed={SEED})")
print("=" * 60)
print(f"{'Idx':>4} | {'A':>6} | {'B':>6} | {'Expected (A×B)':>16}")
print("-" * 40)
for i in range(N_TEST):
    print(f"{i:>4} | {int(a_vals[i]):>6} | {int(b_vals[i]):>6} | {int(expected[i]):>16}")
print("=" * 60)

# =============================================================================
# 파일 저장
# =============================================================================
def save_int_file(filename, values):
    """정수 값을 줄 단위로 저장 (Vivado $fscanf 호환)"""
    filepath = os.path.join(OUTPUT_DIR, filename)
    with open(filepath, 'w') as f:
        for v in values:
            f.write(f"{int(v)}\n")
    print(f"저장: {filepath}")

save_int_file("mac_input_a.txt",  a_vals)
save_int_file("mac_input_b.txt",  b_vals)
save_int_file("mac_expected.txt", expected)

# =============================================================================
# 추가: 3×3 Convolution 전체 누산 테스트 벡터
# =============================================================================
print("\n--- 3×3 Convolution 누산 검증 ---")
N_CONV = 5  # Conv 샘플 수

conv_w = rng.integers(-128, 128, size=(N_CONV, 9), dtype=np.int8)
conv_x = rng.integers(0, 256, size=(N_CONV, 9), dtype=np.uint8)

# Python: 9번 누산
conv_expected = np.zeros(N_CONV, dtype=np.int32)
for i in range(N_CONV):
    for k in range(9):
        conv_expected[i] += np.int32(conv_w[i, k]) * np.int32(conv_x[i, k])

print(f"{'Idx':>4} | {'Expected Acc':>16}")
print("-" * 25)
for i in range(N_CONV):
    print(f"{i:>4} | {int(conv_expected[i]):>16}")

save_int_file("conv3x3_expected.txt", conv_expected)

# Weight와 입력 저장 (행렬 형태)
filepath_w = os.path.join(OUTPUT_DIR, "conv3x3_weights.txt")
filepath_x = os.path.join(OUTPUT_DIR, "conv3x3_inputs.txt")

with open(filepath_w, 'w') as fw, open(filepath_x, 'w') as fx:
    for i in range(N_CONV):
        fw.write(" ".join(str(int(v)) for v in conv_w[i]) + "\n")
        fx.write(" ".join(str(int(v)) for v in conv_x[i]) + "\n")

print(f"저장: {filepath_w}")
print(f"저장: {filepath_x}")

# =============================================================================
# 검증 요약
# =============================================================================
print("\n=== 생성 완료 ===")
print(f"단일 MAC 테스트 벡터: {N_TEST}개")
print(f"3×3 Conv 테스트 벡터: {N_CONV}개")
print("\n다음 단계:")
print("  1. 생성된 .txt 파일을 Vivado 시뮬레이션 작업 디렉토리에 복사")
print("  2. Vivado에서 tb_mac_unit.sv 실행")
print("  3. ALL N TESTS PASSED 확인")
