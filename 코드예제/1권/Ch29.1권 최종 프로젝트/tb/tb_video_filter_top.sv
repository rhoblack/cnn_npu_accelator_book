// =============================================================
// tb_video_filter_top.sv
// 역할: video_filter_top 모듈 Self-checking Testbench
//       filter_mode 0~3 시나리오 자동 검증
//       Backpressure 주입 테스트 포함
// 1권 Chapter 29 -- 1권 최종 프로젝트 (Level 2)
//
// 시뮬레이션: Vivado Simulator (xsim) 또는 Verilator
// 의존 모듈: video_filter_top.sv (Ch25)
//
// 사용법:
//   Vivado에서 tb_video_filter_top을 Top으로 설정 후 Behavioral Simulation 실행
// =============================================================
`timescale 1ns/1ps

module tb_video_filter_top;

    // ---------------------------------------------------------
    // 파라미터
    // ---------------------------------------------------------
    localparam int CLK_PERIOD = 10;     // 100 MHz
    localparam int IMG_W      = 8;      // 시뮬레이션용 소형 이미지
    localparam int IMG_H      = 4;
    localparam int TOTAL_PX   = IMG_W * IMG_H;

    // ---------------------------------------------------------
    // 신호 선언
    // ---------------------------------------------------------
    logic        aclk;
    logic        aresetn;
    logic [23:0] s_axis_tdata;
    logic        s_axis_tvalid;
    logic        s_axis_tready;
    logic        s_axis_tlast;
    logic        s_axis_tuser;
    logic [23:0] m_axis_tdata;
    logic        m_axis_tvalid;
    logic        m_axis_tready;
    logic        m_axis_tlast;
    logic        m_axis_tuser;
    logic [1:0]  filter_mode;
    logic [7:0]  threshold_val;

    // ---------------------------------------------------------
    // DUT 인스턴스
    // ctrl_reg 비트 매핑: [2:0]=filter_sel, [15:8]=threshold, [23:16]=brightness
    // ---------------------------------------------------------
    video_filter_top dut (
        .aclk           (aclk),
        .aresetn        (aresetn),
        .s_axis_tdata   (s_axis_tdata),
        .s_axis_tvalid  (s_axis_tvalid),
        .s_axis_tready  (s_axis_tready),
        .s_axis_tlast   (s_axis_tlast),
        .s_axis_tuser   (s_axis_tuser),
        .m_axis_tdata   (m_axis_tdata),
        .m_axis_tvalid  (m_axis_tvalid),
        .m_axis_tready  (m_axis_tready),
        .m_axis_tlast   (m_axis_tlast),
        .m_axis_tuser   (m_axis_tuser),
        .ctrl_reg       ({8'h00, 8'h80, threshold_val, 5'b0, filter_mode, 1'b0})
    );

    // ---------------------------------------------------------
    // 클록 생성
    // ---------------------------------------------------------
    initial aclk = 1'b0;
    always #(CLK_PERIOD/2) aclk = ~aclk;

    // ---------------------------------------------------------
    // 테스트 픽셀 배열 및 결과 저장
    // ---------------------------------------------------------
    logic [23:0] test_pixels [0:TOTAL_PX-1];
    logic [23:0] out_pixels  [0:TOTAL_PX-1];
    int          out_cnt;
    int          pass_cnt;
    int          fail_cnt;

    // 픽셀 데이터 초기화: R 점진적 증가, G 중간값, B 감소
    initial begin
        for (int i = 0; i < TOTAL_PX; i++) begin
            test_pixels[i] = {8'(i * 8), 8'd128, 8'(255 - i * 8)};
        end
    end

    // ---------------------------------------------------------
    // 태스크: 1 프레임 송출
    // stall_en=1이면 짝수 픽셀마다 1클록 stall (Backpressure 시뮬레이션)
    // ---------------------------------------------------------
    task automatic send_frame(input int stall_en);
        int px, col;
        @(posedge aclk);
        s_axis_tuser  = 1'b1;
        s_axis_tvalid = 1'b1;
        s_axis_tdata  = test_pixels[0];
        s_axis_tlast  = (IMG_W == 1) ? 1'b1 : 1'b0;

        for (px = 0; px < TOTAL_PX; px++) begin
            if (stall_en && (px % 2 == 0)) begin
                @(posedge aclk);
            end
            // tready 대기
            do @(posedge aclk); while (!s_axis_tready);

            col = px % IMG_W;
            s_axis_tuser  = (px == 0) ? 1'b1 : 1'b0;
            s_axis_tdata  = test_pixels[px];
            s_axis_tvalid = 1'b1;
            s_axis_tlast  = (col == IMG_W - 1) ? 1'b1 : 1'b0;
        end
        @(posedge aclk);
        s_axis_tvalid = 1'b0;
        s_axis_tlast  = 1'b0;
        s_axis_tuser  = 1'b0;
    endtask

    // ---------------------------------------------------------
    // 태스크: 출력 픽셀 수집
    // ---------------------------------------------------------
    task automatic collect_output();
        out_cnt = 0;
        while (out_cnt < TOTAL_PX) begin
            @(posedge aclk);
            if (m_axis_tvalid && m_axis_tready) begin
                out_pixels[out_cnt] = m_axis_tdata;
                out_cnt++;
            end
        end
    endtask

    // ---------------------------------------------------------
    // 태스크: Bypass 검증
    // ---------------------------------------------------------
    task automatic verify_bypass();
        pass_cnt = 0;
        fail_cnt = 0;
        for (int i = 0; i < TOTAL_PX; i++) begin
            if (out_pixels[i] === test_pixels[i])
                pass_cnt++;
            else begin
                $display("[FAIL] Bypass px[%0d] exp=%06X got=%06X",
                         i, test_pixels[i], out_pixels[i]);
                fail_cnt++;
            end
        end
        $display("[Bypass] PASS=%0d FAIL=%0d", pass_cnt, fail_cnt);
    endtask

    // ---------------------------------------------------------
    // 태스크: Grayscale 검증 (BT.601: R*77 + G*150 + B*29)
    // ---------------------------------------------------------
    task automatic verify_grayscale();
        logic [7:0]  r, g, b, exp_gray;
        logic [15:0] gray_sum;
        pass_cnt = 0;
        fail_cnt = 0;
        for (int i = 0; i < TOTAL_PX; i++) begin
            r        = test_pixels[i][23:16];
            g        = test_pixels[i][15:8];
            b        = test_pixels[i][7:0];
            gray_sum = (16'd77 * r) + (16'd150 * g) + (16'd29 * b);
            exp_gray = gray_sum[15:8];
            if (out_pixels[i] === {exp_gray, exp_gray, exp_gray})
                pass_cnt++;
            else begin
                $display("[FAIL] Gray px[%0d] exp=%02X got=%06X",
                         i, exp_gray, out_pixels[i]);
                fail_cnt++;
            end
        end
        $display("[Grayscale] PASS=%0d FAIL=%0d", pass_cnt, fail_cnt);
    endtask

    // ---------------------------------------------------------
    // 태스크: Threshold 검증
    // ---------------------------------------------------------
    task automatic verify_threshold(input logic [7:0] thr);
        logic [7:0]  r, g, b, gray;
        logic [15:0] gray_sum;
        logic [23:0] exp_val;
        pass_cnt = 0;
        fail_cnt = 0;
        for (int i = 0; i < TOTAL_PX; i++) begin
            r        = test_pixels[i][23:16];
            g        = test_pixels[i][15:8];
            b        = test_pixels[i][7:0];
            gray_sum = (16'd77 * r) + (16'd150 * g) + (16'd29 * b);
            gray     = gray_sum[15:8];
            exp_val  = (gray >= thr) ? 24'hFFFFFF : 24'h000000;
            if (out_pixels[i] === exp_val)
                pass_cnt++;
            else begin
                $display("[FAIL] Thresh px[%0d] exp=%06X got=%06X",
                         i, exp_val, out_pixels[i]);
                fail_cnt++;
            end
        end
        $display("[Threshold=%0d] PASS=%0d FAIL=%0d", thr, pass_cnt, fail_cnt);
    endtask

    // ---------------------------------------------------------
    // 메인 테스트 시나리오
    // ---------------------------------------------------------
    initial begin
        // 초기화
        aresetn       = 1'b0;
        s_axis_tvalid = 1'b0;
        s_axis_tdata  = 24'h0;
        s_axis_tlast  = 1'b0;
        s_axis_tuser  = 1'b0;
        m_axis_tready = 1'b1;
        filter_mode   = 2'b00;
        threshold_val = 8'd128;
        out_cnt       = 0;

        repeat(5) @(posedge aclk);
        aresetn = 1'b1;
        repeat(3) @(posedge aclk);

        $display("=== video_filter_top Testbench 시작 ===");

        // ---- 시나리오 1: Bypass ----
        $display("\n[시나리오 1] Bypass (filter_mode=00)");
        filter_mode = 2'b00;
        fork
            send_frame(0);
            collect_output();
        join
        verify_bypass();

        // ---- 시나리오 2: Grayscale ----
        $display("\n[시나리오 2] Grayscale (filter_mode=01)");
        filter_mode = 2'b01;
        fork
            send_frame(0);
            collect_output();
        join
        verify_grayscale();

        // ---- 시나리오 3: Threshold ----
        $display("\n[시나리오 3] Threshold=128 (filter_mode=10)");
        filter_mode   = 2'b10;
        threshold_val = 8'd128;
        fork
            send_frame(0);
            collect_output();
        join
        verify_threshold(8'd128);

        // ---- 시나리오 4: Backpressure 주입 ----
        $display("\n[시나리오 4] Backpressure 주입 (Grayscale)");
        filter_mode   = 2'b01;
        m_axis_tready = 1'b0;   // 다운스트림 정지
        fork
            begin
                send_frame(1);  // stall_en=1
                m_axis_tready = 1'b1;
            end
            collect_output();
        join
        verify_grayscale();

        // ---- 최종 결과 ----
        $display("\n=== 전체 테스트 완료 ===");
        if (fail_cnt == 0)
            $display("*** ALL PASS ***");
        else
            $display("*** FAIL: %0d 개 오류 ***", fail_cnt);

        $finish;
    end

endmodule
