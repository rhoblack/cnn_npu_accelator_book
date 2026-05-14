"""
mini_pipeline_expected.py — Part 4 미니 파이프라인 기대값 생성
2권 Chapter 21: Part 4 중간 통합 검증 마일스톤

기능:
  - MNIST 28×28 랜덤 Feature Map 생성
  - Sobel X 커널 (테스트용 Weight)
  - 첫 번째 출력 행(26픽셀) Conv 결과 계산 (INT32)
  - 결과를 .mem 파일 및 .txt 파일로 저장

출력 파일:
  - fmap_data.mem      : Feature Map 데이터 (.mem 형식, $readmemh 호환)
  - weight_data.mem    : Weight 데이터 (.mem 형식)
  - expected_out.txt   : 기대 Conv 결과 (INT32, 줄 단위)
"""

import numpy as np
import os

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))

# =============================================================================
# 파라미터
# =============================================================================
IN_W   = 28
IN_H   = 28
K      = 3
STRIDE = 1
PAD    = 0
N_FILTERS = 8

OUT_W = (IN_W - K + 2*PAD) // STRIDE + 1  # 26
OUT_H = (IN_H - K + 2*PAD) // STRIDE + 1  # 26

SEED = 42
rng  = np.random.default_rng(SEED)

# =============================================================================
# Feature Map 생성 (INT8, 0~127)
# =============================================================================
fmap = rng.integers(0, 128, size=(IN_H, IN_W), dtype=np.int8)

# =============================================================================
# Weight 생성 — Sobel X 커널 × 8 필터 (교육용 고정)
# =============================================================================
# Filter 0: Sobel X
sobel_x = np.array([-1, 0, 1, -2, 0, 2, -1, 0, 1], dtype=np.int8).reshape(3, 3)
# Filter 1~7: 랜덤
weights = np.zeros((N_FILTERS, K, K), dtype=np.int8)
weights[0] = sobel_x
for f in range(1, N_FILTERS):
    weights[f] = rng.integers(-64, 64, size=(K, K), dtype=np.int8)

# =============================================================================
# Conv 기대값 계산 (INT32, Valid Conv, Stride=1, PAD=0)
# =============================================================================
expected_output = np.zeros((N_FILTERS, OUT_H, OUT_W), dtype=np.int32)

for f in range(N_FILTERS):
    for cy in range(OUT_H):
        for cx in range(OUT_W):
            acc = np.int32(0)
            for kr in range(K):
                for kc in range(K):
                    acc += np.int32(weights[f, kr, kc]) * np.int32(fmap[cy+kr, cx+kc])
            expected_output[f, cy, cx] = acc

# =============================================================================
# 통계 출력
# =============================================================================
print(f"Feature Map 크기: {IN_H}×{IN_W}")
print(f"Weight 크기: {N_FILTERS}×{K}×{K}")
print(f"출력 크기: {N_FILTERS}×{OUT_H}×{OUT_W} = {N_FILTERS*OUT_H*OUT_W}개")
print(f"\n첫 번째 행 (f=0, cy=0):")
print(f"  최솟값: {int(expected_output[0,0,:].min())}")
print(f"  최댓값: {int(expected_output[0,0,:].max())}")
print(f"  첫 5개: {[int(v) for v in expected_output[0,0,:5]]}")

# =============================================================================
# .mem 파일 저장 ($readmemh 형식 — 16진수)
# =============================================================================
def save_mem_hex(filename, data_1d):
    """각 데이터를 16진수 2자리로 저장 (INT8 → uint8로 변환)"""
    path = os.path.join(OUTPUT_DIR, filename)
    with open(path, 'w') as f:
        for v in data_1d:
            f.write(f"{int(v) & 0xFF:02X}\n")
    print(f"저장: {path} ({len(data_1d)} 항목)")

def save_int32_txt(filename, data_1d):
    """INT32 값을 10진수로 저장"""
    path = os.path.join(OUTPUT_DIR, filename)
    with open(path, 'w') as f:
        for v in data_1d:
            f.write(f"{int(v)}\n")
    print(f"저장: {path} ({len(data_1d)} 항목)")

# Feature Map: 행 우선 1D
save_mem_hex("fmap_data.mem", fmap.flatten())

# Weight: 필터 × kr × kc 순서
save_mem_hex("weight_data.mem", weights.flatten())

# 기대값: 필터 × cy × cx 순서 (INT32)
save_int32_txt("expected_out.txt", expected_output.flatten())

# 첫 행만 별도 저장 (빠른 시뮬레이션 검증용)
save_int32_txt("expected_row0_f0.txt", expected_output[0, 0, :])  # Filter0, Row0

print(f"\n생성 완료: {N_FILTERS*OUT_H*OUT_W}개 기대값")
print("Vivado 시뮬레이션에서 $readmemh로 .mem 파일 로드 가능")
