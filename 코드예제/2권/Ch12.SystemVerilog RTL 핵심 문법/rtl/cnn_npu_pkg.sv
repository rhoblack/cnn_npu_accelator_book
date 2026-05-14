// =============================================================================
// cnn_npu_pkg.sv
// CNN NPU 공통 파라미터 패키지
// 2권 Chapter 12 — SystemVerilog RTL 핵심 문법
// =============================================================================
// 사용법: module my_module import cnn_npu_pkg::*; ( ... );
// =============================================================================

package cnn_npu_pkg;

    // -------------------------------------------------------------------------
    // 데이터 타입 파라미터
    // -------------------------------------------------------------------------
    parameter int DATA_WIDTH  = 8;    // INT8 입력/가중치 비트 폭
    parameter int ACC_WIDTH   = 32;   // INT32 누산기 비트 폭
    parameter int BIAS_WIDTH  = 32;   // INT32 바이어스 비트 폭
    parameter int OUT_WIDTH   = 8;    // INT8 출력 비트 폭

    // -------------------------------------------------------------------------
    // CNN 모델 구조 파라미터 (MNIST 교육용)
    // -------------------------------------------------------------------------
    parameter int KERNEL_SIZE = 3;    // 3×3 Convolution
    parameter int KERNEL_SQ   = KERNEL_SIZE * KERNEL_SIZE; // 9
    parameter int NUM_FILTER  = 8;    // 출력 필터 수
    parameter int NUM_CHANNEL = 1;    // 입력 채널 수 (Grayscale)
    parameter int IMG_WIDTH   = 28;   // MNIST 입력 폭
    parameter int IMG_HEIGHT  = 28;   // MNIST 입력 높이

    // -------------------------------------------------------------------------
    // 출력 Feature Map 크기 (Padding=1, Stride=1)
    // -------------------------------------------------------------------------
    parameter int OFMAP_WIDTH  = IMG_WIDTH;   // Same Padding: 28
    parameter int OFMAP_HEIGHT = IMG_HEIGHT;  // Same Padding: 28

    // -------------------------------------------------------------------------
    // 풀링 파라미터 (2×2 Max Pooling)
    // -------------------------------------------------------------------------
    parameter int POOL_SIZE    = 2;
    parameter int POOL_WIDTH   = OFMAP_WIDTH  / POOL_SIZE; // 14
    parameter int POOL_HEIGHT  = OFMAP_HEIGHT / POOL_SIZE; // 14

    // -------------------------------------------------------------------------
    // Zybo Z7-20 리소스 제한
    // -------------------------------------------------------------------------
    parameter int MAX_DSP     = 220;  // DSP48E1 최대 수
    parameter int MAX_BRAM36  = 140;  // BRAM36 최대 수
    parameter int MAX_LUT     = 53200;
    parameter int MAX_FF      = 106400;

    // -------------------------------------------------------------------------
    // AXI 파라미터
    // -------------------------------------------------------------------------
    parameter int AXI_DATA_WIDTH = 32;
    parameter int AXI_ADDR_WIDTH = 32;
    parameter int AXI_ID_WIDTH   = 4;

    // -------------------------------------------------------------------------
    // Re-quantization 이동 비트 수
    // -------------------------------------------------------------------------
    parameter int REQUANT_SHIFT = 16; // INT32 → INT8 변환 시 오른쪽 이동

    // -------------------------------------------------------------------------
    // 타입 정의
    // -------------------------------------------------------------------------
    typedef logic signed [DATA_WIDTH-1:0]  int8_t;
    typedef logic signed [ACC_WIDTH-1:0]   int32_t;
    typedef logic        [AXI_DATA_WIDTH-1:0] axi_data_t;

endpackage
