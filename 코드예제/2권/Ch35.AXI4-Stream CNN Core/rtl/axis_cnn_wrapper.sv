// axis_cnn_wrapper.sv
// Chapter 35 — AXI4-Stream CNN Core 래퍼
//
// AXI4-Stream Slave (입력) + CNN Core + AXI4-Stream Master (출력)
// INT8×4 패킹(32bit TDATA), TLAST 처리, Backpressure 지원
//
// 내부 구조:
//   S_AXIS → 입력 FIFO → Pixel Unpacker → CNN Core → 출력 FIFO → M_AXIS

`timescale 1ns/1ps

module axis_cnn_wrapper #(
    parameter TDATA_W   = 32,    // TDATA 비트폭 (INT8×4 = 32)
    parameter IMG_H     = 28,    // 입력 Feature Map 높이
    parameter IMG_W     = 28,    // 입력 Feature Map 너비
    parameter FIFO_DEPTH = 64    // 입력/출력 FIFO 깊이
)(
    input  logic                    aclk,
    input  logic                    aresetn,
    // AXI4-Stream Slave (입력: DMA MM2S로부터)
    input  logic [TDATA_W-1:0]      s_axis_tdata,
    input  logic                    s_axis_tvalid,
    output logic                    s_axis_tready,
    input  logic                    s_axis_tlast,
    input  logic [(TDATA_W/8)-1:0]  s_axis_tkeep,
    // AXI4-Stream Master (출력: DMA S2MM으로)
    output logic [TDATA_W-1:0]      m_axis_tdata,
    output logic                    m_axis_tvalid,
    input  logic                    m_axis_tready,
    output logic                    m_axis_tlast,
    output logic [(TDATA_W/8)-1:0]  m_axis_tkeep,
    // CNN 가속기 제어
    input  logic                    cnn_start,
    output logic                    cnn_done,
    output logic                    cnn_busy
);
    // =========================================================
    // 내부 파라미터
    // =========================================================
    localparam TOTAL_PIXELS  = IMG_H * IMG_W;        // 784 (MNIST)
    localparam TOTAL_BEATS   = TOTAL_PIXELS / 4;     // 196 (32bit 패킹)
    localparam CNT_W         = $clog2(TOTAL_BEATS + 1);
    // =========================================================
    // 입력 스트림 FIFO (Backpressure 지원)
    // 단순 구현: SRL-based shift-register FIFO
    // =========================================================
    logic [TDATA_W-1:0] in_fifo_data [0:FIFO_DEPTH-1];
    logic               in_fifo_last [0:FIFO_DEPTH-1];
    logic [$clog2(FIFO_DEPTH):0] in_wr_ptr, in_rd_ptr;
    logic in_fifo_full, in_fifo_empty;
    assign in_fifo_full  = (in_wr_ptr - in_rd_ptr == FIFO_DEPTH);
    assign in_fifo_empty = (in_wr_ptr == in_rd_ptr);
    // Slave TREADY: FIFO에 공간이 있을 때만 수락
    assign s_axis_tready = !in_fifo_full;
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            in_wr_ptr <= '0;
        end else if (s_axis_tvalid && s_axis_tready) begin
            in_fifo_data[in_wr_ptr[$clog2(FIFO_DEPTH)-1:0]] <= s_axis_tdata;
            in_fifo_last[in_wr_ptr[$clog2(FIFO_DEPTH)-1:0]] <= s_axis_tlast;
            in_wr_ptr <= in_wr_ptr + 1;
        end
    end
    // =========================================================
    // CNN Core 입력 언패킹 (32bit → 4× INT8)
    // =========================================================
    // 교육용: 단순 파이프라인 (실제 CNN Core는 Ch22-Ch26에서 구현)
    logic [7:0] pix0, pix1, pix2, pix3;
    logic core_in_valid;
    logic core_in_last;
    logic [TDATA_W-1:0] core_in_data;
    logic output_ready;
    logic core_beat_fire;

    assign output_ready = !m_axis_tvalid || m_axis_tready;
    assign core_beat_fire = core_in_valid && output_ready;

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            in_rd_ptr    <= '0;
            core_in_valid <= 1'b0;
        end else if (!in_fifo_empty && cnn_busy && output_ready) begin
            core_in_data  <= in_fifo_data[in_rd_ptr[$clog2(FIFO_DEPTH)-1:0]];
            core_in_last  <= in_fifo_last[in_rd_ptr[$clog2(FIFO_DEPTH)-1:0]];
            core_in_valid <= 1'b1;
            in_rd_ptr     <= in_rd_ptr + 1;
        end else if (output_ready) begin
            core_in_valid <= 1'b0;
        end
    end
    // INT8×4 언패킹
    assign pix0 = core_in_data[ 7: 0];
    assign pix1 = core_in_data[15: 8];
    assign pix2 = core_in_data[23:16];
    assign pix3 = core_in_data[31:24];
    // =========================================================
    // CNN FSM (Start → Busy → Done)
    // =========================================================
    typedef enum logic [1:0] {
        S_IDLE = 2'd0,
        S_BUSY = 2'd1,
        S_DONE = 2'd2
    } cnn_state_t;
    cnn_state_t state;
    logic [CNT_W-1:0] beat_cnt;
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            state    <= S_IDLE;
            beat_cnt <= '0;
            cnn_done <= 1'b0;
        end else begin
            case (state)
                S_IDLE: begin
                    cnn_done <= 1'b0;
                    if (cnn_start) begin
                        state    <= S_BUSY;
                        beat_cnt <= '0;
                    end
                end
                S_BUSY: begin
                    if (core_beat_fire && core_in_last) begin
                        state    <= S_DONE;
                        cnn_done <= 1'b1;
                    end else if (core_beat_fire) begin
                        beat_cnt <= beat_cnt + 1;
                    end
                end
                S_DONE: begin
                    cnn_done <= 1'b0;
                    state    <= S_IDLE;
                end
                default: state <= S_IDLE;
            endcase
        end
    end
    assign cnn_busy = (state == S_BUSY);
    // =========================================================
    // 출력 스트림 (패시-스루 교육용 구현)
    // 실제 CNN 출력은 CNN Core에서 생성됨 (Ch22-26 참조)
    // 여기서는 입력을 그대로 전달하는 loopback으로 구조만 시연
    // =========================================================
    logic [CNT_W-1:0] out_beat_cnt;
    localparam OUT_BEATS = (IMG_H/2) * (IMG_W/2) / 4; // MaxPool 후
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tvalid <= 1'b0;
            m_axis_tlast  <= 1'b0;
            m_axis_tdata  <= '0;
            out_beat_cnt  <= '0;
        end else begin
            if (core_beat_fire) begin
                m_axis_tvalid <= 1'b1;
                m_axis_tdata  <= core_in_data; // loopback
                out_beat_cnt  <= out_beat_cnt + 1;
                m_axis_tlast  <= (out_beat_cnt == OUT_BEATS - 1);
                if (out_beat_cnt == OUT_BEATS - 1) out_beat_cnt <= '0;
            end else if (m_axis_tready) begin
                m_axis_tvalid <= 1'b0;
                m_axis_tlast  <= 1'b0;
            end
        end
    end
    assign m_axis_tkeep = {(TDATA_W/8){1'b1}}; // 항상 4'hF

endmodule : axis_cnn_wrapper
