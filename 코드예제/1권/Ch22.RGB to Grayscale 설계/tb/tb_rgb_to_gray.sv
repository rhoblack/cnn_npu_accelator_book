// tb_rgb_to_gray.sv
// rgb_to_gray 전용 Self-checking Testbench
// 1권 Chapter 22 -- RGB to Grayscale 설계
//
// 테스트 케이스:
//   1. 6개 기준 색상 단위 검증 (Spot Check)
//   2. 8×8 Ramp 패턴 프레임 검증 (No Stall)
//   3. Backpressure 주입 프레임 검증 (Sink Stall 30%)
//   4. filter_enable 전환 검증 (Bypass → Grayscale → Bypass)
//
// 시뮬레이션 환경: Vivado 2022.2 Simulator (xsim)
// 실행: Vivado Simulation -> Run All
// 예상 결과: "RESULT: *** PASS ***"
//
// DUT 교체:
//   rgb_to_gray       → BT.601 가중치 방식 (기본)
//   rgb_to_gray_avg   → 단순 평균 방식 (실습 1 단계 A)

`timescale 1ns/1ps

module tb_rgb_to_gray;

    // ----------------------------------------------------------
    // 시뮬레이션 파라미터
    // ----------------------------------------------------------
    localparam int CLK_PERIOD   = 10;   // 클럭 주기 (ns), 100 MHz
    localparam int RESET_CLKS   = 10;   // 리셋 지속 클럭 수
    localparam int IMG_WIDTH    = 8;    // 테스트 프레임 가로
    localparam int IMG_HEIGHT   = 8;    // 테스트 프레임 세로
    localparam int DATA_WIDTH   = 24;   // TDATA 비트폭
    localparam int TUSER_WIDTH  = 1;
    localparam int TOLERANCE    = 1;    // 허용 오차 (±1)
    localparam int SIM_TIMEOUT  = 1_000_000; // 1 ms 타임아웃 (ns)

    // ----------------------------------------------------------
    // 클럭 / 리셋
    // ----------------------------------------------------------
    logic clk = 0;
    logic aresetn = 0;
    always #(CLK_PERIOD/2) clk = ~clk;

    // ----------------------------------------------------------
    // DUT 포트
    // ----------------------------------------------------------
    logic                  filter_enable = 1'b1;  // 기본: Grayscale 활성
    logic [DATA_WIDTH-1:0] s_tdata  = '0;
    logic                  s_tvalid = 1'b0;
    logic                  s_tready;
    logic                  s_tlast  = 1'b0;
    logic [TUSER_WIDTH-1:0] s_tuser = '0;

    logic [DATA_WIDTH-1:0] m_tdata;
    logic                  m_tvalid;
    logic                  m_tready = 1'b1;  // 기본: 항상 수신
    logic                  m_tlast;
    logic [TUSER_WIDTH-1:0] m_tuser;

    // ----------------------------------------------------------
    // DUT 인스턴스 (교체 가능: rgb_to_gray_avg 등)
    // ----------------------------------------------------------
    rgb_to_gray #(
        .IMG_WIDTH   (IMG_WIDTH),
        .IMG_HEIGHT  (IMG_HEIGHT),
        .DATA_WIDTH  (DATA_WIDTH),
        .TUSER_WIDTH (TUSER_WIDTH)
    ) u_dut (
        .aclk           (clk),
        .aresetn        (aresetn),
        .filter_enable  (filter_enable),
        .s_axis_tdata   (s_tdata),
        .s_axis_tvalid  (s_tvalid),
        .s_axis_tready  (s_tready),
        .s_axis_tlast   (s_tlast),
        .s_axis_tuser   (s_tuser),
        .m_axis_tdata   (m_tdata),
        .m_axis_tvalid  (m_tvalid),
        .m_axis_tready  (m_tready),
        .m_axis_tlast   (m_tlast),
        .m_axis_tuser   (m_tuser)
    );

    // ----------------------------------------------------------
    // 검증 카운터
    // ----------------------------------------------------------
    int pixel_count = 0;
    int error_count = 0;

    // ----------------------------------------------------------
    // Golden Reference 함수 — BT.601 가중치
    // ----------------------------------------------------------
    function automatic logic [7:0] ref_gray_bt601;
        input logic [7:0] r, g, b;
        logic [15:0] acc;
        begin
            acc = (16'(r) * 8'd77) + (16'(g) * 8'd150) + (16'(b) * 8'd29);
            ref_gray_bt601 = (|acc[15:8]) ? 8'hFF : acc[7:0];
        end
    endfunction

    // ----------------------------------------------------------
    // 픽셀 전송 태스크 (핸드셰이크 보장)
    // ----------------------------------------------------------
    task automatic send_pixel;
        input logic [DATA_WIDTH-1:0] pdata;
        input logic plast;
        input logic [TUSER_WIDTH-1:0] puser;
        begin
            s_tdata  = pdata;
            s_tvalid = 1'b1;
            s_tlast  = plast;
            s_tuser  = puser;
            // TREADY 대기 (핸드셰이크 완료까지)
            do begin
                @(posedge clk);
            end while (!s_tready);
            s_tvalid = 1'b0;
            s_tlast  = 1'b0;
            s_tuser  = '0;
        end
    endtask

    // ----------------------------------------------------------
    // 픽셀 수신 + 검증 태스크
    // ----------------------------------------------------------
    task automatic recv_check_pixel;
        input logic [DATA_WIDTH-1:0] src_rgb;   // 원본 입력 픽셀
        input int row, col;
        logic [7:0] actual_gray, expected_gray;
        int diff;
        begin
            // m_tvalid 대기
            while (!m_tvalid || !m_tready) @(posedge clk);

            pixel_count++;

            // 출력에서 Gray 추출 (R 채널 = Gray)
            actual_gray   = m_tdata[23:16];
            expected_gray = ref_gray_bt601(src_rgb[23:16],
                                           src_rgb[15: 8],
                                           src_rgb[ 7: 0]);

            // {G,G,G} 구조 검증: 세 채널 동일해야 함
            if (m_tdata[23:16] !== m_tdata[15:8] ||
                m_tdata[15: 8] !== m_tdata[ 7:0]) begin
                error_count++;
                $error("[%0t] [%0d][%0d] RGB channels not equal: 0x%06h",
                       $time, row, col, m_tdata);
            end

            // Gray 값 오차 확인 (±TOLERANCE)
            diff = $signed(9'({1'b0, actual_gray}))
                 - $signed(9'({1'b0, expected_gray}));
            if (diff < 0) diff = -diff;

            if (diff > TOLERANCE) begin
                error_count++;
                $error("[%0t] [%0d][%0d] Gray exp=%0d act=%0d diff=%0d",
                       $time, row, col, expected_gray, actual_gray, diff);
            end

            @(posedge clk);
        end
    endtask

    // ----------------------------------------------------------
    // 프레임 전송 + 수신 + 검증 (직렬)
    // ----------------------------------------------------------
    task automatic run_frame;
        input string test_name;
        input logic stall_sink;         // 1: Sink Stall 주입
        logic [DATA_WIDTH-1:0] frame [0:IMG_HEIGHT-1][0:IMG_WIDTH-1];
        int r_val, g_val, b_val;
        logic is_first, is_last;
        begin
            $display("--- %s ---", test_name);

            // Ramp 패턴 생성
            for (int row = 0; row < IMG_HEIGHT; row++) begin
                for (int col = 0; col < IMG_WIDTH; col++) begin
                    r_val = (row * 32) % 256;
                    g_val = (col * 32) % 256;
                    b_val = ((row + col) * 16) % 256;
                    frame[row][col] = {r_val[7:0], g_val[7:0], b_val[7:0]};
                end
            end

            // Sink Stall 백그라운드 쓰레드
            if (stall_sink) begin
                fork
                    begin : stall_thread
                        forever begin
                            @(posedge clk);
                            if ($urandom_range(0,9) < 3) begin
                                m_tready = 1'b0;
                                repeat ($urandom_range(1,3)) @(posedge clk);
                                m_tready = 1'b1;
                            end
                        end
                    end
                join_none
            end else begin
                m_tready = 1'b1;
            end

            // 전송 + 수신 병렬
            fork
                // 전송 쓰레드
                begin : send_thread
                    for (int row = 0; row < IMG_HEIGHT; row++) begin
                        for (int col = 0; col < IMG_WIDTH; col++) begin
                            is_first = (row == 0 && col == 0);
                            is_last  = (col == IMG_WIDTH - 1);
                            send_pixel(frame[row][col],
                                       is_last ? 1'b1 : 1'b0,
                                       is_first ? 1'b1 : 1'b0);
                        end
                    end
                end
                // 수신 쓰레드
                begin : recv_thread
                    for (int row = 0; row < IMG_HEIGHT; row++) begin
                        for (int col = 0; col < IMG_WIDTH; col++) begin
                            recv_check_pixel(frame[row][col], row, col);
                        end
                    end
                end
            join

            // Sink Stall 쓰레드 종료
            if (stall_sink) begin
                disable stall_thread;
                m_tready = 1'b1;
            end

            $display("  Pixels checked: %0d, Errors: %0d",
                     IMG_WIDTH * IMG_HEIGHT, error_count);
        end
    endtask

    // ----------------------------------------------------------
    // Spot Check: 6개 기준 색상 단위 검증
    // ----------------------------------------------------------
    task automatic run_spot_check;
        logic [23:0] tv_rgb [0:5];
        logic [7:0]  expected [0:5];
        logic [7:0]  result;
        int diff;
        begin
            tv_rgb[0] = 24'hFF0000;  // 빨강  → Gray = 76
            tv_rgb[1] = 24'h00FF00;  // 초록  → Gray = 149
            tv_rgb[2] = 24'h0000FF;  // 파랑  → Gray = 28
            tv_rgb[3] = 24'hFFFFFF;  // 흰색  → Gray = 255
            tv_rgb[4] = 24'h000000;  // 검정  → Gray = 0
            tv_rgb[5] = 24'h808080;  // 중간  → Gray = 128

            for (int i = 0; i < 6; i++)
                expected[i] = ref_gray_bt601(tv_rgb[i][23:16],
                                             tv_rgb[i][15: 8],
                                             tv_rgb[i][ 7: 0]);

            $display("--- Spot Check: 6 Reference Colors ---");

            filter_enable = 1'b1;
            m_tready = 1'b1;

            for (int i = 0; i < 6; i++) begin
                // 단일 픽셀 전송 (SOF + EOL)
                s_tdata  = tv_rgb[i];
                s_tvalid = 1'b1;
                s_tlast  = 1'b1;
                s_tuser  = 1'b1;

                @(posedge clk);
                while (!s_tready) @(posedge clk);

                s_tvalid = 1'b0;
                s_tlast  = 1'b0;
                s_tuser  = 1'b0;

                // 수신 대기
                @(posedge clk);
                while (!m_tvalid) @(posedge clk);

                result = m_tdata[23:16];
                diff   = $signed(9'({1'b0, result}))
                       - $signed(9'({1'b0, expected[i]}));
                if (diff < 0) diff = -diff;

                if (diff > TOLERANCE) begin
                    error_count++;
                    $error("Spot[%0d]: exp=%0d act=%0d diff=%0d",
                           i, expected[i], result, diff);
                end else begin
                    $display("  Spot[%0d]: RGB=0x%06h  exp=%0d  act=%0d  OK",
                             i, tv_rgb[i], expected[i], result);
                end
                @(posedge clk);
            end
        end
    endtask

    // ----------------------------------------------------------
    // filter_enable 전환 검증
    // ----------------------------------------------------------
    task automatic run_bypass_test;
        logic [23:0] test_px = 24'hA0B0C0;
        logic [7:0]  exp_gray;
        begin
            $display("--- filter_enable Toggle Test ---");
            exp_gray = ref_gray_bt601(test_px[23:16], test_px[15:8], test_px[7:0]);
            m_tready = 1'b1;

            // Bypass 모드 확인
            filter_enable = 1'b0;
            s_tdata = test_px; s_tvalid = 1'b1; s_tlast = 1'b1; s_tuser = 1'b1;
            @(posedge clk);
            while (!s_tready) @(posedge clk);
            s_tvalid = 1'b0; s_tlast = 1'b0; s_tuser = 1'b0;
            @(posedge clk);
            while (!m_tvalid) @(posedge clk);

            if (m_tdata !== test_px) begin
                error_count++;
                $error("Bypass: exp=0x%06h act=0x%06h", test_px, m_tdata);
            end else begin
                $display("  Bypass mode: 0x%06h -> 0x%06h  OK", test_px, m_tdata);
            end
            @(posedge clk);

            // Grayscale 모드 확인
            filter_enable = 1'b1;
            s_tdata = test_px; s_tvalid = 1'b1; s_tlast = 1'b1; s_tuser = 1'b1;
            @(posedge clk);
            while (!s_tready) @(posedge clk);
            s_tvalid = 1'b0; s_tlast = 1'b0; s_tuser = 1'b0;
            @(posedge clk);
            while (!m_tvalid) @(posedge clk);

            if (m_tdata[23:16] !== m_tdata[15:8] || m_tdata[15:8] !== m_tdata[7:0]) begin
                error_count++;
                $error("Grayscale: {R,G,B} channels not equal: 0x%06h", m_tdata);
            end else begin
                $display("  Grayscale mode: 0x%06h -> Gray=%0d  OK",
                         test_px, m_tdata[23:16]);
            end
            @(posedge clk);
        end
    endtask

    // ----------------------------------------------------------
    // SVA: AXI4-Stream 프로토콜 검증
    // ----------------------------------------------------------
    // Rule 1: TVALID=1, TREADY=0 구간에서 TDATA 안정
    property p_s_stable_tdata;
        @(posedge clk) disable iff (!aresetn)
        (s_tvalid && !s_tready) |=> $stable(s_tdata);
    endproperty
    assert property (p_s_stable_tdata)
        else $error("SVA: s_tdata changed while TVALID=1, TREADY=0");

    // Rule 2: 출력 TVALID=1, TREADY=0 구간에서 출력 안정
    property p_m_stable_tdata;
        @(posedge clk) disable iff (!aresetn)
        (m_tvalid && !m_tready) |=> $stable(m_tdata);
    endproperty
    assert property (p_m_stable_tdata)
        else $error("SVA: m_tdata changed while m_tvalid=1, m_tready=0");

    // ----------------------------------------------------------
    // 타임아웃 감시
    // ----------------------------------------------------------
    initial begin
        #SIM_TIMEOUT;
        $error("TIMEOUT: Simulation exceeded %0d ns", SIM_TIMEOUT);
        $finish;
    end

    // ----------------------------------------------------------
    // 메인 시뮬레이션 시퀀스
    // ----------------------------------------------------------
    initial begin
        $dumpfile("tb_rgb_to_gray.vcd");
        $dumpvars(0, tb_rgb_to_gray);

        // 리셋
        aresetn = 1'b0;
        repeat (RESET_CLKS) @(posedge clk);
        @(posedge clk);
        aresetn = 1'b1;
        @(posedge clk);
        $display("[%0t ns] Reset released.", $time);
        $display("=== RGB to Grayscale Testbench Start ===");
        $display("  IMG: %0dx%0d, DATA: %0d-bit, Tolerance: ±%0d",
                 IMG_WIDTH, IMG_HEIGHT, DATA_WIDTH, TOLERANCE);

        // 1. Spot Check: 6개 기준 색상
        run_spot_check();
        repeat (5) @(posedge clk);

        // 2. Ramp 패턴 프레임 (Stall 없음)
        filter_enable = 1'b1;
        run_frame("Test 1: Ramp Pattern, No Stall", 1'b0);
        repeat (5) @(posedge clk);

        // 3. Sink Stall 주입
        filter_enable = 1'b1;
        run_frame("Test 2: Ramp Pattern, Sink Stall 30%", 1'b1);
        repeat (5) @(posedge clk);

        // 4. filter_enable 전환
        run_bypass_test();
        repeat (5) @(posedge clk);

        // 최종 결과
        $display("===========================================");
        $display("Simulation Complete");
        $display("-------------------------------------------");
        $display("  Total Pixels Checked : %0d", pixel_count);
        $display("  Total Errors         : %0d", error_count);
        $display("-------------------------------------------");
        if (error_count == 0)
            $display("  RESULT: *** PASS ***");
        else
            $display("  RESULT: *** FAIL *** (%0d errors)", error_count);
        $display("===========================================");
        $finish;
    end

endmodule
