// =============================================================================
// feature_map_buf.sv — Feature Map Buffer
// 2권 Chapter 18: BRAM Buffer 설계
//
// 기능:
//   - MNIST 28×28 = 784 bytes 저장 (INT8)
//   - Simple Dual-port: DMA → Write, Line Buffer → Read
//   - BRAM Inference 조건 만족 (동기 읽기)
// =============================================================================

`timescale 1ns / 1ps

module feature_map_buf #(
    parameter int IMG_W  = 28,
    parameter int IMG_H  = 28,
    parameter int DATA_W = 8
) (
    // Write port (DMA)
    input  logic                        clka,
    input  logic                        wea,
    input  logic [9:0]                  addra,   // 0~783
    input  logic [DATA_W-1:0]           dina,
    // Read port (Line Buffer / MAC Array)
    input  logic                        clkb,
    input  logic                        enb,
    input  logic [9:0]                  addrb,
    output logic [DATA_W-1:0]           doutb,
    // 상태
    output logic                        full     // 전체 픽셀 로드 완료
);

    localparam int DEPTH = IMG_W * IMG_H;  // 784

    (* ram_style = "block" *)
    logic [DATA_W-1:0] mem [0:DEPTH-1];

    // 로드 카운터
    logic [9:0] wr_cnt;

    always_ff @(posedge clka) begin
        if (wea) begin
            mem[addra] <= dina;
            wr_cnt     <= (addra == DEPTH-1) ? 10'd0 : addra + 1'b1;
        end
    end

    assign full = (wr_cnt == DEPTH);

    // Read (동기)
    always_ff @(posedge clkb)
        if (enb) doutb <= mem[addrb];

endmodule
