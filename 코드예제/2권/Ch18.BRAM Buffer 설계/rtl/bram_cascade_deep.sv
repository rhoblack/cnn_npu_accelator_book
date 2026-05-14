// bram_cascade_deep.sv — 깊이 방향 BRAM Cascade
// 저장 경로: 코드예제\2권\Ch18.BRAM Buffer 설계\rtl\bram_cascade_deep.sv
//
// 설명:
//   NUM_BANKS개의 BRAM 뱅크를 깊이(Depth) 방향으로 연결.
//   주소 상위 비트로 뱅크를 선택하고 하위 비트가 뱅크 내부 주소를 지정.
//   단일 BRAM(4.5KB) 대비 NUM_BANKS배 용량 구성 가능.
//
// 주소 분리:
//   총 주소 = [$clog2(NUM_BANKS*BANK_DEPTH)-1 : 0]
//   뱅크 선택 = 상위 $clog2(NUM_BANKS) 비트
//   뱅크 내 주소 = 하위 $clog2(BANK_DEPTH) 비트
//
// 예시: NUM_BANKS=4, BANK_DEPTH=1024
//   총 주소 12bit → addr[11:10] = 뱅크 선택, addr[9:0] = 내부 주소
//   총 용량: 4 × 1024 × 8bit = 4KB × 4 = 16KB
//
// 참조: 2권 Ch18.12절 (BRAM Cascade)

`timescale 1ns/1ps

module bram_cascade_deep #(
    parameter int NUM_BANKS  = 4,     // 뱅크 수 (2의 거듭제곱 권장)
    parameter int BANK_DEPTH = 1024,  // 뱅크당 깊이
    parameter int DATA_W     = 8      // 데이터 폭
) (
    // ── Write Port ────────────────────────────────────
    input  logic                                       clka,
    input  logic                                       wea,
    input  logic [$clog2(NUM_BANKS*BANK_DEPTH)-1:0]   addra,  // 전체 주소
    input  logic [DATA_W-1:0]                          dina,

    // ── Read Port ─────────────────────────────────────
    input  logic                                       clkb,
    input  logic                                       enb,
    input  logic [$clog2(NUM_BANKS*BANK_DEPTH)-1:0]   addrb,  // 전체 주소
    output logic [DATA_W-1:0]                          doutb
);

    localparam int BANK_ADDR_W = $clog2(BANK_DEPTH);
    localparam int SEL_W       = $clog2(NUM_BANKS);

    // ── 주소 분리 ──────────────────────────────────────
    logic [SEL_W-1:0]       wsel, rsel;
    logic [BANK_ADDR_W-1:0] wa,   ra;

    assign wsel = addra[BANK_ADDR_W + SEL_W - 1 : BANK_ADDR_W];
    assign rsel = addrb[BANK_ADDR_W + SEL_W - 1 : BANK_ADDR_W];
    assign wa   = addra[BANK_ADDR_W - 1 : 0];
    assign ra   = addrb[BANK_ADDR_W - 1 : 0];

    // ── 뱅크별 읽기 출력 ──────────────────────────────
    logic [DATA_W-1:0] bank_dout [0:NUM_BANKS-1];
    logic [SEL_W-1:0]  rsel_r;  // 읽기 뱅크 선택 지연 동기화

    genvar b;
    generate
        for (b = 0; b < NUM_BANKS; b++) begin : g_banks
            (* ram_style = "block" *)
            logic [DATA_W-1:0] mem [0:BANK_DEPTH-1];

            // 쓰기: 선택된 뱅크만 활성화
            always_ff @(posedge clka) begin
                if (wea && (wsel == SEL_W'(b))) mem[wa] <= dina;
            end

            // 읽기: 모든 뱅크 동시 읽기 (MUX로 선택)
            always_ff @(posedge clkb) begin
                if (enb) bank_dout[b] <= mem[ra];
            end
        end
    endgenerate

    // ── 읽기 뱅크 선택 (1클럭 지연 동기화) ───────────
    always_ff @(posedge clkb) begin
        if (enb) rsel_r <= rsel;
    end

    assign doutb = bank_dout[rsel_r];

endmodule
