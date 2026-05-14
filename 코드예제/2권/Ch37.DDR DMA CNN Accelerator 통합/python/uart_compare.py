"""
uart_compare.py
Chapter 37 — FPGA UART 출력과 Python 기대값 자동 비교

FPGA 보드 UART에서 CNN 출력을 수신하고
Python Golden Model 결과와 자동으로 비교한다.

실행: python uart_compare.py --port COM3 --baud 115200
의존성: pyserial, numpy (pip install pyserial numpy)
"""

import argparse
import sys
import numpy as np


def load_expected(expected_file: str = "expected_output.npy"):
    """Python Golden Model이 생성한 기대 출력 로드."""
    try:
        data = np.load(expected_file)
        print(f"[OK] Expected output loaded: {data.shape}, dtype={data.dtype}")
        return data
    except FileNotFoundError:
        print(f"[WARN] {expected_file} not found. Running with dummy expected.")
        return np.zeros(1352, dtype=np.uint8)


def read_fpga_output_uart(port: str, baudrate: int,
                           num_bytes: int = 1352,
                           timeout: float = 10.0):
    """
    FPGA UART에서 CNN 출력 바이트 수신.
    "[OUTPUT] XX XX ... 줄을 파싱하거나 raw byte로 수신.
    """
    try:
        import serial
    except ImportError:
        print("[ERROR] pyserial not installed. pip install pyserial")
        sys.exit(1)
    print(f"[UART] Connecting to {port} @ {baudrate} baud...")
    ser = serial.Serial(port, baudrate, timeout=timeout)
    raw_output = []
    print(f"[UART] Waiting for '[OUTPUT]' line...")
    while True:
        line = ser.readline().decode("utf-8", errors="replace").strip()
        if line:
            print(f"  >> {line}")
        if line.startswith("[OUTPUT]"):
            hex_vals = line.replace("[OUTPUT]", "").replace("...", "").strip().split()
            raw_output = [int(h, 16) for h in hex_vals if h]
            break
    ser.close()
    return np.array(raw_output, dtype=np.uint8)


def compare_outputs(fpga_out: np.ndarray,
                    expected: np.ndarray,
                    tolerance: int = 1):
    """
    FPGA 출력과 Python 기대값 비교.

    Parameters
    ----------
    fpga_out  : FPGA UART에서 수신한 출력
    expected  : Python Golden Model 출력
    tolerance : 허용 오차 (±N LSB)
    """
    n = min(len(fpga_out), len(expected))
    fpga_arr = fpga_out[:n].astype(np.int32)
    exp_arr  = expected[:n].astype(np.int32)
    diff = np.abs(fpga_arr - exp_arr)
    print("\n" + "=" * 55)
    print("FPGA vs Python Golden Model 비교")
    print("=" * 55)
    print(f"비교 샘플 수  : {n}")
    print(f"Max  diff     : {diff.max()}")
    print(f"Mean diff     : {diff.mean():.4f}")
    print(f"허용 오차(±{tolerance}) 내 : {(diff <= tolerance).sum()} / {n}")
    print(f"완전 일치     : {(diff == 0).sum()} / {n}")
    ok = (diff <= tolerance).all()
    print(f"\n최종 결과: {'PASS (±{} LSB 이내)'.format(tolerance) if ok else 'FAIL'}")
    if not ok:
        fail_idx = np.where(diff > tolerance)[0]
        print(f"불일치 위치 (상위 10개): {fail_idx[:10]}")
        print(f"FPGA 값: {fpga_arr[fail_idx[:10]]}")
        print(f"기대 값: {exp_arr[fail_idx[:10]]}")
    return ok


def simulate_fpga_output(expected: np.ndarray,
                          noise_rate: float = 0.02) -> np.ndarray:
    """
    보드 없이 테스트할 때 FPGA 출력 시뮬레이션 (노이즈 추가).
    noise_rate: 오류 픽셀 비율
    """
    rng = np.random.default_rng(42)
    simulated = expected.copy().astype(np.int32)
    n_noisy = int(len(expected) * noise_rate)
    noisy_idx = rng.choice(len(expected), n_noisy, replace=False)
    simulated[noisy_idx] += rng.integers(-1, 2, size=n_noisy)
    simulated = np.clip(simulated, 0, 255).astype(np.uint8)
    print(f"[SIM] Simulated FPGA output with {n_noisy} noisy pixels")
    return simulated


def main():
    parser = argparse.ArgumentParser(description="FPGA UART output comparator")
    parser.add_argument("--port",     default="COM3",    help="UART port (default: COM3)")
    parser.add_argument("--baud",     default=115200,    type=int)
    parser.add_argument("--expected", default="expected_output.npy")
    parser.add_argument("--sim",      action="store_true",
                        help="시뮬레이션 모드 (보드 없이 테스트)")
    args = parser.parse_args()

    expected = load_expected(args.expected)

    if args.sim:
        fpga_out = simulate_fpga_output(expected)
    else:
        fpga_out = read_fpga_output_uart(args.port, args.baud)

    compare_outputs(fpga_out, expected, tolerance=1)


if __name__ == "__main__":
    main()
