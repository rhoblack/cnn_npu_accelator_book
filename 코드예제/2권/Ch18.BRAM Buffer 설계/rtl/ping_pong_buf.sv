// ping_pong_buf.sv — Ping-Pong Feature Map Buffer
// 저장 경로: 코드예제\2권\Ch18.BRAM Buffer 설계\rtl\ping_pong_buf.sv
//
// 설명:
//   두 개의 BRAM 뱅크를 번갈아 사용하여 DMA 쓰기와
//   MAC Array 읽기를 충돌 없이 동시에 진행한다.
//
//   sel=0: Bank0=Write(DMA), Bank1=Read(MAC)
//   sel=1: Bank0=Read(MAC),  Bank1=Write(DMA)
//   frame_done 펄스마다 sel 반전.
//
// 파이프라인 효율:
//   단일 버퍼: 쓰기 완료 후 읽기 시작 (유휴 구간 발생)
//   Ping-Pong: DMA 쓰기와 MAC 읽기 항상 동시 진행 → 효율 ~100%
//
// 자원:
//   BRAM Tile: 2개 (단일 버퍼 대비 2배)
//
// 참조: 2권 Ch18.11절 (Ping-Pong Buffer 설계 패턴)

`timescale 1ns/1ps

module ping_pong_buf #(
    parameter int DEPTH  = 784,   // 28×28
    parameter int DATA_W = 8      // INT8
) (
    input  logic                      clk,
    input  logic                      rst_n,

    // ── 쓰기 포트 (DMA) ────────────────────────────────
    input  logic                      wr_en,
    input  logic [$clog2(DEPTH)-1:0]  wr_addr,
    input  logic [DATA_W-1:0]         wr_data,

    // ── 읽기 포트 (MAC Array) ──────────────────────────
    input  logic                      rd_en,
    input  logic [$clog2(DEPTH)-1:0]  rd_addr,
    output logic [DATA_W-1:0]         rd_data,

    // ── 뱅크 전환 제어 ─────────────────────────────────
    input  logic                      frame_done,   // 프레임 처리 완료 펄스 (1클럭)
    output logic                      wr_bank,      // 현재 DMA 쓰기 뱅크 (0 or 1)
    output logic                      rd_bank       // 현재 MAC 읽기 뱅크 (0 or 1)
);

    // ── 뱅크 선택 레지스터 ─────────────────────────────
    // sel=0: Bank0=Write, Bank1=Read
    // sel=1: Bank0=Read,  Bank1=Write
    logic sel;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) sel <= 1'b0;
        else if (frame_done) sel <= ~sel;
    end

    assign wr_bank = sel;
    assign rd_bank = ~sel;

    // ── BRAM Bank 0 ────────────────────────────────────
    (* ram_style = "block" *)
    logic [DATA_W-1:0] bank0 [0:DEPTH-1];

    always_ff @(posedge clk) begin
        if (wr_en && !sel) bank0[wr_addr] <= wr_data;  // sel=0: Bank0=Write
    end

    // ── BRAM Bank 1 ────────────────────────────────────
    (* ram_style = "block" *)
    logic [DATA_W-1:0] bank1 [0:DEPTH-1];

    always_ff @(posedge clk) begin
        if (wr_en && sel) bank1[wr_addr] <= wr_data;   // sel=1: Bank1=Write
    end

    // ── 읽기 포트 MUX ──────────────────────────────────
    // sel=0 → Bank1 읽기 | sel=1 → Bank0 읽기
    logic [DATA_W-1:0] rd0, rd1;
    always_ff @(posedge clk) if (rd_en) rd0 <= bank0[rd_addr];
    always_ff @(posedge clk) if (rd_en) rd1 <= bank1[rd_addr];

    // 읽기 MUX: sel과 1클럭 동기화
    logic sel_r;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) sel_r <= 1'b0;
        else        sel_r <= sel;
    end

    assign rd_data = sel_r ? rd0 : rd1;

endmodule
