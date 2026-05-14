// =============================================================================
// ping_pong_buffer.sv
// Ping-Pong Buffer — 두 뱅크 교대 사용으로 연속 Write/Read 지원
//
// 저장 경로: 코드예제\2권\Ch19.FIFO와 Stream Buffer 설계\rtl\ping_pong_buffer.sv
// 교재: 2권 Chapter 19. FIFO와 Stream Buffer 설계 (19.3b절)
//
// 기능:
//   - Bank A / Bank B 교대 사용 (bank_sel 1비트 제어)
//   - Write 완료(wr_done) 시 bank_sel 전환
//   - Read 측은 Write 중인 뱅크와 반대 뱅크에서 읽음
//   - CNN Line 단위 처리 지원 (LINE_W 픽셀 = 1 뱅크 크기)
//
// 파라미터:
//   DATA_W : 데이터 비트 폭 (기본 8, INT8 픽셀)
//   LINE_W : 라인 폭 (픽셀 수, 기본 28 = MNIST 한 행)
// =============================================================================

`timescale 1ns/1ps

module ping_pong_buffer #(
    parameter int DATA_W = 8,
    parameter int LINE_W = 28
) (
    input  logic                    clk,
    input  logic                    rst,

    // ----- Write 포트 (DMA 또는 스트림 입력) -----
    input  logic [DATA_W-1:0]       wr_data,
    input  logic                    wr_en,
    output logic                    wr_ready,    // 쓰기 가능 여부
    output logic                    wr_done,     // 라인 1개 채움 완료

    // ----- Read 포트 (MAC Array) -----
    input  logic [$clog2(LINE_W)-1:0] rd_addr,
    output logic [DATA_W-1:0]         rd_data,
    output logic                      rd_valid    // 읽기 유효 (뱅크에 데이터 있음)
);

    localparam int ADDR_W = $clog2(LINE_W);

    // -------------------------------------------------------------------------
    // 내부 메모리 (Bank A, Bank B)
    // -------------------------------------------------------------------------
    logic [DATA_W-1:0] bank_a [0:LINE_W-1];
    logic [DATA_W-1:0] bank_b [0:LINE_W-1];

    // bank_sel: 0 = Write→A, Read→B
    //           1 = Write→B, Read→A
    logic              bank_sel;
    logic [ADDR_W:0]   wr_cnt;       // 현재 라인에서 쓴 픽셀 수
    logic              bank_rdy;     // 읽기 뱅크에 유효한 데이터 있음

    // -------------------------------------------------------------------------
    // 쓰기 포트
    // -------------------------------------------------------------------------
    assign wr_ready = (wr_cnt < LINE_W[ADDR_W:0]);
    assign wr_done  = wr_en && (wr_cnt == (LINE_W - 1));

    always_ff @(posedge clk) begin
        if (rst) begin
            wr_cnt   <= '0;
            bank_sel <= 1'b0;
            bank_rdy <= 1'b0;
        end else begin
            if (wr_en && wr_ready) begin
                if (!bank_sel)
                    bank_a[wr_cnt[ADDR_W-1:0]] <= wr_data;
                else
                    bank_b[wr_cnt[ADDR_W-1:0]] <= wr_data;

                if (wr_cnt == (LINE_W - 1)) begin
                    wr_cnt   <= '0;
                    bank_sel <= ~bank_sel;   // 뱅크 전환
                    bank_rdy <= 1'b1;        // 읽기 뱅크 유효
                end else begin
                    wr_cnt <= wr_cnt + 1'b1;
                end
            end
        end
    end

    // -------------------------------------------------------------------------
    // 읽기 포트 (bank_sel과 반대 뱅크)
    // -------------------------------------------------------------------------
    always_ff @(posedge clk) begin
        if (!bank_sel)
            rd_data <= bank_b[rd_addr];
        else
            rd_data <= bank_a[rd_addr];
    end

    assign rd_valid = bank_rdy;

endmodule
