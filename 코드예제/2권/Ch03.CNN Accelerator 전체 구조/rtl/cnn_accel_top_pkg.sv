// cnn_accel_top_pkg.sv
// =====================
// 2권 Chapter 3 - CNN Accelerator 전체 구조 파라미터 패키지
//
// 용도:
//   2권 전체 CNN 가속기 설계에서 공통으로 사용하는 파라미터와
//   타입 정의를 한 곳에 모아 관리한다.
//
// 사용법:
//   import cnn_accel_pkg::*;
//   (모든 CNN 가속기 모듈의 상단에 import)

`timescale 1ns/1ps

package cnn_accel_pkg;

    // ──────────────────────────────────────────
    // 모델 파라미터 (MNIST CNN 기준)
    // ──────────────────────────────────────────

    // 입력 Feature Map 크기
    parameter int INPUT_H       = 28;   // 입력 높이 (픽셀)
    parameter int INPUT_W       = 28;   // 입력 너비 (픽셀)
    parameter int INPUT_CH      = 1;    // 입력 채널 수 (Grayscale)

    // Conv Layer 파라미터
    parameter int KERNEL_H      = 3;    // 커널 높이
    parameter int KERNEL_W      = 3;    // 커널 너비
    parameter int NUM_FILTERS   = 8;    // 출력 필터 수
    parameter int STRIDE        = 1;    // Stride
    parameter int PADDING       = 0;    // Padding (Valid Convolution)

    // Conv 출력 크기 (Padding=0, Stride=1 기준)
    parameter int CONV_OUT_H    = INPUT_H - KERNEL_H + 1;  // 26
    parameter int CONV_OUT_W    = INPUT_W - KERNEL_W + 1;  // 26

    // Max Pooling 파라미터
    parameter int POOL_SIZE     = 2;    // 2×2 Pooling
    parameter int POOL_STRIDE   = 2;    // Pooling Stride

    // Pooling 출력 크기
    parameter int POOL_OUT_H    = CONV_OUT_H / POOL_SIZE;  // 13
    parameter int POOL_OUT_W    = CONV_OUT_W / POOL_SIZE;  // 13

    // FC Layer 파라미터
    parameter int FC_IN_SIZE    = POOL_OUT_H * POOL_OUT_W * NUM_FILTERS;  // 1352
    parameter int FC_OUT_SIZE   = 10;   // 분류 클래스 수 (0~9)

    // ──────────────────────────────────────────
    // 데이터 비트폭 파라미터
    // ──────────────────────────────────────────

    parameter int DATA_W        = 8;    // INT8 (activation, weight)
    parameter int ACCUM_W       = 32;   // INT32 accumulator
    parameter int BIAS_W        = 32;   // INT32 bias
    parameter int DSP_P_W       = 48;   // DSP48E1 P 출력 비트폭

    // ──────────────────────────────────────────
    // AXI4-Lite 레지스터 맵 (주소 오프셋)
    // ──────────────────────────────────────────

    parameter logic [5:0] REG_CTRL          = 6'h00;  // [0]:Start [1]:SoftReset
    parameter logic [5:0] REG_STATUS        = 6'h04;  // [0]:Busy [1]:Done [2]:Error
    parameter logic [5:0] REG_INPUT_ADDR    = 6'h08;  // Input FM DDR 주소
    parameter logic [5:0] REG_WEIGHT_ADDR   = 6'h0C;  // Weight DDR 주소
    parameter logic [5:0] REG_OUTPUT_ADDR   = 6'h10;  // Output FM DDR 주소
    parameter logic [5:0] REG_INPUT_SIZE    = 6'h14;  // [15:8]:H, [7:0]:W
    parameter logic [5:0] REG_FILTER_CFG    = 6'h18;  // [7:0]:필터수, [15:8]:입력채널수
    parameter logic [5:0] REG_SCALE_OUT     = 6'h1C;  // Re-quantization Scale (Q8.8)

    // ──────────────────────────────────────────
    // AXI4-Stream 파라미터
    // ──────────────────────────────────────────

    parameter int AXIS_DATA_W   = 32;   // TDATA 비트폭 (INT8 × 4 패킹)
    parameter int AXIS_KEEP_W   = 4;    // TKEEP 비트폭

    // ──────────────────────────────────────────
    // BRAM 파라미터
    // ──────────────────────────────────────────

    parameter int FM_BUF_DEPTH  = 4096; // Feature Map 버퍼 깊이 (주소 수)
    parameter int WT_BUF_DEPTH  = 128;  // Weight 버퍼 깊이
    parameter int OUT_BUF_DEPTH = 4096; // Output 버퍼 깊이

    // ──────────────────────────────────────────
    // Layer Controller FSM 상태 정의
    // ──────────────────────────────────────────

    typedef enum logic [3:0] {
        ST_IDLE         = 4'h0,
        ST_LOAD_WEIGHT  = 4'h1,
        ST_WAIT_DMA_IN  = 4'h2,
        ST_CONV_RUN     = 4'h3,
        ST_FILTER_DONE  = 4'h4,
        ST_POOL_RUN     = 4'h5,
        ST_STORE_OUTPUT = 4'h6,
        ST_WAIT_DMA_OUT = 4'h7,
        ST_DONE         = 4'h8,
        ST_ERROR        = 4'h9
    } layer_ctrl_state_t;

    // ──────────────────────────────────────────
    // 유틸리티 함수
    // ──────────────────────────────────────────

    // INT8을 18비트로 부호 확장 (DSP48E1 A/B 포트용)
    function automatic logic signed [17:0] sign_ext_8to18(
        input logic signed [7:0] data_in
    );
        return {{10{data_in[7]}}, data_in};
    endfunction

    // clog2: 비트폭 계산용 (파라미터에서 주소 비트 계산)
    function automatic int clog2(input int n);
        int result;
        result = 0;
        while ((1 << result) < n) result++;
        return result;
    endfunction

endpackage
