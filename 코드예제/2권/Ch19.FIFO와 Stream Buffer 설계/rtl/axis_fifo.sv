// =============================================================================
// axis_fifo.sv
// AXI4-Stream FIFO — Synchronous, BRAM 기반 환형 버퍼
//
// 저장 경로: 코드예제\2권\Ch19.FIFO와 Stream Buffer 설계\rtl\axis_fifo.sv
// 교재: 2권 Chapter 19. FIFO와 Stream Buffer 설계
//
// 기능:
//   - AXI4-Stream Slave(s_*) / Master(m_*) 인터페이스
//   - TLAST 비트를 메모리에 함께 저장 (패킷 경계 보존)
//   - Full/Empty/Almost-Full/Almost-Empty 상태 플래그
//   - Almost-Full 기반 조기 Backpressure (파이프라인 지연 보상)
//   - 2의 제곱수 DEPTH 전용 (MSB XOR 방식 Full 판단)
//   - 동기 리셋 (High Active)
//
// 파라미터:
//   DATA_W  : TDATA 비트 폭 (기본 32, INT8x4 패킹 기준)
//   DEPTH   : FIFO 깊이 (반드시 2의 제곱수: 16, 64, 128, 256, ...)
//   AF_THRS : Almost-Full  임계값 (기본 DEPTH-2)
//   AE_THRS : Almost-Empty 임계값 (기본 2)
//
// 사용 예시:
//   axis_fifo #(.DATA_W(32), .DEPTH(64), .AF_THRS(62), .AE_THRS(2)) u_fifo(...);
// =============================================================================

`timescale 1ns/1ps

module axis_fifo #(
    parameter int DATA_W  = 32,
    parameter int DEPTH   = 16,
    parameter int AF_THRS = DEPTH - 2,   // Almost-Full  임계값 (조기 Backpressure)
    parameter int AE_THRS = 2            // Almost-Empty 임계값 (MAC 선제 대기)
) (
    input  logic                      clk,
    input  logic                      rst,        // 동기 리셋 (High Active)

    // ----- AXI4-Stream Slave (입력 포트) -----
    input  logic [DATA_W-1:0]         s_tdata,
    input  logic                      s_tvalid,
    output logic                      s_tready,   // Backpressure
    input  logic                      s_tlast,

    // ----- AXI4-Stream Master (출력 포트) -----
    output logic [DATA_W-1:0]         m_tdata,
    output logic                      m_tvalid,
    input  logic                      m_tready,
    output logic                      m_tlast,

    // ----- 상태 플래그 -----
    output logic                      full,
    output logic                      empty,
    output logic                      almost_full,
    output logic                      almost_empty,
    output logic [$clog2(DEPTH):0]    count        // 현재 저장된 항목 수
);

    // -------------------------------------------------------------------------
    // 내부 상수 및 신호
    // -------------------------------------------------------------------------
    localparam int ADDR_W = $clog2(DEPTH);

    // 메모리: [DATA_W] 비트에 TLAST 저장
    logic [DATA_W:0] mem [0:DEPTH-1];

    // 포인터: MSB(ADDR_W)는 랩-어라운드(wrap-around) 감지용
    // 포인터 범위: 0 ~ 2*DEPTH-1
    logic [ADDR_W:0] wr_ptr;
    logic [ADDR_W:0] rd_ptr;

    // 인덱스 (하위 ADDR_W 비트 = 실제 메모리 주소)
    wire [ADDR_W-1:0] wr_idx = wr_ptr[ADDR_W-1:0];
    wire [ADDR_W-1:0] rd_idx = rd_ptr[ADDR_W-1:0];

    // -------------------------------------------------------------------------
    // Full / Empty 판단 (MSB XOR 방식)
    //   MSB가 같으면 같은 방향 → Empty
    //   MSB만 다르고 하위 주소가 같으면 → Full (한 바퀴 차이)
    // -------------------------------------------------------------------------
    assign empty = (wr_ptr == rd_ptr);
    assign full  = (wr_ptr[ADDR_W]     != rd_ptr[ADDR_W]) &&
                   (wr_ptr[ADDR_W-1:0] == rd_ptr[ADDR_W-1:0]);

    // 현재 저장 개수
    assign count = wr_ptr - rd_ptr;

    // Almost 플래그
    assign almost_full  = (count >= AF_THRS[ADDR_W:0]);
    assign almost_empty = (!empty) && (count <= AE_THRS[ADDR_W:0]);

    // Slave ready: almost_full 기반 조기 차단 (파이프라인 지연 보상)
    // 주의: s_tready = ~full 로 변경하면 파이프라인 지연에 의한 오버플로우 가능
    assign s_tready = ~almost_full;

    // -------------------------------------------------------------------------
    // 쓰기 포트
    // -------------------------------------------------------------------------
    always_ff @(posedge clk) begin
        if (rst) begin
            wr_ptr <= '0;
        end else if (s_tvalid && s_tready) begin
            mem[wr_idx] <= {s_tlast, s_tdata};   // TLAST는 최상위 비트
            wr_ptr      <= wr_ptr + 1'b1;
        end
    end

    // -------------------------------------------------------------------------
    // 읽기 포트
    // -------------------------------------------------------------------------
    always_ff @(posedge clk) begin
        if (rst) begin
            rd_ptr <= '0;
        end else if (m_tvalid && m_tready) begin
            rd_ptr <= rd_ptr + 1'b1;
        end
    end

    // 출력 레지스터 (1-cycle read latency, BRAM 추론 친화)
    logic [DATA_W:0] rd_data_reg;
    always_ff @(posedge clk) begin
        if (rst) begin
            rd_data_reg <= '0;
        end else begin
            rd_data_reg <= mem[rd_idx];
        end
    end

    // AXI4-Stream Master 출력
    assign m_tvalid = ~empty;
    assign m_tdata  = rd_data_reg[DATA_W-1:0];
    assign m_tlast  = rd_data_reg[DATA_W];

    // -------------------------------------------------------------------------
    // 파라미터 검증 (시뮬레이션 오류 방지)
    // -------------------------------------------------------------------------
    initial begin
        if ((DEPTH & (DEPTH - 1)) != 0)
            $fatal(1, "[axis_fifo] DEPTH=%0d 는 2의 제곱수가 아닙니다.", DEPTH);
        if (AF_THRS < 1 || AF_THRS >= DEPTH)
            $fatal(1, "[axis_fifo] AF_THRS=%0d 범위 오류 (1 ~ DEPTH-1)", AF_THRS);
        if (AE_THRS < 1 || AE_THRS >= DEPTH)
            $fatal(1, "[axis_fifo] AE_THRS=%0d 범위 오류 (1 ~ DEPTH-1)", AE_THRS);
    end

endmodule
