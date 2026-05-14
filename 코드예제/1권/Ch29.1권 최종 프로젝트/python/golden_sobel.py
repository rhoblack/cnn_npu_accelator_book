"""
golden_sobel.py
역할: 8x8 테스트 이미지에 Sobel 필터를 적용하고
      입력/기대 출력 파일을 생성한다.
      SystemVerilog Testbench (tb_sobel_fileio.sv)에서 File I/O로 사용한다.

1권 Chapter 29 -- 1권 최종 프로젝트 (Level 3)

사용법:
    python golden_sobel.py

출력 파일:
    input_pixels.txt   -- AXI4-Stream 입력 시퀀스 (tuser tlast pixel)
    expected_sobel.txt -- 기대 출력 (에지 강도, 16진수)

의존성:
    numpy (pip install numpy)

Sobel 알고리즘:
    Gx = [[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]
    Gy = [[-1, -2, -1], [0, 0, 0], [1, 2, 1]]
    G  = |Gx| + |Gy|  (L1 norm), saturate to 255
    경계 픽셀 (row=0, col=0, row=H-1, col=W-1): 출력 = 0
"""

import sys
import numpy as np

# ---------------------------------------------------------------------------
# 이미지 크기 설정
# ---------------------------------------------------------------------------
IMG_W = 8
IMG_H = 8


def sobel_golden(img: np.ndarray) -> np.ndarray:
    """
    Manhattan 근사 Sobel 필터 (하드웨어 구현과 동일한 공식)
    G = |Gx| + |Gy|, 경계 픽셀은 0
    반환: uint8 배열 (HxW)
    """
    H, W = img.shape
    out = np.zeros((H, W), dtype=np.uint8)

    Kx = np.array([[-1, 0, 1],
                   [-2, 0, 2],
                   [-1, 0, 1]], dtype=np.int32)
    Ky = np.array([[-1, -2, -1],
                   [ 0,  0,  0],
                   [ 1,  2,  1]], dtype=np.int32)

    for r in range(1, H - 1):
        for c in range(1, W - 1):
            window = img[r-1:r+2, c-1:c+2].astype(np.int32)
            gx = int(np.sum(window * Kx))
            gy = int(np.sum(window * Ky))
            g  = abs(gx) + abs(gy)
            out[r, c] = min(255, g)

    return out


def main():
    # -----------------------------------------------------------------------
    # 테스트 이미지 생성 (그라디언트 패턴)
    # -----------------------------------------------------------------------
    np.random.seed(42)
    img = np.zeros((IMG_H, IMG_W), dtype=np.uint8)
    for r in range(IMG_H):
        for c in range(IMG_W):
            img[r, c] = min(255, r * 20 + c * 10)

    print(f"입력 이미지 ({IMG_H}x{IMG_W}):")
    print(img)

    # -----------------------------------------------------------------------
    # Sobel 골든 모델 적용
    # -----------------------------------------------------------------------
    expected = sobel_golden(img)

    print(f"\nSobel 기대 출력 ({IMG_H}x{IMG_W}):")
    print(expected)

    # -----------------------------------------------------------------------
    # 입력 픽셀 파일 생성
    # 형식: "tuser tlast pixel_hex"
    #   tuser: 1 = 프레임 첫 픽셀, 0 = 나머지
    #   tlast: 1 = 라인 마지막 픽셀, 0 = 나머지
    #   pixel: 8비트 Grayscale 값 (16진수)
    # -----------------------------------------------------------------------
    with open("input_pixels.txt", "w", encoding="utf-8") as f:
        for r in range(IMG_H):
            for c in range(IMG_W):
                tuser = 1 if (r == 0 and c == 0) else 0
                tlast = 1 if (c == IMG_W - 1) else 0
                f.write(f"{tuser} {tlast} {img[r, c]:02X}\n")

    print(f"\n입력 파일 생성: input_pixels.txt ({IMG_H * IMG_W}줄)")

    # -----------------------------------------------------------------------
    # 기대 출력 파일 생성
    # 형식: "expected_pixel_hex" (1줄에 1픽셀, 래스터 순서)
    # -----------------------------------------------------------------------
    with open("expected_sobel.txt", "w", encoding="utf-8") as f:
        for r in range(IMG_H):
            for c in range(IMG_W):
                f.write(f"{expected[r, c]:02X}\n")

    print(f"기대 출력 파일 생성: expected_sobel.txt ({IMG_H * IMG_W}줄)")

    # -----------------------------------------------------------------------
    # 유효 픽셀 통계 출력
    # -----------------------------------------------------------------------
    valid_px = (IMG_H - 2) * (IMG_W - 2)
    nonzero_px = int(np.count_nonzero(expected[1:IMG_H-1, 1:IMG_W-1]))
    print(f"\n유효 비교 픽셀 수 (경계 제외): {valid_px}")
    print(f"  중 에지 감지 픽셀 (>0): {nonzero_px}")
    print(f"\ntb_sobel_fileio.sv 실행 전:")
    print(f"  input_pixels.txt와 expected_sobel.txt를")
    print(f"  Vivado 시뮬레이션 작업 디렉토리에 복사하세요.")
    print(f"  (<project>.sim/sim_1/behav/xsim/)")


if __name__ == "__main__":
    main()
