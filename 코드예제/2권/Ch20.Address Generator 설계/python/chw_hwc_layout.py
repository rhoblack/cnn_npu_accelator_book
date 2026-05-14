"""
chw_hwc_layout.py — CHW / HWC 메모리 레이아웃 비교 시각화
2권 Chapter 20: Address Generator 설계 (섹션 20.2)

기능:
  - CHW와 HWC 레이아웃 주소 계산 비교
  - 동일 픽셀(c, h, w)에 대한 메모리 주소 차이 확인
  - Weight BRAM 주소 생성 패턴 (Filter × Channel × Kernel)
  - Burst 연속성 분석
"""

# =============================================================================
# 1. CHW vs HWC 주소 계산
# =============================================================================
def chw_addr(c, h, w, C, H, W):
    """CHW 레이아웃: addr = c*(H*W) + h*W + w"""
    return c * (H * W) + h * W + w

def hwc_addr(c, h, w, C, H, W):
    """HWC 레이아웃: addr = h*(W*C) + w*C + c"""
    return h * (W * C) + w * C + c

print("=" * 60)
print("CHW vs HWC 주소 계산 비교")
print("=" * 60)

C, H, W = 3, 4, 4
print(f"\nFeature Map: C={C}, H={H}, W={W}")
print(f"\n{'픽셀(c,h,w)':<15} {'CHW 주소':>10} {'HWC 주소':>10}")
print("-" * 40)
for c in range(C):
    for h in range(H):
        for w in range(W):
            chw = chw_addr(c, h, w, C, H, W)
            hwc = hwc_addr(c, h, w, C, H, W)
            if (h, w) in [(0, 0), (0, 1), (1, 0), (H-1, W-1)]:
                print(f"({c},{h},{w}){'':<10} {chw:>10} {hwc:>10}")

# 특정 픽셀 예시
c, h, w = 2, 5, 3
C, H, W = 3, 8, 8
print(f"\n교재 예시: C={C}, H={H}, W={W}, 픽셀=(c={c},h={h},w={w})")
print(f"CHW 주소: {c}*({H}*{W}) + {h}*{W} + {w} = {chw_addr(c,h,w,C,H,W)}")
print(f"HWC 주소: {h}*({W}*{C}) + {w}*{C} + {c} = {hwc_addr(c,h,w,C,H,W)}")

# =============================================================================
# 2. Weight BRAM 주소 패턴 (Filter × Channel × Kernel)
# =============================================================================
print("\n" + "=" * 60)
print("Weight BRAM 주소 패턴 — Filter × Channel × Kernel")
print("=" * 60)

N_FILTERS = 8
IN_CH     = 3
K         = 3

print(f"\nN_FILTERS={N_FILTERS}, IN_CH={IN_CH}, K={K}")
print(f"총 Weight 수: {N_FILTERS}×{IN_CH}×{K}×{K} = {N_FILTERS*IN_CH*K*K}")
print(f"\n{'f':>3} {'c':>3} {'kr':>3} {'kc':>3} {'weight_addr':>12}")
print("-" * 35)
for f in range(min(N_FILTERS, 2)):     # 필터 0~1만 출력
    for c in range(IN_CH):
        for kr in range(K):
            for kc in range(K):
                addr = f*(IN_CH*K*K) + c*(K*K) + kr*K + kc
                label = f" ← 필터{f} CH{c} 커널({kr},{kc})"
                print(f"{f:>3} {c:>3} {kr:>3} {kc:>3} {addr:>12}{label}")
        print()

# MNIST 단순화 (IN_CH=1)
print("\nMNIST 단순화 (IN_CH=1):")
IN_CH_MNIST = 1
for f in range(N_FILTERS):
    addr_start = f * K * K
    addr_end   = addr_start + K*K - 1
    print(f"  필터{f}: 주소 {addr_start:>2}~{addr_end:>2}")

# =============================================================================
# 3. Burst 연속성 분석
# =============================================================================
print("\n" + "=" * 60)
print("Burst 주소 연속성 분석")
print("=" * 60)

IN_W, IN_H = 28, 28
K_BURST, STRIDE, PAD = 3, 1, 0
N_FILTERS_BURST = 1  # 필터 1개 기준

OUT_W_B = (IN_W - K_BURST + 2*PAD) // STRIDE + 1
OUT_H_B = (IN_H - K_BURST + 2*PAD) // STRIDE + 1

# 표준 루프 (cy → cx → kr → kc)
print("\n표준 루프 처음 20개 fmap_addr:")
addrs_std = []
for cy in range(OUT_H_B):
    for cx in range(OUT_W_B):
        for kr in range(K_BURST):
            for kc in range(K_BURST):
                cy_g = cy * STRIDE + kr - PAD
                cx_g = cx * STRIDE + kc - PAD
                is_pad = cy_g<0 or cy_g>=IN_H or cx_g<0 or cx_g>=IN_W
                a = -1 if is_pad else cy_g * IN_W + cx_g
                addrs_std.append(a)

for i, a in enumerate(addrs_std[:20]):
    diff = (addrs_std[i] - addrs_std[i-1]) if i > 0 else 0
    cont = "(연속)" if diff == 1 else f"(점프 {diff:+d})"
    print(f"  [{i:>3}] addr={a:>4}  {cont}")

# 재배열 루프 (cy → kr → cx → kc)
print("\n재배열 루프 처음 20개 fmap_addr (cy → kr → cx → kc):")
addrs_reorder = []
for cy in range(OUT_H_B):
    for kr in range(K_BURST):        # kr을 cx 바깥으로 이동
        for cx in range(OUT_W_B):
            for kc in range(K_BURST):
                cy_g = cy * STRIDE + kr - PAD
                cx_g = cx * STRIDE + kc - PAD
                is_pad = cy_g<0 or cy_g>=IN_H or cx_g<0 or cx_g>=IN_W
                a = -1 if is_pad else cy_g * IN_W + cx_g
                addrs_reorder.append(a)

for i, a in enumerate(addrs_reorder[:20]):
    diff = (addrs_reorder[i] - addrs_reorder[i-1]) if i > 0 else 0
    cont = "(연속)" if diff == 1 else f"(점프 {diff:+d})"
    print(f"  [{i:>3}] addr={a:>4}  {cont}")

# 연속 구간 최대 길이 측정
def max_burst_len(addrs):
    max_len, cur_len = 1, 1
    for i in range(1, len(addrs)):
        if addrs[i] != -1 and addrs[i-1] != -1 and addrs[i] - addrs[i-1] == 1:
            cur_len += 1
            max_len = max(max_len, cur_len)
        else:
            cur_len = 1
    return max_len

max_std     = max_burst_len(addrs_std)
max_reorder = max_burst_len(addrs_reorder)
print(f"\n표준 루프 최대 연속 Burst 길이: {max_std}")
print(f"재배열 루프 최대 연속 Burst 길이: {max_reorder}")
print(f"Burst 효율 개선: {max_reorder / max_std:.1f}배")
print(f"(이론값: OUT_W = {OUT_W_B}배)")
