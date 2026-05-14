"""
gen_addr_expected.py — CNN Address Generator 기대값 생성
2권 Chapter 20: Address Generator 설계

기능:
  - Feature Map, Weight, Output 주소 시퀀스 생성
  - Stride, Padding 반영
  - Filter Loop, Channel Loop (채널=1 교육용)
  - 생성된 파일을 Vivado $fscanf로 읽어 RTL 검증에 활용

출력 파일:
  - addr_fmap.txt    : Feature Map 주소 (-1 = 패딩 영역)
  - addr_weight.txt  : Weight 주소
  - addr_output.txt  : Output 주소 (커널 마지막에만 유효)
  - addr_is_pad.txt  : 패딩 영역 여부 (0/1)
"""

import numpy as np
import os

# =============================================================================
# 파라미터
# =============================================================================
IN_W      = 28
IN_H      = 28
K         = 3
STRIDE    = 1
PAD       = 0
N_FILTERS = 8
IN_CH     = 1

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))

# =============================================================================
# 출력 크기 계산
# =============================================================================
OUT_W = (IN_W - K + 2*PAD) // STRIDE + 1   # 26
OUT_H = (IN_H - K + 2*PAD) // STRIDE + 1   # 26

total_cycles = N_FILTERS * OUT_H * OUT_W * K * K
print(f"파라미터: IN={IN_H}×{IN_W}, K={K}, STRIDE={STRIDE}, PAD={PAD}")
print(f"출력 크기: OUT={OUT_H}×{OUT_W}")
print(f"총 사이클: {total_cycles}")

# =============================================================================
# 주소 시퀀스 생성
# =============================================================================
fmap_addrs   = []
weight_addrs = []
output_addrs = []
is_pad_flags = []

for f in range(N_FILTERS):
    for cy in range(OUT_H):
        for cx in range(OUT_W):
            for kr in range(K):
                for kc in range(K):
                    cy_global = cy * STRIDE + kr - PAD
                    cx_global = cx * STRIDE + kc - PAD
                    is_pad = (cy_global < 0 or cy_global >= IN_H or
                               cx_global < 0 or cx_global >= IN_W)

                    fmap_addr   = -1 if is_pad else (cy_global * IN_W + cx_global)
                    weight_addr = f * K * K + kr * K + kc
                    output_addr = f * OUT_H * OUT_W + cy * OUT_W + cx

                    fmap_addrs.append(fmap_addr)
                    weight_addrs.append(weight_addr)
                    output_addrs.append(output_addr)
                    is_pad_flags.append(1 if is_pad else 0)

# =============================================================================
# 파일 저장
# =============================================================================
def save_file(name, vals):
    path = os.path.join(OUTPUT_DIR, name)
    with open(path, 'w') as f:
        for v in vals:
            f.write(f"{int(v)}\n")
    print(f"저장: {path} ({len(vals)} 줄)")

save_file("addr_fmap.txt",   fmap_addrs)
save_file("addr_weight.txt", weight_addrs)
save_file("addr_output.txt", output_addrs)
save_file("addr_is_pad.txt", is_pad_flags)

# =============================================================================
# 검증 통계
# =============================================================================
pad_count = sum(is_pad_flags)
print(f"\n패딩 영역 접근: {pad_count}회")
print(f"실제 BRAM 접근: {total_cycles - pad_count}회")

# 첫 9개 주소 출력 (첫 번째 출력 픽셀)
print("\n첫 번째 출력 픽셀 (f=0, cy=0, cx=0) 주소:")
print(f"{'idx':>4} | {'fmap':>6} | {'weight':>6} | {'output':>6} | {'is_pad':>6}")
print("-" * 40)
for i in range(K*K):
    print(f"{i:>4} | {fmap_addrs[i]:>6} | {weight_addrs[i]:>6} | {output_addrs[i]:>6} | {is_pad_flags[i]:>6}")

print(f"\n생성 완료: {total_cycles}개 주소 시퀀스")
