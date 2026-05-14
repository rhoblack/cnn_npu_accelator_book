// bram_sdp_8bit.sv
// ==================
// 2권 Chapter 2 - BRAM36 Simple Dual-Port 기본 구조
//
// Simple Dual-Port RAM:
//   포트 A: Write 전용 (Feature Map 쓰기, DMA 수신)
//   포트 B: Read 전용  (Conv Core 읽기)
//
// 특성:
//   - 데이터폭: 8비트 (INT8 Feature Map/Weight)
//   - 주소폭: 12비트 (4,096 주소 = 4,096 bytes)
//   - 읽기 지연: 1클럭 (Register Read Mode)
//   - Vivado BRAM36 자동 추론(inference)을 유도하는 표준 패턴
//
// 용도:
//   - Feature Map Buffer, Weight Buffer에 사용
//   - Vivado synthesis 후 RAMB36E1 1개로 합성되는지 확인 필요

`timescale 1ns/1ps

module bram_sdp_8bit #(
    parameter int DATA_W = 8,    // 데이터 비트폭 (INT8)
    parameter int ADDR_W = 12    // 주소 비트폭 (4096 주소)
) (
    input  logic              clk,

    // ── Write Port (포트 A) ──────────────────────────
    input  logic              wr_en,        // Write Enable
    input  logic [ADDR_W-1:0] wr_addr,      // Write 주소
    input  logic [DATA_W-1:0] wr_data,      // Write 데이터

    // ── Read Port (포트 B) ───────────────────────────
    input  logic              rd_en,        // Read Enable (선택적, 전력 절감용)
    input  logic [ADDR_W-1:0] rd_addr,      // Read 주소
    output logic [DATA_W-1:0] rd_data       // Read 데이터 (1클럭 지연)
);

    // ── 메모리 배열 선언 ──────────────────────────────
    // Vivado BRAM 추론 조건:
    //   1. 2D 배열로 선언
    //   2. always_ff 블록에서 동기식 쓰기/읽기
    //   3. 읽기 포트에 별도 always_ff 블록 사용
    (* ram_style = "block" *)  // BRAM 강제 지정 (Vivado 속성)
    logic [DATA_W-1:0] mem [0:(2**ADDR_W)-1];

    // ── Write 포트 (동기식) ───────────────────────────
    always_ff @(posedge clk) begin
        if (wr_en) begin
            mem[wr_addr] <= wr_data;
        end
    end

    // ── Read 포트 (동기식, 1클럭 지연) ──────────────
    // Read-First 모드: 같은 주소에 Write와 Read가 동시에 발생하면
    // 이전 데이터가 읽힌다.
    always_ff @(posedge clk) begin
        if (rd_en) begin
            rd_data <= mem[rd_addr];
        end
    end

    // ── 시뮬레이션 전용: 메모리 초기화 ──────────────
    // synthesis translate_off
    initial begin
        for (int i = 0; i < 2**ADDR_W; i++) begin
            mem[i] = '0;
        end
    end
    // synthesis translate_on

endmodule
