// =============================================================================
// line_buffer.sv
// Line Buffer — 2권 Chapter 22
//
// 기능: W-1 깊이 지연을 제공하는 단일 Line Buffer
//       USE_BRAM=0: Shift Register 기반 (FF 체인)
//       USE_BRAM=1: BRAM Circular Buffer 기반
//
// 파라미터:
//   DATA_W  : 픽셀 데이터 비트폭 (기본 8)
//   IMG_W   : Feature Map 열 수 (기본 28)
//   USE_BRAM: 0=Shift Register, 1=BRAM
//
// 포트:
//   clk       : 시스템 클럭
//   rst_n     : Active-low 동기 리셋
//   wr_en     : 쓰기 인에이블 (pixel_valid)
//   data_in   : 입력 픽셀
//   data_out  : W-1 클럭 지연된 출력 픽셀
// =============================================================================

`timescale 1ns / 1ps

module line_buffer #(
    parameter int DATA_W  = 8,
    parameter int IMG_W   = 28,
    parameter int USE_BRAM = 0
) (
    input  logic                  clk,
    input  logic                  rst_n,
    input  logic                  wr_en,
    input  logic [DATA_W-1:0]     data_in,
    output logic [DATA_W-1:0]     data_out
);

// -----------------------------------------------------------------------
// 방법 1: Shift Register 기반 (USE_BRAM=0)
// -----------------------------------------------------------------------
generate if (USE_BRAM == 0) begin : gen_sr
    // IMG_W-1개의 FF 체인
    // sr[0] = 가장 최신 입력, sr[IMG_W-2] = W-1 클럭 지연된 출력
    logic [DATA_W-1:0] sr [0:IMG_W-2];

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            for (int i = 0; i < IMG_W-1; i++)
                sr[i] <= '0;
        end else if (wr_en) begin
            sr[0] <= data_in;
            for (int i = 1; i < IMG_W-1; i++)
                sr[i] <= sr[i-1];
        end
    end

    assign data_out = sr[IMG_W-2];

end else begin : gen_bram
// -----------------------------------------------------------------------
// 방법 2: BRAM Circular Buffer 기반 (USE_BRAM=1)
//
// BRAM 깊이: IMG_W (원형 버퍼)
// wr_ptr - rd_ptr = IMG_W - 1
// BRAM Read Latency = 1 클럭 → rd_ptr를 1 클럭 앞당겨 보정
// -----------------------------------------------------------------------
    localparam int DEPTH = IMG_W;
    localparam int PTR_W = $clog2(DEPTH);

    // BRAM 추론용 배열 (Vivado: RAMB18/36 Inference)
    (* ram_style = "block" *)
    logic [DATA_W-1:0] mem [0:DEPTH-1];

    logic [PTR_W-1:0] wr_ptr;
    logic [PTR_W-1:0] rd_ptr;
    logic [DATA_W-1:0] rd_data;

    // wr_ptr 관리
    always_ff @(posedge clk) begin
        if (!rst_n) begin
            wr_ptr <= '0;
        end else if (wr_en) begin
            if (wr_ptr == DEPTH-1)
                wr_ptr <= '0;
            else
                wr_ptr <= wr_ptr + 1;
        end
    end

    // rd_ptr: wr_ptr보다 1 앞서 읽어 BRAM Read Latency 보정
    // rd_ptr = wr_ptr - (IMG_W - 1) - 1 (mod DEPTH)
    // 초기화: rd_ptr = DEPTH - IMG_W + 1 (언더플로 방지)
    always_ff @(posedge clk) begin
        if (!rst_n) begin
            // wr_ptr=0 기준으로 rd_ptr = (0 - IMG_W + 1 + DEPTH) % DEPTH
            // = DEPTH - IMG_W + 1
            rd_ptr <= PTR_W'(DEPTH - IMG_W + 1);
        end else if (wr_en) begin
            if (rd_ptr == DEPTH-1)
                rd_ptr <= '0;
            else
                rd_ptr <= rd_ptr + 1;
        end
    end

    // BRAM 쓰기
    always_ff @(posedge clk) begin
        if (wr_en)
            mem[wr_ptr] <= data_in;
    end

    // BRAM 읽기 (동기 1클럭 지연)
    always_ff @(posedge clk) begin
        if (!rst_n)
            rd_data <= '0;
        else
            rd_data <= mem[rd_ptr];
    end

    assign data_out = rd_data;

end
endgenerate

endmodule
