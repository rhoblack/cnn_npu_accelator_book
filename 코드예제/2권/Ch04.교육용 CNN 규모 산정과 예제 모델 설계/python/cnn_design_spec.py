"""
cnn_design_spec.py
==================
2권 Chapter 4 - 교육용 CNN 설계 사양서 검증 스크립트

용도:
  - MNIST CNN의 연산량(MACC)을 자동 계산한다.
  - Z7-20 리소스 필요량을 추정한다.
  - 설계 사양서 항목을 딕셔너리로 정의하고 체크리스트로 출력한다.

실행 방법:
  python cnn_design_spec.py

출력:
  MNIST CNN 연산량 계산 결과
  리소스 추정 결과
  설계 사양서 요약
  검증 체크리스트
"""

import math


# ──────────────────────────────────────────────
# 모델 파라미터
# ──────────────────────────────────────────────

MODEL_PARAMS = {
    # 입력
    "input_h":      28,     # 입력 높이
    "input_w":      28,     # 입력 너비
    "input_ch":     1,      # 입력 채널 (Grayscale)
    # Conv Layer
    "kernel_h":     3,      # 커널 높이
    "kernel_w":     3,      # 커널 너비
    "num_filters":  8,      # 출력 필터 수
    "stride":       1,
    "padding":      0,
    # Pooling
    "pool_size":    2,      # 2×2
    "pool_stride":  2,
    # FC Layer
    "fc_out":       10,     # 분류 클래스 수 (0~9)
}

# Z7-20 총 리소스
ZYBO_RESOURCES = {
    "LUT":     53200,
    "FF":      106400,
    "BRAM36":  140,
    "DSP48E1": 220,
}


# ──────────────────────────────────────────────
# 연산량 계산 함수
# ──────────────────────────────────────────────

def calc_conv_output_size(h, w, kh, kw, stride, padding):
    """Conv 출력 크기 계산."""
    oh = (h - kh + 2 * padding) // stride + 1
    ow = (w - kw + 2 * padding) // stride + 1
    return oh, ow


def calc_conv_macc(oh, ow, oc, ic, kh, kw):
    """Conv Layer MACC 연산량 계산."""
    return oh * ow * oc * ic * kh * kw


def calc_pool_output_size(h, w, pool_size, pool_stride):
    """Pooling 출력 크기 계산."""
    ph = h // pool_stride
    pw = w // pool_stride
    return ph, pw


def calc_resource_estimates(params):
    """
    CNN 모델 파라미터로 리소스 추정량을 계산한다.

    Returns:
        dict: 추정 리소스 사용량
    """
    ih = params["input_h"]
    iw = params["input_w"]
    ic = params["input_ch"]
    kh = params["kernel_h"]
    kw = params["kernel_w"]
    nf = params["num_filters"]
    ps = params["pool_size"]
    pst = params["pool_stride"]
    fc_out = params["fc_out"]

    # Conv 출력 크기
    oh, ow = calc_conv_output_size(ih, iw, kh, kw, params["stride"], params["padding"])

    # Pooling 출력 크기
    ph, pw = calc_pool_output_size(oh, ow, ps, pst)
    fc_in = ph * pw * nf

    # MACC
    conv_macc = calc_conv_macc(oh, ow, nf, ic, kh, kw)
    fc_macc   = fc_in * fc_out

    # DSP 추정 (순차 처리 기준)
    dsp_needed = kh * kw  # 9개 (1 Conv Core, 순차 처리)

    # BRAM 추정
    bram_per_bytes = 4096  # BRAM36 1개 = 4,096 bytes (8비트 폭 기준)
    input_fm_bytes  = ih * iw * ic          # 784 bytes
    weight_bytes    = nf * ic * kh * kw     # 72 bytes
    conv_out_bytes  = oh * ow * nf          # 5,408 bytes
    pool_out_bytes  = ph * pw * nf          # 1,352 bytes
    line_buf_bytes  = kh * iw * ic          # 84 bytes

    bram_input  = math.ceil(input_fm_bytes  / bram_per_bytes)
    bram_weight = math.ceil(weight_bytes    / bram_per_bytes)
    bram_convout= math.ceil(conv_out_bytes  / bram_per_bytes)
    bram_poolout= math.ceil(pool_out_bytes  / bram_per_bytes)
    bram_linebuf= math.ceil(line_buf_bytes  / bram_per_bytes)
    bram_total  = bram_input + bram_weight + bram_convout + bram_poolout + bram_linebuf

    # LUT 추정 (경험적 수치)
    lut_fsm        = 300
    lut_axilite    = 400
    lut_axidma     = 3000  # Xilinx IP
    lut_interconn  = 1000  # Xilinx IP
    lut_relu       = nf * 8
    lut_maxpool    = nf * 32
    lut_addrgen    = 300
    lut_addertree  = 100
    lut_misc       = 500
    lut_total      = (lut_fsm + lut_axilite + lut_axidma + lut_interconn +
                      lut_relu + lut_maxpool + lut_addrgen + lut_addertree + lut_misc)

    # FF 추정 (LUT의 약 1.3배)
    ff_total = int(lut_total * 1.3)

    return {
        # 크기 계산
        "conv_out_h":   oh,
        "conv_out_w":   ow,
        "pool_out_h":   ph,
        "pool_out_w":   pw,
        "fc_in_size":   fc_in,

        # 연산량
        "conv_macc":    conv_macc,
        "bias_add":     oh * ow * nf,
        "relu_ops":     oh * ow * nf,
        "pool_ops":     ph * pw * nf,
        "fc_macc":      fc_macc,
        "total_macc":   conv_macc + fc_macc,

        # 메모리 크기
        "input_fm_bytes":  input_fm_bytes,
        "weight_bytes":    weight_bytes,
        "conv_out_bytes":  conv_out_bytes,
        "pool_out_bytes":  pool_out_bytes,

        # 리소스 추정
        "dsp_needed":   dsp_needed,
        "bram_total":   bram_total,
        "lut_total":    lut_total,
        "ff_total":     ff_total,

        # BRAM 세부
        "bram_input":   bram_input,
        "bram_weight":  bram_weight,
        "bram_convout": bram_convout,
        "bram_poolout": bram_poolout,
        "bram_linebuf": bram_linebuf,
    }


# ──────────────────────────────────────────────
# 설계 사양서 딕셔너리
# ──────────────────────────────────────────────

def get_design_spec(params, resources):
    """교육용 CNN 설계 사양서를 딕셔너리로 반환한다."""
    return {
        "title":    "교육용 CNN NPU 가속기 설계 사양서",
        "version":  "v1.0",
        "board":    "Zybo Z7-20 (XC7Z020-1CLG400C)",
        "dataset":  "MNIST (손글씨 숫자 0~9)",

        "model_spec": {
            "input":        f"{params['input_h']}×{params['input_w']} Grayscale, INT8",
            "conv":         f"3×3, {params['num_filters']}filters, stride={params['stride']}, padding={params['padding']}",
            "activation":   "ReLU",
            "pooling":       f"MaxPool {params['pool_size']}×{params['pool_size']}, stride={params['pool_stride']}",
            "fc":            f"{resources['fc_in_size']} → 10, PS 소프트웨어",
            "output":        "Argmax (0~9)",
        },

        "performance_target": {
            "latency_ms":     1.0,
            "clock_mhz":      100,
            "accuracy_pct":   98.0,
        },

        "resource_target": {
            "LUT_max":      10000,
            "FF_max":       15000,
            "BRAM36_max":   10,
            "DSP48E1_max":  20,
        },

        "verification": {
            "golden_model":   "Python INT8 Golden Model",
            "bit_exact":      True,
            "test_vectors":   100,
        },

        "checklist": [
            ("Part 2", "Python Float32 모델 MNIST 99% 이상"),
            ("Part 2", "Python INT8 모델 MNIST 98% 이상"),
            ("Part 2", "Test Vector .mem 파일 생성"),
            ("Part 3", "SystemVerilog RTL 워밍업 완료"),
            ("Part 4", "MAC Unit Testbench Pass"),
            ("Part 4", "BRAM Buffer Testbench Pass"),
            ("Part 4", "FIFO Backpressure Test Pass"),
            ("Part 4", "Address Generator 자동 비교 Pass"),
            ("Part 5", "Conv Core 시뮬레이션 bit-exact"),
            ("Part 5", "ReLU + Pooling 시뮬레이션 Pass"),
            ("Part 6", "File I/O Testbench 자동 Pass/Fail"),
            ("Part 7", "AXI4-Lite 레지스터 검증"),
            ("Part 7", "AXI DMA 1,000회 오류 없음"),
            ("Part 8", "보드 실측 MNIST 98% 이상"),
            ("Part 8", "Utilization 목표치 달성"),
            ("Part 8", "3권 IP Packaging 완료"),
        ],
    }


# ──────────────────────────────────────────────
# 출력 함수
# ──────────────────────────────────────────────

def print_macc_analysis(resources):
    """MACC 연산량 분석 출력."""
    print("=" * 60)
    print("MNIST CNN 연산량 분석")
    print("=" * 60)
    print(f"  Conv 출력 크기: {resources['conv_out_h']}×{resources['conv_out_w']}")
    print(f"  Pool 출력 크기: {resources['pool_out_h']}×{resources['pool_out_w']}")
    print(f"  FC 입력 크기:   {resources['fc_in_size']}")
    print()
    print(f"  Conv MACC:  {resources['conv_macc']:>8,}")
    print(f"  Bias Add:   {resources['bias_add']:>8,}")
    print(f"  ReLU:       {resources['relu_ops']:>8,}")
    print(f"  MaxPool:    {resources['pool_ops']:>8,}")
    print(f"  FC MACC:    {resources['fc_macc']:>8,}")
    print(f"  총 MACC:    {resources['total_macc']:>8,}")
    conv_pct = resources['conv_macc'] / resources['total_macc'] * 100
    print(f"  Conv 비중: {conv_pct:.1f}% (전체의 {conv_pct:.1f}%)")
    print()


def print_resource_estimates(resources, zybo):
    """리소스 추정량 출력."""
    print("=" * 60)
    print("리소스 추정 (Z7-20 기준)")
    print("=" * 60)
    items = [
        ("LUT",     resources["lut_total"],   zybo["LUT"]),
        ("FF",      resources["ff_total"],    zybo["FF"]),
        ("BRAM36",  resources["bram_total"],  zybo["BRAM36"]),
        ("DSP48E1", resources["dsp_needed"],  zybo["DSP48E1"]),
    ]
    for name, used, total in items:
        pct = used / total * 100
        status = "[PASS]" if pct < 80 else "[경고]"
        print(f"  {name:<10}: {used:>6,} / {total:>7,} ({pct:5.1f}%) {status}")
    print()
    print("  BRAM 세부 내역:")
    print(f"    Input FM Buffer:  {resources['bram_input']}개  ({resources['input_fm_bytes']:,} bytes)")
    print(f"    Weight Buffer:    {resources['bram_weight']}개  ({resources['weight_bytes']} bytes)")
    print(f"    Conv Out Buffer:  {resources['bram_convout']}개  ({resources['conv_out_bytes']:,} bytes)")
    print(f"    Pool Out Buffer:  {resources['bram_poolout']}개  ({resources['pool_out_bytes']:,} bytes)")
    print(f"    Line Buffer:      {resources['bram_linebuf']}개  (소형, LUTRAM 대체 가능)")
    print(f"    합계:             {resources['bram_total']}개")
    print()


def print_checklist(spec):
    """설계 체크리스트 출력."""
    print("=" * 60)
    print("설계 완료 체크리스트")
    print("=" * 60)
    for part, item in spec["checklist"]:
        print(f"  [ ] {part}: {item}")
    print()


# ──────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────

def main():
    print("=" * 60)
    print("교육용 CNN 설계 사양서 자동 계산")
    print("=" * 60)
    print()

    # 연산량 및 리소스 계산
    resources = calc_resource_estimates(MODEL_PARAMS)

    # 출력
    print_macc_analysis(resources)
    print_resource_estimates(resources, ZYBO_RESOURCES)

    # 설계 사양서 생성
    spec = get_design_spec(MODEL_PARAMS, resources)

    print("=" * 60)
    print(f"{spec['title']} ({spec['version']})")
    print("=" * 60)
    print(f"  대상 보드: {spec['board']}")
    print(f"  데이터셋:  {spec['dataset']}")
    print()
    print("  성능 목표:")
    print(f"    추론 지연:  ≤ {spec['performance_target']['latency_ms']} ms")
    print(f"    클럭:       {spec['performance_target']['clock_mhz']} MHz")
    print(f"    정확도:     ≥ {spec['performance_target']['accuracy_pct']}%")
    print()
    print("  리소스 목표:")
    rt = spec['resource_target']
    print(f"    LUT:     ≤ {rt['LUT_max']:,}")
    print(f"    FF:      ≤ {rt['FF_max']:,}")
    print(f"    BRAM36:  ≤ {rt['BRAM36_max']}")
    print(f"    DSP48E1: ≤ {rt['DSP48E1_max']}")
    print()

    # Z7-20 적합성 판단
    rt = spec['resource_target']
    lut_ok  = resources['lut_total']  <= rt['LUT_max']
    ff_ok   = resources['ff_total']   <= rt['FF_max']
    bram_ok = resources['bram_total'] <= rt['BRAM36_max']
    dsp_ok  = resources['dsp_needed'] <= rt['DSP48E1_max']

    all_ok = lut_ok and ff_ok and bram_ok and dsp_ok
    verdict = "PASS — Z7-20에 구현 가능" if all_ok else "FAIL — 리소스 초과"
    print(f"  Z7-20 적합성 판단: [{verdict}]")
    print()

    print_checklist(spec)


if __name__ == "__main__":
    main()
