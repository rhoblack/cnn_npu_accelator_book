// tb_video_filter.sv
// AXI4-Stream Video Filter 최상위 Testbench
// 1권 Chapter 20 -- AXI4-Stream Video Filter Testbench 설계
//
// 대상: Part 5 (Ch20~Ch25) 공용 Testbench
// DUT 교체: 아래 u_dut 인스턴스 모듈명을 변경하여 사용
//
// 테스트 항목:
//   Test 1: Stall 없음 (기본 동작 확인)
//   Test 2: Source TVALID Stall 20% (카메라 버벅임 모의)
//   Test 3: Sink TREADY Stall 30% (Backpressure 내성 확인)
//
// 시뮬레이션: Vivado Behavioral Simulation
// 실행: Simulation -> Run Behavioral Simulation -> Run All

`timescale 1ns / 1ps

module tb_video_filter;

    // ----------------------------------------------------------
    // 파라미터 -- 테스트 대상 필터에 맞게 조정
    // ----------------------------------------------------------
    parameter int IMG_WIDTH   = 8;          // 테스트 프레임 가로 픽셀 수
    parameter int IMG_HEIGHT  = 8;          // 테스트 프레임 세로 픽셀 수
    parameter int DATA_WIDTH  = 24;         // RGB888=24, Grayscale=8
    parameter int CLK_PERIOD  = 10;         // 클럭 주기 (ns), 100 MHz
    parameter int RESET_CLKS  = 10;         // 리셋 유지 클럭 수
    parameter int NUM_FRAMES  = 3;          // 테스트할 프레임 수
    parameter int TOLERANCE   = 1;          // 픽셀 비교 허용 오차 (±1)
    parameter int SIM_TIMEOUT = 1_000_000;  // 시뮬레이션 타임아웃 (ns)
    parameter int RAND_SEED   = 42;         // 재현 가능한 랜덤 시드

    // ----------------------------------------------------------
    // 신호 선언
    // ----------------------------------------------------------
    logic                    clk;
    logic                    aresetn;

    // Source -> DUT
    logic [DATA_WIDTH-1:0]   s_tdata;
    logic                    s_tvalid;
    logic                    s_tready;
    logic                    s_tlast;
    logic                    s_tuser;

    // DUT -> Sink
    logic [DATA_WIDTH-1:0]   m_tdata;
    logic                    m_tvalid;
    logic                    m_tready;
    logic                    m_tlast;
    logic                    m_tuser;

    // 테스트 제어
    int   error_count;
    int   pixel_count;
    logic stall_enable_src;    // Source TVALID Stall 활성화
    logic stall_enable_snk;    // Sink TREADY Stall 활성화

    // 프레임 카운터 (디버깅용)
    int frame_cnt_in  = 0;
    int frame_cnt_out = 0;

    // ----------------------------------------------------------
    // 클럭 생성 (100 MHz)
    // ----------------------------------------------------------
    initial clk = 0;
    always #(CLK_PERIOD / 2) clk = ~clk;

    // ----------------------------------------------------------
    // DUT 인스턴스화 -- 챕터에 맞게 모듈명 변경
    //   Ch21: video_passthrough
    //   Ch22: rgb_to_gray
    //   Ch23: video_threshold_filter
    //   Ch24: video_3x3_filter
    //   Ch25: video_filter_top
    // ----------------------------------------------------------
    rgb_to_gray #(
        .IMG_WIDTH  (IMG_WIDTH),
        .IMG_HEIGHT (IMG_HEIGHT)
    ) u_dut (
        .aclk       (clk),
        .aresetn    (aresetn),
        .s_tdata    (s_tdata),
        .s_tvalid   (s_tvalid),
        .s_tready   (s_tready),
        .s_tlast    (s_tlast),
        .s_tuser    (s_tuser),
        .m_tdata    (m_tdata),
        .m_tvalid   (m_tvalid),
        .m_tready   (m_tready),
        .m_tlast    (m_tlast),
        .m_tuser    (m_tuser)
    );

    // ----------------------------------------------------------
    // 테스트 프레임 저장 배열
    // ----------------------------------------------------------
    logic [DATA_WIDTH-1:0] test_frame [0:IMG_HEIGHT-1][0:IMG_WIDTH-1];

    // Ramp 패턴 초기화 (R=행*16, G=열*16, B=행+열)
    task automatic init_test_frame_ramp;
        for (int r = 0; r < IMG_HEIGHT; r++)
            for (int c = 0; c < IMG_WIDTH; c++)
                test_frame[r][c] = {8'(r * 16), 8'(c * 16), 8'(r + c)};
    endtask

    // 체스보드 패턴 초기화
    task automatic init_test_frame_chess;
        for (int r = 0; r < IMG_HEIGHT; r++)
            for (int c = 0; c < IMG_WIDTH; c++)
                if ((r + c) % 2 == 0)
                    test_frame[r][c] = {8'hFF, 8'hFF, 8'hFF};
                else
                    test_frame[r][c] = {8'h00, 8'h00, 8'h00};
    endtask

    // ----------------------------------------------------------
    // 리셋 태스크
    // ----------------------------------------------------------
    task automatic apply_reset;
        input int reset_clocks;
        begin
            aresetn = 1'b0;
            repeat(reset_clocks) @(posedge clk);
            @(posedge clk);
            #1;
            aresetn = 1'b1;
            repeat(2) @(posedge clk);
            $display("[%0t ns] Reset released.", $time);
        end
    endtask

    // ----------------------------------------------------------
    // Source Stall 태스크 (20% 확률 TVALID 낮춤)
    // ----------------------------------------------------------
    task automatic maybe_stall_src;
        if (stall_enable_src && ($urandom_range(0, 4) == 0)) begin
            @(negedge clk);
            s_tvalid <= 1'b0;
            @(posedge clk);
        end
    endtask

    // ----------------------------------------------------------
    // Sink Stall 백그라운드 태스크 (30% 확률 TREADY 낮춤)
    // ----------------------------------------------------------
    task automatic maybe_stall_snk;
        if (stall_enable_snk && ($urandom_range(0, 9) < 3)) begin
            @(negedge clk);
            m_tready <= 1'b0;
            repeat($urandom_range(1, 3)) @(posedge clk);
            m_tready <= 1'b1;
            @(posedge clk);
        end
    endtask

    // Sink Stall 백그라운드 실행
    initial begin
        m_tready = 1'b1;
        wait(aresetn);
        forever begin
            @(posedge clk);
            maybe_stall_snk();
        end
    end

    // ----------------------------------------------------------
    // 단일 픽셀 전송 태스크 (핸드셰이크 보장)
    // ----------------------------------------------------------
    task automatic axis_send_pixel;
        input logic [DATA_WIDTH-1:0] data;
        input logic                  tlast;
        input logic                  tuser;
        begin
            maybe_stall_src();
            @(negedge clk);
            s_tdata  <= data;
            s_tlast  <= tlast;
            s_tuser  <= tuser;
            s_tvalid <= 1'b1;
            @(posedge clk);
            while (!s_tready) @(posedge clk);
            @(negedge clk);
            s_tvalid <= 1'b0;
        end
    endtask

    // ----------------------------------------------------------
    // 전체 프레임 전송 태스크
    // ----------------------------------------------------------
    task automatic send_frame;
        input int frame_idx;
        logic is_sof, is_eol;
        begin
            $display("[%0t ns] Sending frame %0d (%0dx%0d)",
                     $time, frame_idx, IMG_WIDTH, IMG_HEIGHT);
            for (int row = 0; row < IMG_HEIGHT; row++) begin
                for (int col = 0; col < IMG_WIDTH; col++) begin
                    is_sof = (row == 0 && col == 0);
                    is_eol = (col == IMG_WIDTH - 1);
                    axis_send_pixel(test_frame[row][col], is_eol, is_sof);
                end
            end
            $display("[%0t ns] Frame %0d sent.", $time, frame_idx);
        end
    endtask

    // 멀티 프레임 전송 태스크
    task automatic run_test_frames;
        input int num_frames;
        begin
            init_test_frame_ramp();
            for (int f = 0; f < num_frames; f++) begin
                send_frame(f);
                s_tvalid = 0;
                repeat($urandom_range(2, 5)) @(posedge clk);
            end
        end
    endtask

    // ----------------------------------------------------------
    // Grayscale 예상값 계산 함수
    // Y = (77*R + 150*G + 29*B) >> 8  (0.299≈77/256, 0.587≈150/256, 0.114≈29/256)
    // ----------------------------------------------------------
    function automatic logic [7:0] calc_expected_gray;
        input logic [7:0] r, g, b;
        logic [15:0] acc;
        begin
            acc = (16'(r) * 77 + 16'(g) * 150 + 16'(b) * 29) >> 8;
            calc_expected_gray = acc[7:0];
        end
    endfunction

    // ----------------------------------------------------------
    // 단일 픽셀 비교 태스크
    // ----------------------------------------------------------
    task automatic check_pixel_gray;
        input logic [7:0] actual;
        input logic [7:0] expected;
        input int         row, col;
        int diff;
        begin
            pixel_count++;
            diff = $signed({1'b0, actual}) - $signed({1'b0, expected});
            if (diff < 0) diff = -diff;
            if (diff > TOLERANCE) begin
                error_count++;
                $error("[%0t ns] Pixel[%0d][%0d]: Expected=0x%02h, Actual=0x%02h, Diff=%0d",
                       $time, row, col, expected, actual, diff);
            end
        end
    endtask

    // 비디오 타이밍 검사 태스크
    task automatic check_video_timing;
        input logic tuser_actual;
        input logic tlast_actual;
        input int   row, col;
        begin
            if (row == 0 && col == 0) begin
                if (!tuser_actual)
                    $error("[%0t ns] TIMING: TUSER should be HIGH at [0][0]", $time);
            end else begin
                if (tuser_actual)
                    $error("[%0t ns] TIMING: TUSER should be LOW at [%0d][%0d]",
                           $time, row, col);
            end
            if (col == IMG_WIDTH - 1) begin
                if (!tlast_actual)
                    $error("[%0t ns] TIMING: TLAST should be HIGH at col=%0d", $time, col);
            end else begin
                if (tlast_actual)
                    $error("[%0t ns] TIMING: TLAST should be LOW at col=%0d", $time, col);
            end
        end
    endtask

    // 출력 수신 및 검증 태스크
    task automatic recv_and_check_frame;
        input int frame_idx;
        logic [DATA_WIDTH-1:0] rcv_pixel;
        logic                  rcv_tlast, rcv_tuser;
        logic [7:0]            exp_gray, r_in, g_in, b_in;
        begin
            for (int row = 0; row < IMG_HEIGHT; row++) begin
                for (int col = 0; col < IMG_WIDTH; col++) begin
                    @(posedge clk);
                    while (!(m_tvalid && m_tready)) @(posedge clk);
                    rcv_pixel = m_tdata;
                    rcv_tlast = m_tlast;
                    rcv_tuser = m_tuser;
                    check_video_timing(rcv_tuser, rcv_tlast, row, col);
                    {r_in, g_in, b_in} = test_frame[row][col];
                    exp_gray = calc_expected_gray(r_in, g_in, b_in);
                    check_pixel_gray(rcv_pixel[7:0], exp_gray, row, col);
                end
            end
        end
    endtask

    // ----------------------------------------------------------
    // 결과 보고 태스크
    // ----------------------------------------------------------
    task automatic report_result;
        begin
            $display("===========================================");
            $display("Simulation Complete");
            $display("-------------------------------------------");
            $display("  Total Pixels Checked : %0d", pixel_count);
            $display("  Total Errors         : %0d", error_count);
            $display("-------------------------------------------");
            if (error_count == 0)
                $display("  RESULT: *** PASS ***");
            else
                $display("  RESULT: *** FAIL *** (%0d error(s))", error_count);
            $display("===========================================");
        end
    endtask

    // 테스트 케이스 실행 (send + recv 병렬)
    task automatic run_test_case;
        input int num_frames;
        begin
            error_count = 0;
            pixel_count = 0;
            fork
                run_test_frames(num_frames);
                begin
                    for (int f = 0; f < num_frames; f++)
                        recv_and_check_frame(f);
                end
            join
        end
    endtask

    // ----------------------------------------------------------
    // 메인 테스트 시퀀스
    // ----------------------------------------------------------
    initial begin
        void'($urandom(RAND_SEED));
        error_count      = 0;
        pixel_count      = 0;
        s_tdata          = '0;
        s_tvalid         = 0;
        s_tlast          = 0;
        s_tuser          = 0;
        stall_enable_src = 0;
        stall_enable_snk = 0;
        aresetn          = 0;

        apply_reset(RESET_CLKS);

        $display("=== Video Filter Testbench Start ===");
        $display("  IMG: %0dx%0d, DATA: %0d-bit, Frames: %0d",
                 IMG_WIDTH, IMG_HEIGHT, DATA_WIDTH, NUM_FRAMES);

        // Test 1: Stall 없음 (기본 동작)
        $display("--- Test 1: No Stall ---");
        stall_enable_src = 0;
        stall_enable_snk = 0;
        run_test_case(NUM_FRAMES);

        // Test 2: Source TVALID Stall 20%
        $display("--- Test 2: Source TVALID Stall (20%%) ---");
        stall_enable_src = 1;
        stall_enable_snk = 0;
        run_test_case(NUM_FRAMES);

        // Test 3: Sink TREADY Stall 30% (Backpressure)
        $display("--- Test 3: Sink TREADY Stall (30%%) ---");
        stall_enable_src = 0;
        stall_enable_snk = 1;
        run_test_case(NUM_FRAMES);

        report_result();
        $finish;
    end

    // 타임아웃 감시
    initial begin
        #SIM_TIMEOUT;
        $display("ERROR: Simulation timeout at %0t ns!", $time);
        $finish;
    end

    // ----------------------------------------------------------
    // SVA: AXI4-Stream 프로토콜 위반 감지
    // ----------------------------------------------------------
    // Source 출력 안정성 (TVALID=1, TREADY=0 구간에서 데이터 유지)
    property p_tdata_stable;
        @(posedge clk) disable iff (!aresetn)
        (s_tvalid && !s_tready) |=> $stable(s_tdata);
    endproperty

    property p_tlast_stable;
        @(posedge clk) disable iff (!aresetn)
        (s_tvalid && !s_tready) |=> $stable(s_tlast);
    endproperty

    property p_tuser_stable;
        @(posedge clk) disable iff (!aresetn)
        (s_tvalid && !s_tready) |=> $stable(s_tuser);
    endproperty

    assert property (p_tdata_stable)
        else $error("[%0t ns] AXI VIOLATION: s_tdata changed while TVALID=1, TREADY=0", $time);
    assert property (p_tlast_stable)
        else $error("[%0t ns] AXI VIOLATION: s_tlast changed while TVALID=1, TREADY=0", $time);
    assert property (p_tuser_stable)
        else $error("[%0t ns] AXI VIOLATION: s_tuser changed while TVALID=1, TREADY=0", $time);

    // DUT 출력 안정성
    property p_master_tdata_stable;
        @(posedge clk) disable iff (!aresetn)
        (m_tvalid && !m_tready) |=> $stable(m_tdata);
    endproperty

    property p_master_tlast_stable;
        @(posedge clk) disable iff (!aresetn)
        (m_tvalid && !m_tready) |=> $stable(m_tlast);
    endproperty

    assert property (p_master_tdata_stable)
        else $error("[%0t ns] DUT VIOLATION: m_tdata changed while m_tvalid=1, m_tready=0", $time);
    assert property (p_master_tlast_stable)
        else $error("[%0t ns] DUT VIOLATION: m_tlast changed while m_tvalid=1, m_tready=0", $time);

    // ----------------------------------------------------------
    // 프레임 카운터 모니터
    // ----------------------------------------------------------
    always @(posedge clk) begin
        if (aresetn) begin
            if (s_tvalid && s_tready && s_tuser) frame_cnt_in++;
            if (m_tvalid && m_tready && m_tuser) frame_cnt_out++;
        end
    end

    final begin
        $display("Frame Count -- Input: %0d, Output: %0d",
                 frame_cnt_in, frame_cnt_out);
    end

    // 파형 덤프
    initial begin
        $dumpfile("tb_video_filter.vcd");
        $dumpvars(0, tb_video_filter);
    end

endmodule
