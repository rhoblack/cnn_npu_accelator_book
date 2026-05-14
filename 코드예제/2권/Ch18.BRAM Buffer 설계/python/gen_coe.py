"""
gen_coe.py — numpy 배열을 Vivado Block Memory Generator COE 파일로 변환
저장 경로: 코드예제/2권/Ch18.BRAM Buffer 설계/python/gen_coe.py

설명:
  Vivado IP Catalog Block Memory Generator에서 메모리 초기화에 사용하는
  COE(Coefficient) 파일 형식으로 데이터를 저장한다.

사용법:
  python gen_coe.py

출력:
  weights_ch0.coe  — 임의 생성 가중치 (72 bytes)
  feature_map.coe  — 임의 생성 Feature Map (784 bytes)

COE 파일 형식:
  memory_initialization_radix=16;
  memory_initialization_vector=
  AB, CD, ..., EF;

참조: 2권 Ch18.13절 (Vivado IP Catalog 설정)
"""

import numpy as np
from pathlib import Path

OUTPUT_DIR = Path(__file__).parent


def array_to_coe(arr: np.ndarray, filename: str, radix: int = 16) -> None:
    """numpy INT8 배열을 Vivado COE 파일로 저장.

    Args:
        arr:      저장할 numpy 배열 (임의 shape, uint8로 변환됨)
        filename: 출력 파일명
        radix:    진수 (16=16진수, 10=10진수, 2=2진수)
    """
    flat = arr.flatten().astype(np.uint8)
    output_path = OUTPUT_DIR / filename

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(f"memory_initialization_radix={radix};\n")
        f.write("memory_initialization_vector=\n")

        if radix == 16:
            vals = [f"{v:02X}" for v in flat]
        elif radix == 10:
            vals = [str(v) for v in flat]
        else:
            vals = [f"{v:08b}" for v in flat]

        # 줄당 8개씩 출력, 마지막 줄 세미콜론
        for i in range(0, len(vals), 8):
            chunk = vals[i:i+8]
            is_last = (i + 8) >= len(vals)
            sep = ";" if is_last else ","
            f.write(", ".join(chunk) + sep + "\n")

    print(f"[COE 생성] {output_path} ({len(flat)} words, radix={radix})")


def gen_sobel_x_coe() -> None:
    """Sobel X 커널 3×3 = 9 bytes COE 파일 생성 (signed → unsigned 변환)."""
    sobel_x = np.array([
        -1,  0,  1,
        -2,  0,  2,
        -1,  0,  1
    ], dtype=np.int8)
    # INT8 → UINT8 (2의 보수 표현 유지)
    sobel_u8 = sobel_x.astype(np.uint8)
    array_to_coe(sobel_u8, "sobel_x_kernel.coe")
    print(f"  Sobel X: {sobel_x.tolist()}")


def gen_weights_coe(num_filters: int = 8, kernel_size: int = 9) -> None:
    """CNN 가중치 COE 파일 생성 (num_filters × kernel_size bytes)."""
    np.random.seed(42)
    weights = np.random.randint(-64, 63, (num_filters * kernel_size,), dtype=np.int8)
    array_to_coe(weights.astype(np.uint8), "weights_ch0.coe")
    print(f"  Weight range: [{weights.min()}, {weights.max()}]")


def gen_feature_map_coe(height: int = 28, width: int = 28) -> None:
    """테스트용 Feature Map COE 파일 생성 (height × width bytes)."""
    np.random.seed(0)
    fmap = np.random.randint(0, 255, (height * width,), dtype=np.uint8)
    array_to_coe(fmap, "feature_map.coe")
    print(f"  Feature Map: {height}x{width} = {height*width} bytes")


def coe_to_array(filename: str, dtype=np.uint8) -> np.ndarray:
    """COE 파일을 numpy 배열로 읽기 (검증용).

    Args:
        filename: COE 파일 경로
        dtype:    출력 numpy dtype

    Returns:
        numpy 배열
    """
    path = OUTPUT_DIR / filename
    radix = 16
    vals = []

    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line.startswith("memory_initialization_radix"):
                radix = int(line.split("=")[1].rstrip(";"))
            elif line.startswith("memory_initialization_vector"):
                continue
            else:
                # 데이터 줄 파싱
                clean = line.rstrip(";").rstrip(",")
                if clean:
                    vals.extend([int(v.strip(), radix) for v in clean.split(",") if v.strip()])

    return np.array(vals, dtype=dtype)


if __name__ == "__main__":
    print("=== Vivado COE 파일 생성기 ===\n")

    # 1. Sobel X 커널
    print("[1] Sobel X 커널 COE 생성")
    gen_sobel_x_coe()

    # 2. CNN 가중치
    print("\n[2] CNN 가중치 COE 생성 (8필터 × 9byte)")
    gen_weights_coe(num_filters=8, kernel_size=9)

    # 3. Feature Map
    print("\n[3] Feature Map COE 생성 (28×28)")
    gen_feature_map_coe(height=28, width=28)

    # 4. 검증
    print("\n[4] COE 파일 읽기 검증")
    sobel = coe_to_array("sobel_x_kernel.coe", dtype=np.int8)
    print(f"  Sobel X 읽기: {sobel.tolist()}")
    assert sobel[0] == -1 and sobel[2] == 1, "Sobel X 검증 실패"
    print("  검증: PASS")

    print("\n=== 완료 ===")
