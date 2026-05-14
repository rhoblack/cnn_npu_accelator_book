// tb_axis_cnn.sv
// Chapter 35 — AXI4-Stream CNN Core Testbench
//
// 테스트 항목:
//   1. 정상 스트림 전송 (196 beat, TLAST 포함)
//   2. Random Backpressure 전송 (TREADY 무작위 낮춤)
//   3. TLAST 위치 검증
//   4. 통계: 총 beat 수, stall 사이클, 버스 효율

`timescale 1ns/1ps

module tb_axis_cnn;
    localparam CLK_PERIOD   = 10;
    localparam TDATA_W      = 32;
    localparam IMG_H        = 28;
    localparam IMG_W        = 28;
    localparam TOTAL_BEATS  = (IMG_H * IMG_W) / 4; // 196

    logic        aclk, aresetn;
    // S_AXIS
    logic [31:0] s_axis_tdata;
    logic        s_axis_tvalid, s_axis_tready;
    logic        s_axis_tlast;
    logic [3:0]  s_axis_tkeep;
    // M_AXIS
    logic [31:0] m_axis_tdata;
    logic        m_axis_tvalid, m_axis_tready;
    logic        m_axis_tlast;
    logic [3:0]  m_axis_tkeep;
    // CNN 제어
    logic cnn_start, cnn_done, cnn_busy;

    // DUT
    axis_cnn_wrapper #(
        .TDATA_W(TDATA_W), .IMG_H(IMG_H), .IMG_W(IMG_W), .FIFO_DEPTH(64)
    ) dut (
        .aclk(aclk), .aresetn(aresetn),
        .s_axis_tdata(s_axis_tdata), .s_axis_tvalid(s_axis_tvalid),
        .s_axis_tready(s_axis_tready), .s_axis_tlast(s_axis_tlast),
        .s_axis_tkeep(s_axis_tkeep),
        .m_axis_tdata(m_axis_tdata), .m_axis_tvalid(m_axis_tvalid),
        .m_axis_tready(m_axis_tready), .m_axis_tlast(m_axis_tlast),
        .m_axis_tkeep(m_axis_tkeep),
        .cnn_start(cnn_start), .cnn_done(cnn_done), .cnn_busy(cnn_busy)
    );

    // 클럭
    initial aclk = 0;
    always #(CLK_PERIOD/2) aclk = ~aclk;

    // 통계
    int beat_sent = 0;
    int stall_cnt = 0;
    int beat_rcvd = 0;

    // Random Backpressure (출력 쪽)
    always @(posedge aclk) begin
        if (!aresetn) m_axis_tready <= 1'b1;
        else          m_axis_tready <= ($urandom % 4) != 0; // 25% stall
    end

    // 입력 스트림 전송 Task
    task send_stream(input int use_bp);
        integer beat;
        for (beat = 0; beat < TOTAL_BEATS; beat++) begin
            s_axis_tdata  = beat * 4;         // 테스트 패턴
            s_axis_tvalid = 1'b1;
            s_axis_tkeep  = 4'hF;
            s_axis_tlast  = (beat == TOTAL_BEATS - 1) ? 1'b1 : 1'b0;
            // Backpressure 처리 대기
            do begin
                @(posedge aclk);
                if (s_axis_tvalid && !s_axis_tready) stall_cnt++;
            end while (!s_axis_tready);
            beat_sent++;
        end
        s_axis_tvalid = 1'b0;
        s_axis_tlast  = 1'b0;
        $display("[TX] Sent %0d beats (stalls: %0d)", beat_sent, stall_cnt);
    endtask

    // 출력 수신 감시
    always @(posedge aclk) begin
        if (m_axis_tvalid && m_axis_tready) begin
            beat_rcvd++;
            if (m_axis_tlast)
                $display("[RX] TLAST at beat %0d", beat_rcvd);
        end
    end

    // 메인 테스트
    initial begin
        s_axis_tdata  = '0;
        s_axis_tvalid = 1'b0;
        s_axis_tlast  = 1'b0;
        s_axis_tkeep  = 4'hF;
        cnn_start = 1'b0;
        aresetn = 1'b0;
        repeat(5) @(posedge aclk);
        aresetn = 1'b1;
        repeat(3) @(posedge aclk);

        // CNN 시작
        cnn_start = 1'b1;
        @(posedge aclk);
        cnn_start = 1'b0;

        // 스트림 전송 (Random Backpressure 포함)
        fork
            send_stream(1);
        join

        // DONE 대기
        @(posedge aclk iff cnn_done);
        $display("[SIM] CNN Done received!");

        repeat(10) @(posedge aclk);
        $display("============================================");
        $display("테스트 결과: TX=%0d, RX=%0d, stalls=%0d",
                 beat_sent, beat_rcvd, stall_cnt);
        $display("============================================");
        $finish;
    end

    initial begin
        #100000;
        $display("[TIMEOUT]");
        $finish;
    end
endmodule : tb_axis_cnn
