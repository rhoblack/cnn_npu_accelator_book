// multi_bank_fmap_buf.sv — 멀티 뱅크 Feature Map Buffer (8채널 병렬)
// 저장 경로: 코드예제\2권\Ch18.BRAM Buffer 설계\rtl\multi_bank_fmap_buf.sv
//
// 설명:
//   CNN 멀티 채널 Feature Map 병렬 저장/읽기.
//   채널마다 독립된 BRAM 뱅크를 할당하여 단일 클럭에
//   NUM_CH개 채널의 픽셀 데이터를 동시에 읽을 수 있다.
//
// 성능:
//   읽기 대역폭 = NUM_CH × DATA_W bit / 클럭
//   예: 8채널 × 8bit = 64bit/클럭 (단일 BRAM 대비 8배)
//
// 자원:
//   BRAM Tile = NUM_CH개 (채널당 1개, DEPTH×DATA_W bit 기준)
//
// 참조: 2권 Ch18.11절 (멀티 뱅크 설계 패턴)

`timescale 1ns/1ps

module multi_bank_fmap_buf #(
    parameter int NUM_CH  = 8,    // 채널 수 = BRAM 뱅크 수
    parameter int DEPTH   = 784,  // 28×28 = 784
    parameter int DATA_W  = 8     // INT8
) (
    // ── Write Port (DMA) ──────────────────────────────
    input  logic                         clka,
    input  logic [NUM_CH-1:0]            wea,         // 채널별 쓰기 인에이블
    input  logic [$clog2(DEPTH)-1:0]     addra,       // 공통 쓰기 주소
    input  logic [DATA_W-1:0]            dina [0:NUM_CH-1],  // 채널별 쓰기 데이터

    // ── Read Port (MAC Array) ─────────────────────────
    input  logic                         clkb,
    input  logic                         enb,          // 공통 읽기 인에이블
    input  logic [$clog2(DEPTH)-1:0]     addrb,        // 공통 읽기 주소
    output logic [DATA_W-1:0]            doutb [0:NUM_CH-1]  // 채널별 읽기 데이터
);

    genvar ch;
    generate
        for (ch = 0; ch < NUM_CH; ch++) begin : g_bank
            // 채널별 독립 BRAM 뱅크
            (* ram_style = "block" *)
            logic [DATA_W-1:0] mem [0:DEPTH-1];

            // 쓰기: 채널별 wea 개별 제어
            always_ff @(posedge clka) begin
                if (wea[ch]) mem[addra] <= dina[ch];
            end

            // 읽기: 공통 주소 동기 읽기
            always_ff @(posedge clkb) begin
                if (enb) doutb[ch] <= mem[addrb];
            end
        end
    endgenerate

endmodule
