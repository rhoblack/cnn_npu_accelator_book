"""
generate_weight_files.py
========================
2권 Chapter 1 - INT8 Weight 파일 생성기

용도:
  - quantize_weights.py로 생성된 .npy 파일을 읽어
    RTL 시뮬레이션용 .mem 파일과 보드용 C 헤더 파일을 생성한다.

실행 방법:
  python generate_weight_files.py

사전 조건:
  conv_weight_int8.npy, conv_bias_int32.npy,
  fc_weight_int8.npy, fc_bias_int32.npy 파일이 필요하다.

출력 파일:
  weight_conv.mem     (Vivado $readmemh 용, 16진수 1byte/line)
  bias_conv.mem       (INT32를 4byte 16진수로 저장)
  weight_fc.mem       (FC Weight, 16진수)
  bias_fc.mem         (FC Bias, INT32)
  cnn_weights.h       (C 헤더 파일, Bare-metal 내장용)
"""

import numpy as np
import os


# ──────────────────────────────────────────────
# .mem 파일 생성 함수
# ──────────────────────────────────────────────

def write_mem_int8(filename, data_int8):
    """
    INT8 배열을 Vivado $readmemh 호환 .mem 파일로 저장한다.

    형식:
      한 줄에 2자리 16진수 1개 (= 1 byte)
      음수는 2의 보수(two's complement) 8비트로 표현

    Args:
        filename (str): 저장할 파일 경로
        data_int8 (np.ndarray): int8 배열 (임의 형태)
    """
    flat = data_int8.flatten()
    # int8 → uint8로 변환하면 자동으로 2의 보수 표현이 된다
    flat_u8 = flat.view(np.uint8)

    with open(filename, "w") as f:
        f.write(f"// {filename}\n")
        f.write(f"// Total: {len(flat_u8)} bytes\n")
        f.write(f"// Shape: {data_int8.shape}\n")
        for i, val in enumerate(flat_u8):
            f.write(f"{val:02X}\n")

    print(f"  저장: {filename} ({len(flat_u8)} bytes)")


def write_mem_int32(filename, data_int32):
    """
    INT32 배열을 .mem 파일로 저장한다.

    형식:
      한 줄에 8자리 16진수 1개 (= 4 bytes, Big-Endian)

    Args:
        filename (str): 저장할 파일 경로
        data_int32 (np.ndarray): int32 배열
    """
    flat = data_int32.flatten()
    # int32 → uint32로 변환하면 2의 보수 표현이 된다
    flat_u32 = flat.view(np.uint32)

    with open(filename, "w") as f:
        f.write(f"// {filename}\n")
        f.write(f"// Total: {len(flat_u32)} x 4 bytes\n")
        f.write(f"// Shape: {data_int32.shape}\n")
        for val in flat_u32:
            f.write(f"{val:08X}\n")

    print(f"  저장: {filename} ({len(flat_u32) * 4} bytes)")


# ──────────────────────────────────────────────
# C 헤더 파일 생성 함수
# ──────────────────────────────────────────────

def write_c_header(filename, conv_w, conv_b, fc_w, fc_b, quant_params):
    """
    INT8 Weight를 Bare-metal C 배열로 포함하는 헤더 파일을 생성한다.

    Args:
        filename (str): 저장할 .h 파일 경로
        conv_w (np.ndarray): [8, 1, 3, 3] int8
        conv_b (np.ndarray): [8] int32
        fc_w   (np.ndarray): [10, 1352] int8
        fc_b   (np.ndarray): [10] int32
        quant_params (dict): scale 파라미터
    """
    with open(filename, "w") as f:
        f.write("/*\n")
        f.write(" * cnn_weights.h\n")
        f.write(" * 자동 생성된 파일 - 직접 수정 금지\n")
        f.write(" * generate_weight_files.py에 의해 생성됨\n")
        f.write(" *\n")
        f.write(" * MNIST CNN INT8 Weight 파일\n")
        f.write(" * 모델 구조: Conv(3x3, 8 filters) -> ReLU -> MaxPool(2x2) -> FC(10)\n")
        f.write(" */\n\n")
        f.write("#ifndef CNN_WEIGHTS_H\n")
        f.write("#define CNN_WEIGHTS_H\n\n")
        f.write("#include <stdint.h>\n\n")

        # ── Quantization 파라미터 ──────────────────────────
        f.write("/* Quantization Scale Factors */\n")
        f.write(f"#define SCALE_X       {quant_params['scale_x']:.8f}f\n")
        f.write(f"#define SCALE_W_CONV  {quant_params['scale_w_conv']:.8f}f\n")
        f.write(f"#define SCALE_W_FC    {quant_params['scale_w_fc']:.8f}f\n")
        f.write(f"#define SCALE_B_CONV  {quant_params['scale_b_conv']:.10f}f\n")
        f.write(f"#define SCALE_B_FC    {quant_params['scale_b_fc']:.10f}f\n\n")

        # ── 모델 크기 상수 ─────────────────────────────────
        f.write("/* 모델 크기 상수 */\n")
        f.write("#define CONV_NUM_FILTERS  8\n")
        f.write("#define CONV_IN_CH        1\n")
        f.write("#define CONV_KH           3\n")
        f.write("#define CONV_KW           3\n")
        f.write("#define FC_IN_SIZE        1352\n")
        f.write("#define FC_OUT_SIZE       10\n\n")

        # ── Conv Weight [8][1][3][3] ───────────────────────
        f.write("/* Conv Layer Weight [CONV_NUM_FILTERS][CONV_IN_CH][CONV_KH][CONV_KW] */\n")
        f.write("static const int8_t conv_weight[8][1][3][3] = {\n")
        for filt in range(conv_w.shape[0]):
            f.write(f"    /* filter {filt} */\n")
            f.write("    {{{\n")
            for row in range(3):
                vals = [f"{conv_w[filt, 0, row, col]:4d}" for col in range(3)]
                comma = "," if row < 2 else ""
                f.write(f"        {{{', '.join(vals)}}}{comma}\n")
            closing = "}}}," if filt < conv_w.shape[0] - 1 else "}}}"
            f.write(f"    {closing}\n")
        f.write("};\n\n")

        # ── Conv Bias [8] ─────────────────────────────────
        f.write("/* Conv Layer Bias [CONV_NUM_FILTERS] */\n")
        bias_vals = ", ".join([str(v) for v in conv_b])
        f.write(f"static const int32_t conv_bias[8] = {{{bias_vals}}};\n\n")

        # ── FC Weight [10][1352] ───────────────────────────
        # FC Weight는 크기가 크므로 한 줄에 16개씩 출력
        f.write("/* FC Layer Weight [FC_OUT_SIZE][FC_IN_SIZE] */\n")
        f.write("static const int8_t fc_weight[10][1352] = {\n")
        for out_idx in range(fc_w.shape[0]):
            f.write(f"    /* output neuron {out_idx} */\n")
            f.write("    {")
            row_data = fc_w[out_idx]
            for i, val in enumerate(row_data):
                if i % 16 == 0:
                    f.write("\n        ")
                comma = "," if i < len(row_data) - 1 else ""
                f.write(f"{val:4d}{comma}")
            closing = "\n    }," if out_idx < fc_w.shape[0] - 1 else "\n    }"
            f.write(f"{closing}\n")
        f.write("};\n\n")

        # ── FC Bias [10] ───────────────────────────────────
        f.write("/* FC Layer Bias [FC_OUT_SIZE] */\n")
        fc_bias_vals = ", ".join([str(v) for v in fc_b])
        f.write(f"static const int32_t fc_bias[10] = {{{fc_bias_vals}}};\n\n")

        f.write("#endif /* CNN_WEIGHTS_H */\n")

    print(f"  저장: {filename}")


# ──────────────────────────────────────────────
# 검증 함수
# ──────────────────────────────────────────────

def verify_mem_file(mem_filename, expected_data):
    """
    생성된 .mem 파일을 다시 읽어 원본과 일치하는지 검증한다.

    Args:
        mem_filename (str): 검증할 .mem 파일
        expected_data (np.ndarray): 원본 int8 배열

    Returns:
        bool: 일치하면 True
    """
    loaded = []
    with open(mem_filename, "r") as f:
        for line in f:
            line = line.strip()
            if line.startswith("//") or line == "":
                continue
            val = int(line, 16)
            # uint8 → int8 변환
            if val >= 128:
                val -= 256
            loaded.append(val)

    loaded_arr = np.array(loaded, dtype=np.int8)
    expected_flat = expected_data.flatten()

    if np.array_equal(loaded_arr, expected_flat):
        print(f"  [PASS] {mem_filename} 검증 완료")
        return True
    else:
        diff_count = np.sum(loaded_arr != expected_flat)
        print(f"  [FAIL] {mem_filename}: {diff_count}개 불일치")
        return False


# ──────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────

def main():
    print("=" * 60)
    print("Weight 파일 생성 시작")
    print("=" * 60)

    # ── .npy 파일 로드 ────────────────────────────────────
    required_files = [
        "conv_weight_int8.npy",
        "conv_bias_int32.npy",
        "fc_weight_int8.npy",
        "fc_bias_int32.npy",
        "quant_params.npy",
    ]
    for fname in required_files:
        if not os.path.exists(fname):
            print(f"오류: {fname} 파일이 없습니다.")
            print("quantize_weights.py를 먼저 실행하세요.")
            return

    conv_w    = np.load("conv_weight_int8.npy")    # [8, 1, 3, 3] int8
    conv_b    = np.load("conv_bias_int32.npy")     # [8] int32
    fc_w      = np.load("fc_weight_int8.npy")      # [10, 1352] int8
    fc_b      = np.load("fc_bias_int32.npy")       # [10] int32
    params    = np.load("quant_params.npy", allow_pickle=True).item()

    print("\n로드된 Weight 정보:")
    print(f"  conv_weight: {conv_w.shape}, dtype={conv_w.dtype}")
    print(f"  conv_bias:   {conv_b.shape}, dtype={conv_b.dtype}")
    print(f"  fc_weight:   {fc_w.shape},  dtype={fc_w.dtype}")
    print(f"  fc_bias:     {fc_b.shape},  dtype={fc_b.dtype}")

    # ── .mem 파일 생성 ────────────────────────────────────
    print("\n.mem 파일 생성 중...")
    write_mem_int8("weight_conv.mem",  conv_w)
    write_mem_int32("bias_conv.mem",   conv_b)
    write_mem_int8("weight_fc.mem",    fc_w)
    write_mem_int32("bias_fc.mem",     fc_b)

    # ── .mem 파일 검증 ────────────────────────────────────
    print("\n.mem 파일 검증 중...")
    verify_mem_file("weight_conv.mem", conv_w)
    verify_mem_file("weight_fc.mem",   fc_w)

    # ── C 헤더 파일 생성 ──────────────────────────────────
    print("\nC 헤더 파일 생성 중...")
    write_c_header("cnn_weights.h", conv_w, conv_b, fc_w, fc_b, params)

    # ── 최종 요약 ─────────────────────────────────────────
    print("\n" + "=" * 60)
    print("파일 생성 완료 요약")
    print("=" * 60)
    print("RTL 시뮬레이션용 (.mem):")
    print("  weight_conv.mem  → $readmemh(\"weight_conv.mem\", weight_buf)")
    print("  bias_conv.mem    → $readmemh(\"bias_conv.mem\",   bias_buf)")
    print("  weight_fc.mem    → FC Layer (PS 소프트웨어용)")
    print("  bias_fc.mem      → FC Layer (PS 소프트웨어용)")
    print()
    print("Bare-metal C용 (.h):")
    print("  cnn_weights.h    → #include \"cnn_weights.h\"")
    print()
    print("Vivado Simulator에서 .mem 파일 사용법:")
    print("  initial begin")
    print("    $readmemh(\"weight_conv.mem\", weight_buf);")
    print("  end")
    print("=" * 60)


if __name__ == "__main__":
    main()
