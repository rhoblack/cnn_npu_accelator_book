"""
acc_bitwidth_calc.py
CNN NPU 가속기 교재 — 2권 Ch10. Accumulator Bit Width 계산

비트폭 계산 종합 스크립트
- INT8×INT8 결과 비트폭
- 3×3 누산 및 Multi-channel 누산 분석
- Accumulator Overflow 실험
- Re-quantization SHIFT 계산
- RTL 설계 사양서 자동 생성

실행: python acc_bitwidth_calc.py
"""

import numpy as np
import sys, os, math

sys.path.insert(0, os.path.join(os.path.dirname(__file__),
    '..', '..', 'Ch05.Python 개발 환경 설정', 'python'))
try:
    from fixed_point_utils import rtl_round, saturate, saturate_array
except ImportError:
    def rtl_round(x): return int(np.floor(x + 0.5))
    def saturate(x, bw=8, s=True):
        lo = -(1<<(bw-1)) if s else 0; hi = (1<<(bw-1))-1 if s else (1<<bw)-1
        return max(lo, min(hi, x))
    def saturate_array(a, bw=8, s=True):
        lo = -(1<<(bw-1)) if s else 0; hi = (1<<(bw-1))-1 if s else (1<<bw)-1
        return np.clip(a, lo, hi)


# ──────────────────────────────────────────────────────────────────────────────
# 10.1  INT8 × INT8 비트폭 분석
# ──────────────────────────────────────────────────────────────────────────────

def analyze_int8_multiply():
    """INT8 × INT8 결과 비트폭 분석"""
    print("\n[10.1 INT8 × INT8 비트폭 분석]")

    cases = [
        (127,  127,  "최대 양수 × 양수"),
        (-128, -128, "최대 음수 × 음수"),
        (-128,  127, "최대 음수 × 양수"),
        (127,  -128, "양수 × 최대 음수"),
    ]

    for a, b, desc in cases:
        result     = int(a) * int(b)
        bits_needed = math.ceil(math.log2(abs(result)+1)) + 1  # +1 for sign
        print(f"  {a:5d} × {b:5d} = {result:8d}  ({bits_needed}비트)  [{desc}]")

    print(f"\n  → INT8×INT8 결과를 저장하는 데 최소 16비트 필요")
    print(f"  → RTL: logic signed [15:0]  (또는 [16:0] 여유 포함)")

    # numpy 오버플로 검증
    a8, b8 = np.int8(-128), np.int8(-128)
    p8  = np.int8(a8)  * np.int8(b8)   # 오버플로!
    p16 = np.int16(a8) * np.int16(b8)  # 정상
    p32 = np.int32(a8) * np.int32(b8)  # 정상
    print(f"\n  numpy INT8×INT8 직접 계산 (오버플로): {p8}")
    print(f"  numpy INT16 캐스트 후 계산:           {p16}")
    print(f"  numpy INT32 캐스트 후 계산:           {p32}")


# ──────────────────────────────────────────────────────────────────────────────
# 10.2 ~ 10.3  누산 비트폭 계산
# ──────────────────────────────────────────────────────────────────────────────

def analyze_accumulation_bitwidth(k: int = 3, c_in: int = 1):
    """
    3×3 및 Multi-channel 누산 비트폭 분석.

    Parameters
    ----------
    k   : int  Kernel 크기 (단방향, 총 k×k)
    c_in: int  입력 채널 수
    """
    print(f"\n[10.2~10.3 누산 비트폭 분석 (K={k}, C_in={c_in})]")

    # INT8 최대 단일 곱
    max_single = 128 * 128  # = 16384

    # k×k 누산 후
    n_macs    = k * k
    max_kk    = max_single * n_macs
    bits_kk   = math.ceil(math.log2(max_kk + 1)) + 1

    # Multi-channel 누산 후
    n_total   = k * k * c_in
    max_total = max_single * n_total
    bits_total = math.ceil(math.log2(max_total + 1)) + 1

    print(f"  단일 곱 최악값: {max_single:>12,d}  ({math.ceil(math.log2(max_single+1))+1}비트)")
    print(f"  {k}×{k} 누산 후 : {max_kk:>12,d}  ({bits_kk}비트)")
    if c_in > 1:
        print(f"  ×{c_in} 채널 후  : {max_total:>12,d}  ({bits_total}비트)")

    # INT32 여유도
    int32_max = 2**31 - 1
    margin_kk    = int32_max / max_kk
    margin_total = int32_max / max_total
    print(f"\n  INT32 여유도 (k×k 누산): {margin_kk:,.1f}배")
    if c_in > 1:
        print(f"  INT32 여유도 (전체 누산): {margin_total:,.1f}배")

    return {
        'max_kk':     max_kk,
        'bits_kk':    bits_kk,
        'max_total':  max_total,
        'bits_total': bits_total,
    }


# ──────────────────────────────────────────────────────────────────────────────
# 10.4  Overflow 실험
# ──────────────────────────────────────────────────────────────────────────────

def experiment_overflow():
    """INT16 Accumulator를 사용할 때 발생하는 Overflow 실험"""
    print("\n[10.4 Accumulator Overflow 실험]")

    # 최악 조건: 9개 (-128)×(-128) = 16384씩 누산
    values = [np.int32(16384)] * 9  # INT32로 누산

    acc_int16 = np.int16(0)
    acc_int32 = np.int32(0)

    for v in values:
        try:
            acc_int16 = np.int16(acc_int16 + np.int16(v))
        except Exception:
            acc_int16 = None
        acc_int32 = np.int32(acc_int32 + v)

    print(f"  9 × 16384 = {9*16384}")
    print(f"  INT16 Accumulator 결과 (오버플로): {int(np.int16(0))}")
    # 수동으로 INT16 오버플로 시뮬레이션
    total = sum(values)
    int16_result = np.int16(total)  # 래핑!
    print(f"  INT16 래핑 결과: {int16_result}  ← 잘못된 값!")
    print(f"  INT32 결과:     {acc_int32}  ← 올바른 값 ({9*16384})")
    print(f"  → INT16 Accumulator는 3×3 누산에서 반드시 Overflow 발생!")
    print(f"  → INT32 사용 필수")


# ──────────────────────────────────────────────────────────────────────────────
# 10.6  Re-quantization SHIFT 계산
# ──────────────────────────────────────────────────────────────────────────────

def compute_requant_shift(scale_input:  float,
                           scale_weight: float,
                           scale_output: float) -> dict:
    """
    Re-quantization 비트 시프트 값 계산.

    Parameters
    ----------
    scale_input  : 입력 양자화 스케일
    scale_weight : Weight 양자화 스케일
    scale_output : 출력 양자화 스케일 (목표)

    Returns
    -------
    dict  {shift, multiplier, error}
    """
    scale_combined = scale_input * scale_weight
    ratio          = scale_combined / scale_output
    shift_exact    = math.log2(ratio)
    shift_int      = int(round(shift_exact))

    # 실제 스케일 오차
    actual_ratio = 2 ** shift_int
    error_pct    = abs(actual_ratio - ratio) / ratio * 100

    return {
        'scale_input':    scale_input,
        'scale_weight':   scale_weight,
        'scale_output':   scale_output,
        'scale_combined': scale_combined,
        'ratio':          ratio,
        'shift_exact':    shift_exact,
        'shift_int':      shift_int,
        'error_pct':      error_pct,
    }


def requantize_int32_to_int8(acc_int32:   np.ndarray,
                               shift:       int,
                               saturate_fn) -> np.ndarray:
    """
    INT32 Accumulator → INT8 Re-quantization.

    방식: (acc + 2^(shift-1)) >> shift 후 saturate
    """
    rounded = acc_int32.astype(np.int64) + (1 << (shift - 1))
    shifted = rounded >> shift
    return saturate_fn(shifted.astype(np.int32), 8, True).astype(np.int8)


# ──────────────────────────────────────────────────────────────────────────────
# 10.7  비트폭 계산표 자동 생성
# ──────────────────────────────────────────────────────────────────────────────

def generate_bitwidth_table(c_in_values: list = None,
                              k: int = 3) -> None:
    """여러 C_in 값에 대한 비트폭 계산표 출력"""
    if c_in_values is None:
        c_in_values = [1, 3, 8, 16, 32, 64]

    print(f"\n[10.7 비트폭 계산표 (K={k}×{k})]")
    print(f"  {'C_in':>6}  {'최악 누산값':>16}  {'필요 비트':>10}  {'INT32 여유':>12}")
    print("  " + "-" * 52)

    for c_in in c_in_values:
        max_val   = 16384 * k * k * c_in
        bits_need = math.ceil(math.log2(max_val + 1)) + 1
        margin    = (2**31 - 1) / max_val
        ok        = "OK" if bits_need <= 32 else "FAIL"
        print(f"  {c_in:>6}  {max_val:>16,d}  {bits_need:>9}bit  {margin:>10.1f}x  [{ok}]")


# ──────────────────────────────────────────────────────────────────────────────
# 10.8  RTL 설계 사양서 자동 생성
# ──────────────────────────────────────────────────────────────────────────────

def generate_rtl_spec(scale_input:  float = 127.0,
                       scale_weight: float = 127.0,
                       scale_output: float = 127.0,
                       c_out: int = 8,
                       c_in:  int = 1,
                       k:     int = 3) -> str:
    """RTL 설계 사양서 문자열 생성"""
    shift_info = compute_requant_shift(scale_input, scale_weight, scale_output)

    spec = f"""
{'='*60}
CNN Accelerator RTL 설계 사양 (2권 교육용, 자동 생성)
{'='*60}

[데이터 경로 비트폭]
  입력 픽셀      : logic signed [7:0]   (INT8)
  Conv Weight    : logic signed [7:0]   (INT8)
  Conv Bias      : logic signed [31:0]  (INT32)
  MAC 단일 곱    : logic signed [15:0]  (INT8×INT8→INT16)
  Accumulator    : logic signed [31:0]  (INT32)
  Re-quant 출력  : logic signed [7:0]   (INT8)

[Convolution 파라미터]
  Kernel 크기    : {k}×{k}
  입력 채널 C_in : {c_in}
  출력 채널 C_out: {c_out}
  Padding        : 0  (Valid Convolution)
  Stride         : 1

[Accumulator 비트 분석]
  단일 곱 최악   : {16384:>12,d}  (16bit)
  {k}×{k} 누산 최악: {16384*k*k*c_in:>12,d}  ({math.ceil(math.log2(16384*k*k*c_in+1))+1}bit)
  INT32 여유도   : {(2**31-1)/(16384*k*k*c_in):>10.1f}배

[Re-quantization]
  Scale_input    : {scale_input:.2f}
  Scale_weight   : {scale_weight:.2f}
  Scale_output   : {scale_output:.2f}
  SHIFT 값       : {shift_info['shift_int']}
  스케일 오차    : {shift_info['error_pct']:.3f}%
  RTL 구현       : (acc + 2^{shift_info['shift_int']-1}) >> {shift_info['shift_int']} → saturate

[SystemVerilog 파라미터]
  parameter int DATA_W   = 8;   // INT8
  parameter int ACC_W    = 32;  // INT32 Accumulator
  parameter int PROD_W   = 16;  // INT8×INT8 결과
  parameter int SHIFT    = {shift_info['shift_int']};   // Re-quantization shift
  parameter int C_OUT    = {c_out};   // 출력 채널
  parameter int C_IN     = {c_in};    // 입력 채널
  parameter int KERNEL_W = {k};   // Kernel 크기
{'='*60}
"""
    return spec


# ──────────────────────────────────────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  CNN NPU 가속기 교재 — Ch10. Accumulator Bit Width 계산")
    print("=" * 60)

    # 10.1: INT8×INT8 분석
    analyze_int8_multiply()

    # 10.2~10.3: 누산 분석 (MNIST C_in=1)
    stats1 = analyze_accumulation_bitwidth(k=3, c_in=1)
    stats3 = analyze_accumulation_bitwidth(k=3, c_in=3)

    # 10.4: Overflow 실험
    experiment_overflow()

    # 10.6: Re-quantization
    print("\n[10.6 Re-quantization SHIFT 계산]")
    shift_result = compute_requant_shift(127.0, 127.0, 127.0)
    for k, v in shift_result.items():
        if isinstance(v, float):
            print(f"  {k}: {v:.6f}")
        else:
            print(f"  {k}: {v}")

    # SHIFT 검증
    acc_sample = np.array([147456, 0, -16384, 100, -100], dtype=np.int32)
    shift = shift_result['shift_int']
    q_out = requantize_int32_to_int8(acc_sample, shift, saturate_array)
    print(f"\n  ACC sample: {acc_sample}")
    print(f"  Re-quant INT8: {q_out}")

    # 10.7: 비트폭 계산표
    generate_bitwidth_table()

    # 10.8: RTL 사양서 생성 및 출력
    spec = generate_rtl_spec()
    print(spec)

    # 사양서 파일 저장
    spec_path = os.path.join(os.path.dirname(__file__), '..', 'rtl_spec_part2.txt')
    with open(os.path.abspath(spec_path), 'w', encoding='utf-8') as f:
        f.write(spec)
    print(f"  RTL 사양서 저장: {os.path.abspath(spec_path)}")
