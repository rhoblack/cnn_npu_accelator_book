"""
ila_csv_parser.py
Chapter 38 — Vivado ILA CSV 내보내기 분석 및 Python 자동 비교

Vivado Hardware Manager에서 내보낸 ILA 캡처 CSV를 파싱하여
AXI4-Stream TDATA를 INT8 픽셀로 변환하고 기대값과 비교한다.

사용법:
  1. Vivado Hardware Manager → ILA Dashboard → Export to CSV
  2. python ila_csv_parser.py --csv ila_capture.csv
     (--expected expected_output.npy 옵션으로 기대값 지정)

실행: python ila_csv_parser.py --demo
의존성: pandas, numpy (pip install pandas numpy)
"""

import argparse
import numpy as np
from pathlib import Path


def parse_ila_csv(csv_path: str) -> dict:
    """
    Vivado ILA CSV 파일 파싱.
    Vivado ILA CSV 형식: 첫 행에 컬럼명(probe 이름), 이후 행에 샘플 데이터.

    Returns dict: probe 이름 → numpy array
    """
    try:
        import pandas as pd
        df = pd.read_csv(csv_path, comment="#", skip_blank_lines=True)
        print(f"[ILA] CSV loaded: {len(df)} samples, columns={list(df.columns)[:6]}...")
        return {col: df[col].values for col in df.columns}
    except ImportError:
        print("[WARN] pandas not installed. Using manual parser.")
        return parse_ila_csv_manual(csv_path)


def parse_ila_csv_manual(csv_path: str) -> dict:
    """pandas 없이 ILA CSV 파싱 (대안 구현)."""
    with open(csv_path, "r") as f:
        lines = [l.strip() for l in f if l.strip() and not l.startswith("#")]
    if not lines:
        return {}
    headers = lines[0].split(",")
    data = {h: [] for h in headers}
    for line in lines[1:]:
        vals = line.split(",")
        for h, v in zip(headers, vals):
            data[h].append(v.strip())
    return {k: np.array(v) for k, v in data.items()}


def extract_axis_tdata(probe_data: dict,
                        tdata_key: str = "probe0[31:0]",
                        tvalid_key: str = "probe1[0:0]",
                        tready_key: str = "probe2[0:0]",
                        tlast_key: str  = "probe3[0:0]") -> dict:
    """
    AXI4-Stream TDATA 추출 및 통계 계산.
    핸드셰이크(TVALID & TREADY)가 성립된 샘플만 추출.
    """
    if tdata_key not in probe_data:
        print(f"[WARN] Key '{tdata_key}' not found. Available: {list(probe_data.keys())[:5]}")
        return {}
    tdata_raw = probe_data.get(tdata_key, [])
    tvalid    = probe_data.get(tvalid_key, np.ones(len(tdata_raw)))
    tready    = probe_data.get(tready_key, np.ones(len(tdata_raw)))
    tlast     = probe_data.get(tlast_key,  np.zeros(len(tdata_raw)))
    # 16진수 문자열 → 정수 변환
    def to_int(x):
        try:
            s = str(x).strip().lower().replace("0x", "")
            return int(s, 16) if s else 0
        except Exception:
            return 0
    tdata_int  = np.array([to_int(v) for v in tdata_raw], dtype=np.uint32)
    tvalid_int = np.array([int(str(v)) for v in tvalid],  dtype=np.uint8)
    tready_int = np.array([int(str(v)) for v in tready],  dtype=np.uint8)
    tlast_int  = np.array([int(str(v)) for v in tlast],   dtype=np.uint8)
    # 핸드셰이크 마스크
    hs_mask = (tvalid_int == 1) & (tready_int == 1)
    hs_data = tdata_int[hs_mask]
    hs_last = tlast_int[hs_mask]
    # 통계
    total_beats = int(hs_mask.sum())
    stall_beats = int((tvalid_int == 1) & (tready_int == 0)).sum() if tready_key in probe_data else 0
    bus_eff = total_beats / max(len(tdata_raw), 1) * 100
    return {
        "beats":      hs_data,
        "tlast":      hs_last,
        "total_beats": total_beats,
        "stall_beats": stall_beats,
        "bus_efficiency": bus_eff,
    }


def unpack_int8x4(beats: np.ndarray) -> np.ndarray:
    """
    INT8×4 패킹 해제 (32bit beat → 4개 INT8).
    """
    pixels = np.empty(len(beats) * 4, dtype=np.uint8)
    for i, beat in enumerate(beats):
        pixels[i*4    ] = (beat      ) & 0xFF
        pixels[i*4 + 1] = (beat >>  8) & 0xFF
        pixels[i*4 + 2] = (beat >> 16) & 0xFF
        pixels[i*4 + 3] = (beat >> 24) & 0xFF
    return pixels


def compare_with_expected(fpga_pixels: np.ndarray,
                           expected_path: str,
                           tolerance: int = 1) -> bool:
    """ILA 캡처 데이터와 Python 기대값 비교."""
    if not Path(expected_path).exists():
        print(f"[WARN] Expected file '{expected_path}' not found. Skipping comparison.")
        return True
    expected = np.load(expected_path).flatten()[:len(fpga_pixels)]
    n = min(len(fpga_pixels), len(expected))
    diff = np.abs(fpga_pixels[:n].astype(np.int32) - expected[:n].astype(np.int32))
    print("=" * 55)
    print("ILA 캡처 vs Python 기대값 비교")
    print(f"  비교 샘플: {n}, 허용 오차: ±{tolerance}")
    print(f"  Max diff : {diff.max()}")
    print(f"  일치(±{tolerance}): {(diff <= tolerance).sum()} / {n}")
    ok = (diff <= tolerance).all()
    print(f"  결과: {'PASS' if ok else 'FAIL'}")
    if not ok:
        fail_idx = np.where(diff > tolerance)[0]
        print(f"  불일치 위치: {fail_idx[:10]}")
    return ok


def demo_mode():
    """
    CSV 파일 없이 동작 확인용 데모.
    기대 출력을 임시 생성하여 분석 흐름 시연.
    """
    print("[DEMO] ILA CSV 파싱 데모 (가상 데이터)")
    # 196 beat × INT8×4 = 784 픽셀 (28×28)
    rng = np.random.default_rng(42)
    fake_beats = rng.integers(0, 0xFFFFFFFF, size=196, dtype=np.uint32)
    pixels = unpack_int8x4(fake_beats)
    print(f"  생성된 beat 수: {len(fake_beats)}")
    print(f"  언패킹 픽셀 수: {len(pixels)}")
    print(f"  첫 8 픽셀: {pixels[:8]}")
    print(f"  픽셀 범위: {pixels.min()}~{pixels.max()}")
    print("[DEMO] 완료")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Vivado ILA CSV 파싱 및 비교 도구")
    parser.add_argument("--csv",      default="ila_capture.csv")
    parser.add_argument("--expected", default="expected_output.npy")
    parser.add_argument("--tol",      default=1, type=int, help="허용 오차 (±N)")
    parser.add_argument("--demo",     action="store_true", help="데모 모드")
    args = parser.parse_args()

    if args.demo:
        demo_mode()
    else:
        probe_data = parse_ila_csv(args.csv)
        if not probe_data:
            print("[ERROR] CSV 파싱 실패")
        else:
            axis_info = extract_axis_tdata(probe_data)
            if axis_info:
                print(f"[ILA] Total beats: {axis_info['total_beats']}")
                print(f"[ILA] Bus efficiency: {axis_info['bus_efficiency']:.1f}%")
                pixels = unpack_int8x4(axis_info["beats"])
                print(f"[ILA] Unpacked pixels: {len(pixels)}")
                compare_with_expected(pixels, args.expected, args.tol)
