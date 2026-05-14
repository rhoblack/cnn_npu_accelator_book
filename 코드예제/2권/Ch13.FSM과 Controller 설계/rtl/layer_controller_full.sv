// =============================================================================
// layer_controller_full.sv
// CNN NPU Layer Controller — Start/Busy/Done + Timeout + Error 완전 구현
// 2권 Chapter 13 — FSM과 Controller 설계
// =============================================================================
// FSM 상태: IDLE → LOAD_WEIGHT → LOAD_INPUT → COMPUTE → STORE_OUTPUT → DONE
// 추가 기능: Timeout 검출, Error 상태, Error 코드 레지스터
// =============================================================================

`timescale 1ns/1ps

module layer_controller_full #(
    parameter int TIMEOUT_CLOCKS = 1000,   // 타임아웃 클럭 수 (100 MHz → 10 us)
    parameter int KERNEL_SQ      = 9,      // 3×3 MAC 연산 클럭 수
    parameter int WEIGHT_NUM     = 9       // 가중치 수
) (
    input  logic clk,
    input  logic rst,            // 동기 리셋, 활성 하이
    // PS 인터페이스
    input  logic start,          // AXI4-Lite Start bit (에지 검출됨)
    input  logic sw_reset,       // 소프트웨어 리셋 (Error 복구)
    // 하위 모듈 완료 신호
    input  logic load_weight_done,
    input  logic load_input_done,
    input  logic store_done,
    // 하위 모듈 제어 출력
    output logic load_weight_en,
    output logic load_input_en,
    output logic compute_en,
    output logic store_en,
    // PS 상태 출력
    output logic busy,
    output logic done,
    output logic error_flag,
    output logic [3:0] error_code,
    // 디버그
    output logic [2:0] state_dbg
);

    // =========================================================================
    // FSM 상태 열거형
    // =========================================================================
    typedef enum logic [2:0] {
        IDLE         = 3'b000,
        LOAD_WEIGHT  = 3'b001,
        LOAD_INPUT   = 3'b010,
        COMPUTE      = 3'b011,
        STORE_OUTPUT = 3'b100,
        DONE_STATE   = 3'b101,
        ERROR        = 3'b110
    } state_t;

    typedef enum logic [3:0] {
        ERR_NONE            = 4'h0,
        ERR_TIMEOUT_WEIGHT  = 4'h1,
        ERR_TIMEOUT_INPUT   = 4'h2,
        ERR_TIMEOUT_COMPUTE = 4'h3,
        ERR_TIMEOUT_STORE   = 4'h4
    } error_code_t;

    state_t      state, next_state;
    error_code_t err_code_reg;

    // =========================================================================
    // 타임아웃 카운터
    // =========================================================================
    logic [$clog2(TIMEOUT_CLOCKS)-1:0] timeout_cnt;
    logic timeout;

    always_ff @(posedge clk) begin
        if (rst || state == IDLE || state == DONE_STATE || state == ERROR)
            timeout_cnt <= '0;
        else
            timeout_cnt <= timeout_cnt + 1'b1;
    end

    assign timeout = (timeout_cnt == TIMEOUT_CLOCKS[$clog2(TIMEOUT_CLOCKS)-1:0] - 1'b1);

    // =========================================================================
    // MAC 연산 카운터 (COMPUTE 상태에서 KERNEL_SQ 클럭 카운트)
    // =========================================================================
    logic [$clog2(KERNEL_SQ):0] mac_cnt;
    logic compute_done;

    always_ff @(posedge clk) begin
        if (rst || state != COMPUTE)
            mac_cnt <= '0;
        else if (compute_en)
            mac_cnt <= mac_cnt + 1'b1;
    end

    assign compute_done = compute_en & (mac_cnt == KERNEL_SQ[$clog2(KERNEL_SQ):0] - 1'b1);

    // =========================================================================
    // 에러 코드 레지스터
    // =========================================================================
    always_ff @(posedge clk) begin
        if (rst)
            err_code_reg <= ERR_NONE;
        else if (next_state == ERROR) begin
            case (state)
                LOAD_WEIGHT:  err_code_reg <= ERR_TIMEOUT_WEIGHT;
                LOAD_INPUT:   err_code_reg <= ERR_TIMEOUT_INPUT;
                COMPUTE:      err_code_reg <= ERR_TIMEOUT_COMPUTE;
                STORE_OUTPUT: err_code_reg <= ERR_TIMEOUT_STORE;
                default:      err_code_reg <= ERR_NONE;
            endcase
        end
    end

    // =========================================================================
    // FSM 상태 레지스터 (always_ff)
    // =========================================================================
    always_ff @(posedge clk) begin
        if (rst)
            state <= IDLE;
        else
            state <= next_state;
    end

    // =========================================================================
    // FSM 다음 상태 + 출력 로직 (always_comb — Moore FSM)
    // =========================================================================
    always_comb begin
        // 기본값
        next_state      = state;
        load_weight_en  = 1'b0;
        load_input_en   = 1'b0;
        compute_en      = 1'b0;
        store_en        = 1'b0;
        busy            = 1'b1;
        done            = 1'b0;
        error_flag      = 1'b0;

        case (state)
            IDLE: begin
                busy = 1'b0;
                if (start) next_state = LOAD_WEIGHT;
            end

            LOAD_WEIGHT: begin
                load_weight_en = 1'b1;
                if      (load_weight_done) next_state = LOAD_INPUT;
                else if (timeout)          next_state = ERROR;
            end

            LOAD_INPUT: begin
                load_input_en = 1'b1;
                if      (load_input_done) next_state = COMPUTE;
                else if (timeout)         next_state = ERROR;
            end

            COMPUTE: begin
                compute_en = 1'b1;
                if      (compute_done) next_state = STORE_OUTPUT;
                else if (timeout)      next_state = ERROR;
            end

            STORE_OUTPUT: begin
                store_en = 1'b1;
                if      (store_done) next_state = DONE_STATE;
                else if (timeout)    next_state = ERROR;
            end

            DONE_STATE: begin
                done       = 1'b1;
                busy       = 1'b0;
                next_state = IDLE;
            end

            ERROR: begin
                error_flag = 1'b1;
                busy       = 1'b0;
                if (sw_reset) next_state = IDLE;
            end

            default: next_state = ERROR;
        endcase
    end

    // =========================================================================
    // 출력 연결
    // =========================================================================
    assign state_dbg  = state;
    assign error_code = err_code_reg;

endmodule
