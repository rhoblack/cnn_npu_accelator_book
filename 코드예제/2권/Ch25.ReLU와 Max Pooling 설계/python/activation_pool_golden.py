"""
activation_pool_golden.py
Chapter: 2권 Chapter 25 - ReLU와 Max Pooling 설계

설명:
  RTL Testbench(tb_activation_pool.sv)가 사용할 테스트 벡터와
  Golden Model 출력을 생성하는 Python 스크립트.

  처리 파이프라인 (RTL과 동일 순서):
    1. 28×28 INT8 Signed 입력 생성 (랜덤 또는 MNIST 샘플)
    2. 간이 3×3 Conv 시뮬레이션 (24비트 wide 결과)
    3. ReLU: max(0, x)
    4. Saturation: min(127, max(0, x))  (ReLU 이후 음수 없음)
    5. 2×2 Max Pooling (Stride 2): 14×14 출력

  출력 파일:
    test_vectors.hex  : 24비트 hex (784줄, 각 줄 6자리 hex)
    golden_output.hex : 8비트 hex  (196줄, 각 줄 2자리 hex)

사용법:
  python activation_pool_golden.py [--mnist] [--seed SEED]

  --mnist : MNIST 데이터셋에서 첫 번째 샘플 사용 (torchvision 필요)
  --seed  : 랜덤 시드 (기본 42)
"""

import argparse
import numpy as np

# ============================================================
# 설정
# ============================================================
WIDTH  = 28
HEIGHT = 28
FILTER_SIZE = 3
OUT_WIDTH  = WIDTH  // 2   # 14 (Stride 2 Pooling)
OUT_HEIGHT = HEIGHT // 2   # 14

# ============================================================
# 인수 파싱
# ============================================================
parser = argparse.ArgumentParser(description="Ch25 Golden Model Generator")
parser.add_argument("--mnist", action="store_true", help="MNIST 첫 샘플 사용")
parser.add_argument("--seed",  type=int, default=42, help="랜덤 시드")
args = parser.parse_args()

np.random.seed(args.seed)

# ============================================================
# 1. 입력 특징 맵 생성 (INT8 Signed, -128 ~ 127)
# ============================================================
if args.mnist:
    try:
        from torchvision.datasets import MNIST
        import torchvision.transforms as T
        ds = MNIST(root="./data", train=True, download=True,
                   transform=T.ToTensor())
        img, label = ds[0]
        # 0~1 float → -128~127 INT8 (중앙 기준)
        feature_map = (img.numpy()[0] * 255 - 128).astype(np.int8)
        print(f"[INFO] MNIST 샘플 로드 완료, label={label}")
    except ImportError:
        print("[WARN] torchvision 없음 → 랜덤 생성")
        feature_map = np.random.randint(-128, 128, (HEIGHT, WIDTH), dtype=np.int8)
else:
    # 음수/양수 혼합 + 극단값 포함 랜덤 맵
    feature_map = np.random.randint(-128, 128, (HEIGHT, WIDTH), dtype=np.int8)
    # 경계값 주입 (검증 강화)
    feature_map[0, 0]   = -128
    feature_map[0, 1]   = -1
    feature_map[1, 0]   = 0
    feature_map[1, 1]   = 127

print(f"[INFO] 입력 맵 형태: {feature_map.shape}, dtype={feature_map.dtype}")
print(f"[INFO] 입력 범위: min={feature_map.min()}, max={feature_map.max()}")

# ============================================================
# 2. 간이 3×3 Conv 시뮬레이션 (Same Padding, Stride 1)
#    교육용 고정 필터: 균일 가중치 필터 (8, 8, ..., 8) × 9 = 72 최대
#    실제 훈련된 가중치를 사용하려면 weight.npy 로드로 교체
# ============================================================
# 고정 필터 (INT8): 3×3 = 9개 가중치
KERNEL = np.array([
    [ 1,  2,  1],
    [ 2,  4,  2],
    [ 1,  2,  1]
], dtype=np.int8)

# Same Padding: 1픽셀 zero padding
padded = np.pad(feature_map.astype(np.int32), 1, mode='constant', constant_values=0)

# Conv 연산 (int32 누산 → 24비트 표현 범위 내)
conv_result = np.zeros((HEIGHT, WIDTH), dtype=np.int32)
for r in range(HEIGHT):
    for c in range(WIDTH):
        window = padded[r:r+FILTER_SIZE, c:c+FILTER_SIZE].astype(np.int32)
        conv_result[r, c] = int(np.sum(window * KERNEL.astype(np.int32)))

print(f"[INFO] Conv 결과 범위: min={conv_result.min()}, max={conv_result.max()}")

# 24비트 signed 클리핑 (RTL 표현 범위와 동일)
INT24_MAX =  (1 << 23) - 1   #  8388607
INT24_MIN = -(1 << 23)       # -8388608
conv_result = np.clip(conv_result, INT24_MIN, INT24_MAX)

# ============================================================
# 3. ReLU: max(0, x)
# ============================================================
relu_result = np.maximum(0, conv_result)
print(f"[INFO] ReLU 후 범위: min={relu_result.min()}, max={relu_result.max()}")

# ============================================================
# 4. Saturation: INT8 unsigned [0, 127] 클리핑
# ============================================================
sat_result = np.clip(relu_result, 0, 127).astype(np.uint8)
print(f"[INFO] Saturation 후 범위: min={sat_result.min()}, max={sat_result.max()}")

# ============================================================
# 5. 2×2 Max Pooling (Stride 2)
# ============================================================
pool_result = np.zeros((OUT_HEIGHT, OUT_WIDTH), dtype=np.uint8)
for r in range(OUT_HEIGHT):
    for c in range(OUT_WIDTH):
        window = sat_result[r*2:r*2+2, c*2:c*2+2]
        pool_result[r, c] = int(np.max(window))

print(f"[INFO] Pooling 결과 형태: {pool_result.shape}")
print(f"[INFO] Pooling 범위: min={pool_result.min()}, max={pool_result.max()}")

# ============================================================
# 6. 테스트 벡터 파일 저장 (24비트 hex, 스트림 순서: 행 우선)
# ============================================================
def to_hex24_signed(val):
    """24비트 signed 값을 6자리 hex 문자열로 변환 (2의 보수)."""
    if val < 0:
        val = val + (1 << 24)
    return f"{val & 0xFFFFFF:06X}"

with open("test_vectors.hex", "w") as f:
    for r in range(HEIGHT):
        for c in range(WIDTH):
            f.write(to_hex24_signed(int(conv_result[r, c])) + "\n")

print("[INFO] test_vectors.hex 저장 완료 (784 줄, 24비트 hex)")

# ============================================================
# 7. Golden Output 파일 저장 (8비트 hex, 스트림 순서: 행 우선)
# ============================================================
with open("golden_output.hex", "w") as f:
    for r in range(OUT_HEIGHT):
        for c in range(OUT_WIDTH):
            f.write(f"{int(pool_result[r, c]):02X}\n")

print("[INFO] golden_output.hex 저장 완료 (196 줄, 8비트 hex)")

# ============================================================
# 8. 검증 요약 출력
# ============================================================
print("\n" + "="*60)
print("Golden Model 요약")
print("="*60)
print(f"  입력 크기       : {HEIGHT}×{WIDTH} (INT8 signed)")
print(f"  Conv 필터       : 3×3 고정 Laplacian-like 커널")
print(f"  ReLU 후 0 비율  : {(relu_result==0).sum()}/{HEIGHT*WIDTH} "
      f"({100*(relu_result==0).mean():.1f}%)")
print(f"  Saturation 발생 : {(conv_result > 127).sum()} 픽셀 (127로 고정)")
print(f"  Pool 출력 크기  : {OUT_HEIGHT}×{OUT_WIDTH}")
print(f"  Pool 출력 평균  : {pool_result.mean():.2f}")
print("="*60)

# ============================================================
# 9. 선택: 시각화 (matplotlib 있을 경우)
# ============================================================
try:
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 2, figsize=(10, 8))
    axes[0, 0].imshow(feature_map, cmap='RdBu_r', vmin=-128, vmax=127)
    axes[0, 0].set_title("입력 (INT8 Signed)")
    axes[0, 1].imshow(conv_result, cmap='RdBu_r')
    axes[0, 1].set_title("Conv 결과 (INT24)")
    axes[1, 0].imshow(sat_result, cmap='Blues', vmin=0, vmax=127)
    axes[1, 0].set_title("ReLU + Saturation (UINT8)")
    axes[1, 1].imshow(pool_result, cmap='Blues', vmin=0, vmax=127)
    axes[1, 1].set_title("2×2 Max Pooling 출력 (14×14)")
    for ax in axes.flat:
        ax.axis('off')
    plt.tight_layout()
    plt.savefig("activation_pool_visualization.png", dpi=100, bbox_inches='tight')
    plt.close()
    print("[INFO] 시각화 저장: activation_pool_visualization.png")
except ImportError:
    print("[INFO] matplotlib 없음 → 시각화 건너뜀")

print("\n[DONE] Golden Model 생성 완료")
