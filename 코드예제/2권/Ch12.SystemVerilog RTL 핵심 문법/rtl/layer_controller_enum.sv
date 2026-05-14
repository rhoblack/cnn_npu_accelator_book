// =============================================================================
// layer_controller_enum.sv
// typedef enum + always_ff/comb 완전 구현 예제
// 2권 Chapter 12 — SystemVerilog RTL 핵심 문법
// =============================================================================
// FSM 상태: IDLE → LOAD_WEIGHT → LOAD_INPUT → COMPUTE → STORE_OUTPUT → DONE
// 설계 패턴: always_ff (상태 레지스터) + always_comb (다음 상태 + 출력)
// =============================================================================

`timescale 1ns/1ps

module layer_controller_enum (
    input  logic clk,
    input  logic rst,               // 동기 리셋, 활성 하이
    input  logic start,             // 레이어 연산 시작 트리거
    // 완료 신호 (각 서브 모듈에서 입력)
    input  logic load_weight_done,
    input  logic load_input_done,
    input  logic compute_done,
    input  logic store_done,
    // 제어 출력
    output logic load_weight_en,
    output logic load_input_en,
    output logic compute_en,
    output logic store_en,
    output logic busy,
    output logic done,
    // 디버그용 상태 출력
    output logic [2:0] state_dbg
);

    // -------------------------------------------------------------------------
    // FSM 상태 열거형 선언
    // -------------------------------------------------------------------------
    typedef enum logic [2:0] {
        IDLE         = 3'b000,
        LOAD_WEIGHT  = 3'b001,
        LOAD_INPUT   = 3'b010,
        COMPUTE      = 3'b011,
        STORE_OUTPUT = 3'b100,
        DONE_STATE   = 3'b101,
        ERROR        = 3'b110
    } state_t;

    state_t state, next_state;

    // -------------------------------------------------------------------------
    // 상태 레지스터 (always_ff)
    // -------------------------------------------------------------------------
    always_ff @(posedge clk) begin
        if (rst)
            state <= IDLE;
        else
            state <= next_state;
    end

    // -------------------------------------------------------------------------
    // 다음 상태 + 출력 로직 (always_comb)
    // -------------------------------------------------------------------------
    always_comb begin
        // 기본값: 상태 유지, 출력 비활성
        next_state      = state;
        load_weight_en  = 1'b0;
        load_input_en   = 1'b0;
        compute_en      = 1'b0;
        store_en        = 1'b0;
        busy            = 1'b1;   // 기본: 동작 중
        done            = 1'b0;

        case (state)
            IDLE: begin
                busy = 1'b0;
                if (start)
                    next_state = LOAD_WEIGHT;
            end

            LOAD_WEIGHT: begin
                load_weight_en = 1'b1;
                if (load_weight_done)
                    next_state = LOAD_INPUT;
            end

            LOAD_INPUT: begin
                load_input_en = 1'b1;
                if (load_input_done)
                    next_state = COMPUTE;
            end

            COMPUTE: begin
                compute_en = 1'b1;
                if (compute_done)
                    next_state = STORE_OUTPUT;
            end

            STORE_OUTPUT: begin
                store_en = 1'b1;
                if (store_done)
                    next_state = DONE_STATE;
            end

            DONE_STATE: begin
                done       = 1'b1;
                busy       = 1'b0;
                next_state = IDLE;
            end

            ERROR: begin
                busy       = 1'b0;
                next_state = IDLE; // 리셋 대기
            end

            default: begin
                next_state = ERROR;
            end
        endcase
    end

    // -------------------------------------------------------------------------
    // 디버그 출력
    // -------------------------------------------------------------------------
    assign state_dbg = state;

endmodule
