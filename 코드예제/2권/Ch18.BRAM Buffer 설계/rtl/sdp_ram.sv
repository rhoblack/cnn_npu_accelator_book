// =============================================================================
// sdp_ram.sv — Simple Dual-port RAM (BRAM Inference용)
// 2권 Chapter 18: BRAM Buffer 설계
//
// 기능:
//   - Write Port A: wea, addra, dina
//   - Read Port B: enb, addrb, doutb (동기 읽기 → BRAM Inference)
//   - Read-First 모드 (write와 동일 주소 read 시 이전 데이터 출력)
//   - ram_style 지시어로 BRAM 강제 가능
//
// BRAM Inference 조건:
//   1. 동기 읽기 (always_ff)
//   2. 배열 크기 > 512bit
//   3. ram_style = "block" attribute
// =============================================================================

`timescale 1ns / 1ps

module sdp_ram #(
    parameter int DATA_W = 8,
    parameter int DEPTH  = 1024   // 기본값: 1024×8bit = 1KB
) (
    // Write Port A
    input  logic                        clka,
    input  logic                        wea,
    input  logic [$clog2(DEPTH)-1:0]    addra,
    input  logic [DATA_W-1:0]           dina,
    // Read Port B
    input  logic                        clkb,
    input  logic                        enb,
    input  logic [$clog2(DEPTH)-1:0]    addrb,
    output logic [DATA_W-1:0]           doutb
);

    // BRAM Inference 강제 지시어
    (* ram_style = "block" *)
    logic [DATA_W-1:0] mem [0:DEPTH-1];

    // Write (동기)
    always_ff @(posedge clka)
        if (wea) mem[addra] <= dina;

    // Read (동기 — BRAM Inference 필수 조건)
    always_ff @(posedge clkb)
        if (enb) doutb <= mem[addrb];

endmodule
