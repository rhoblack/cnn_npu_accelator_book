// axi_stream_monitor.sv
// Chapter 30 — AXI4-Stream 신호 모니터 (교육용)
//
// AXI4-Stream 핸드셰이크 동작을 관찰하는 패시브 모니터 모듈.
// Testbench에 인스턴스로 추가하여 TVALID/TREADY/TLAST 이벤트를 출력.
//
// 사용법: tb에 monitor 인스턴스 추가 후 시뮬레이션 실행

`timescale 1ns/1ps

module axi_stream_monitor #(
    parameter DATA_W = 32,       // TDATA 비트 폭 (INT8×4 기준 32bit)
    parameter MONITOR_NAME = "AXI_MON"  // 모니터 식별자
)(
    input  logic                 aclk,
    input  logic                 aresetn,
    // AXI4-Stream 신호 탭 (observe-only)
    input  logic [DATA_W-1:0]    tdata,
    input  logic                 tvalid,
    input  logic                 tready,
    input  logic                 tlast,
    input  logic [(DATA_W/8)-1:0] tkeep
);
    // ---------------------------------------------------
    // 통계 카운터
    // ---------------------------------------------------
    int unsigned beat_count;    // 핸드셰이크 발생 횟수
    int unsigned stall_count;   // VALID=1, READY=0 사이클 수
    int unsigned packet_count;  // TLAST 발생 횟수 (패킷 완료)
    real         bus_efficiency; // 버스 효율 (%)

    // ---------------------------------------------------
    // 핸드셰이크 감지 및 통계 집계
    // ---------------------------------------------------
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            beat_count   <= 0;
            stall_count  <= 0;
            packet_count <= 0;
        end else begin
            // 핸드셰이크: TVALID=1 AND TREADY=1
            if (tvalid && tready) begin
                beat_count++;
                $display("[%0t] [%s] HANDSHAKE beat=%0d TDATA=0x%08X TLAST=%0b",
                         $time, MONITOR_NAME, beat_count, tdata, tlast);
                if (tlast) begin
                    packet_count++;
                    $display("[%0t] [%s] PACKET DONE #%0d (total beats=%0d)",
                             $time, MONITOR_NAME, packet_count, beat_count);
                end
            end
            // 스톨: TVALID=1이지만 TREADY=0
            if (tvalid && !tready) begin
                stall_count++;
            end
        end
    end

    // ---------------------------------------------------
    // 시뮬레이션 종료 시 통계 요약 출력
    // ---------------------------------------------------
    final begin
        int unsigned total_active = beat_count + stall_count;
        if (total_active > 0)
            bus_efficiency = (real'(beat_count) / real'(total_active)) * 100.0;
        else
            bus_efficiency = 0.0;
        $display("============================================");
        $display("[%s] AXI4-Stream Statistics:", MONITOR_NAME);
        $display("  Total Beats (Handshakes) : %0d", beat_count);
        $display("  Total Packets (TLAST)    : %0d", packet_count);
        $display("  Stall Cycles             : %0d", stall_count);
        $display("  Bus Efficiency           : %.1f%%", bus_efficiency);
        $display("============================================");
    end

    // ---------------------------------------------------
    // TKEEP 검사 (0이 아닌 비활성 바이트 경고)
    // ---------------------------------------------------
    always @(posedge aclk) begin
        if (aresetn && tvalid && tready) begin
            if (tkeep !== {(DATA_W/8){1'b1}}) begin
                $warning("[%0t] [%s] TKEEP=0x%0X (partial beat)", $time, MONITOR_NAME, tkeep);
            end
        end
    end

endmodule : axi_stream_monitor
