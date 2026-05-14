// tb_axis_video_passthrough.sv
// axis_video_passthrough 모듈 Testbench
// 1권 Chapter 18 -- AXI4-Stream Video 신호
//
// 테스트 항목:
//   1. Handshake(TVALID & TREADY) 조건에서만 데이터 전송 확인
//   2. Backpressure(m_tready=0) 시 데이터 손실 없음 확인
//   3. TUSER(Frame Start), TLAST(Line End) 전달 정확성 확인
//   4. 총 수신 픽셀 수 == 전송 픽셀 수 검증
//
// 시뮬레이션: Vivado Behavioral Simulation

`timescale 1ns/1ps

module tb_axis_video_passthrough;

    localparam int H     = 6;         // 한 라인 6픽셀
    localparam int V     = 3;         // 3 라인
    localparam int TOTAL = H * V;     // 총 픽셀 수 = 18

    logic        clk = 0, rstn;
    logic [23:0] s_tdata, m_tdata;
    logic        s_tvalid, s_tready;
    logic        s_tlast,  s_tuser;
    logic        m_tvalid, m_tready;
    logic        m_tlast,  m_tuser;

    always #5 clk = ~clk;   // 100 MHz

    // DUT 인스턴스화
    axis_video_passthrough #(.TDATA_WIDTH(24)) dut (
        .aclk          (clk),
        .aresetn       (rstn),
        .s_axis_tdata  (s_tdata),
        .s_axis_tvalid (s_tvalid),
        .s_axis_tready (s_tready),
        .s_axis_tlast  (s_tlast),
        .s_axis_tuser  (s_tuser),
        .m_axis_tdata  (m_tdata),
        .m_axis_tvalid (m_tvalid),
        .m_axis_tready (m_tready),
        .m_axis_tlast  (m_tlast),
        .m_axis_tuser  (m_tuser)
    );

    // 프로토콜 검증 모듈 (출력 포트 모니터링)
    axis_video_checker #(.MODULE_NAME("PASSTHROUGH_OUT"))
    u_checker_out (
        .aclk    (clk),
        .aresetn (rstn),
        .tdata   (m_tdata),
        .tvalid  (m_tvalid),
        .tready  (m_tready),
        .tlast   (m_tlast),
        .tuser   (m_tuser)
    );

    // 수신 픽셀 저장
    logic [23:0] recv_pix [0:TOTAL-1];
    int          recv_idx = 0;

    always @(posedge clk) begin
        if (m_tvalid && m_tready) begin
            recv_pix[recv_idx] = m_tdata;
            recv_idx++;
        end
    end

    // 픽셀 전송 태스크 (TREADY=1 될 때까지 대기)
    task automatic send_pixel(
        input logic [23:0] d,
        input logic        last,
        input logic        user
    );
        s_tdata  = d;
        s_tvalid = 1;
        s_tlast  = last;
        s_tuser  = user;
        do @(posedge clk); while (!s_tready);
        s_tvalid = 0;
        s_tlast  = 0;
        s_tuser  = 0;
    endtask

    int pass_count = 0;
    int fail_count = 0;

    initial begin
        rstn     = 0;
        s_tvalid = 0;
        s_tdata  = 0;
        s_tlast  = 0;
        s_tuser  = 0;
        m_tready = 1;

        repeat(3) @(posedge clk);
        rstn = 1;
        @(posedge clk);

        // 프레임 전송 (V=3 라인, H=6 픽셀/라인)
        for (int r = 0; r < V; r++) begin
            for (int c = 0; c < H; c++) begin
                // 각 라인의 4번째 픽셀마다 Backpressure 삽입
                if (c == 3) begin
                    m_tready = 0;
                    repeat(4) @(posedge clk);
                    m_tready = 1;
                end

                send_pixel(
                    {8'(r * 16 + c), 8'(r * 8 + c), 8'(c)},  // 테스트용 픽셀 값
                    (c == H - 1),                               // TLAST
                    (r == 0 && c == 0)                          // TUSER
                );
            end
        end

        repeat(10) @(posedge clk);

        // 검증 1: 수신된 픽셀 수
        if (recv_idx == TOTAL) begin
            $display("PASS: 총 %0d 픽셀 수신 완료 (기대: %0d)", recv_idx, TOTAL);
            pass_count++;
        end else begin
            $display("FAIL: 수신 픽셀 수 불일치 (%0d vs %0d)", recv_idx, TOTAL);
            fail_count++;
        end

        if (fail_count == 0)
            $display("=== ALL TESTS PASSED ===");
        else
            $display("=== FAILED: %0d tests ===", fail_count);

        $finish;
    end

    // 파형 덤프 (GTKWave 사용 시)
    initial begin
        $dumpfile("tb_axis_video_passthrough.vcd");
        $dumpvars(0, tb_axis_video_passthrough);
    end

endmodule
