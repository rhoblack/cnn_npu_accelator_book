"""
dma_size_calculator.py
Chapter 36 — DMA 전송 크기 및 버퍼 정렬 계산기

CNN 가속기 DMA 설정에 필요한 전송 크기, 버퍼 크기,
정렬 요구사항을 자동으로 계산한다.

실행: python dma_size_calculator.py
"""


def calc_dma_params(img_h: int, img_w: int,
                    channels_in: int,
                    channels_out: int,
                    dtype_bytes: int = 1,
                    align_bytes: int = 64,
                    pool_stride: int = 2) -> dict:
    """
    CNN DMA 전송 파라미터 계산.

    Parameters
    ----------
    img_h, img_w   : 입력 Feature Map 크기
    channels_in    : 입력 채널 수
    channels_out   : 출력 채널 수 (필터 수)
    dtype_bytes    : 데이터 타입 크기 (INT8=1)
    align_bytes    : 버퍼 정렬 크기 (AXI DMA 권장: 64)
    pool_stride    : MaxPool 스트라이드

    Returns
    -------
    dict: 각 파라미터 계산 결과
    """
    def align_up(x, a):
        return ((x + a - 1) // a) * a

    # 입력 Feature Map
    input_pixels  = img_h * img_w * channels_in
    input_bytes   = input_pixels * dtype_bytes
    input_aligned = align_up(input_bytes, align_bytes)

    # AXI4-Stream beat 수 (32bit TDATA = INT8×4)
    input_beats   = input_bytes // 4
    input_beats_r = (input_bytes + 3) // 4  # 올림

    # 출력 Feature Map (Same Padding, MaxPool 2×2)
    out_h = img_h // pool_stride
    out_w = img_w // pool_stride
    output_pixels  = out_h * out_w * channels_out
    output_bytes   = output_pixels * dtype_bytes
    output_aligned = align_up(output_bytes, align_bytes)
    output_beats   = output_bytes // 4
    output_beats_r = (output_bytes + 3) // 4

    # Weight 크기 (3×3 × channels_in × channels_out)
    weight_bytes   = 3 * 3 * channels_in * channels_out * dtype_bytes
    weight_aligned = align_up(weight_bytes, align_bytes)

    return {
        "input": {
            "pixels": input_pixels,
            "bytes":  input_bytes,
            "aligned_bytes": input_aligned,
            "beats_32bit": input_beats,
        },
        "output": {
            "shape":  f"{out_h}×{out_w}×{channels_out}",
            "pixels": output_pixels,
            "bytes":  output_bytes,
            "aligned_bytes": output_aligned,
            "beats_32bit": output_beats,
        },
        "weight": {
            "bytes":  weight_bytes,
            "aligned_bytes": weight_aligned,
        },
        "total_ddr_bytes": input_aligned + output_aligned + weight_aligned,
    }


def check_dma_limit(transfer_size: int, max_bits: int = 23) -> bool:
    """Transfer Length 레지스터 비트폭 제한 확인."""
    max_size = (1 << max_bits)
    ok = transfer_size < max_size
    print(f"Transfer size: {transfer_size} bytes | "
          f"DMA limit ({max_bits}bit): {max_size} bytes | "
          f"{'OK' if ok else 'EXCEEDS LIMIT!'}")
    return ok


def print_c_defines(params: dict, prefix: str = "CNN") -> None:
    """계산 결과를 C 매크로 정의 형태로 출력."""
    print(f"\n// Auto-generated DMA buffer defines")
    print(f"#define {prefix}_INPUT_SIZE     {params['input']['bytes']}U")
    print(f"#define {prefix}_INPUT_ALIGNED  {params['input']['aligned_bytes']}U")
    print(f"#define {prefix}_OUTPUT_SIZE    {params['output']['bytes']}U")
    print(f"#define {prefix}_OUTPUT_ALIGNED {params['output']['aligned_bytes']}U")
    print(f"#define {prefix}_WEIGHT_SIZE    {params['weight']['bytes']}U")
    print(f"#define {prefix}_TOTAL_DDR      {params['total_ddr_bytes']}U")
    print(f"// Buffer declarations:")
    print(f"// uint8_t input_buf [{params['input']['aligned_bytes']}] __attribute__((aligned(64)));")
    print(f"// uint8_t output_buf[{params['output']['aligned_bytes']}] __attribute__((aligned(64)));")
    print(f"// int8_t  weight_buf[{params['weight']['aligned_bytes']}] __attribute__((aligned(64)));")


if __name__ == "__main__":
    print("=" * 60)
    print("MNIST CNN (28×28, 1ch→8ch, MaxPool 2×2) DMA 파라미터")
    print("=" * 60)
    params = calc_dma_params(
        img_h=28, img_w=28,
        channels_in=1, channels_out=8,
        dtype_bytes=1, align_bytes=64, pool_stride=2
    )
    print(f"\n[입력]")
    print(f"  픽셀 수     : {params['input']['pixels']}")
    print(f"  전송 크기   : {params['input']['bytes']} bytes")
    print(f"  정렬 후 크기: {params['input']['aligned_bytes']} bytes")
    print(f"  AXIS beat 수: {params['input']['beats_32bit']} beat (32bit)")
    print(f"\n[출력]  shape={params['output']['shape']}")
    print(f"  픽셀 수     : {params['output']['pixels']}")
    print(f"  전송 크기   : {params['output']['bytes']} bytes")
    print(f"  정렬 후 크기: {params['output']['aligned_bytes']} bytes")
    print(f"  AXIS beat 수: {params['output']['beats_32bit']} beat")
    print(f"\n[Weight]")
    print(f"  크기        : {params['weight']['bytes']} bytes")
    print(f"  정렬 후 크기: {params['weight']['aligned_bytes']} bytes")
    print(f"\n[총 DDR 사용]: {params['total_ddr_bytes']} bytes")
    print()
    check_dma_limit(params['input']['bytes'])
    check_dma_limit(params['output']['bytes'])
    print_c_defines(params)
