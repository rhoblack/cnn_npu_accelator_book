// tb_cnn_npu_file_io.sv
// CNN NPU 완전한 File I/O Testbench
// Chapter 29 - SystemVerilog File I/O Testbench
// 검증 대상: conv_layer_top (Line Buffer → Conv → ReLU → MaxPool)
// 2권 SystemVerilog CNN NPU 가속기 설계

`timescale 1ns/1ps

module tb_cnn_npu_file_io;

    // =========================================================
    // 파라미터
    // =========================================================
    localparam IMG_H      = 28;
    localparam IMG_W      = 28;
    localparam C_IN       = 1;
    localparam C_OUT      = 8;
    localparam K_H        = 3;
    localparam K_W        = 3;
    localparam PADDING    = 1;
    localparam SHIFT_BITS = 7;
    localparam TOLERANCE  = 1;   // ±1 LSB 허용

    localparam IN_PIXELS = C_IN  * IMG_H * IMG_W;           // 784
    localparam CONV_OUT  = C_OUT * IMG_H * IMG_W;           // 6272
    localparam POOL_OUT  = C_OUT * (IMG_H/2) * (IMG_W/2);  // 1568

    // =========================================================
    // 클럭 / 리셋
    // =========================================================
    logic clk;
    logic rstn;

    initial clk = 0;
    always #5 clk = ~clk;  // 100MHz

    // =========================================================
    // 테스트 데이터 배열
    // =========================================================
    logic signed [7:0]  input_fmap    [0:IN_PIXELS-1];
    logic signed [7:0]  weight_all    [0:C_OUT*K_H*K_W-1];  // 72개
    logic signed [31:0] bias          [0:C_OUT-1];
    logic signed [7:0]  expected_relu [0:CONV_OUT-1];
    logic signed [7:0]  expected_pool [0:POOL_OUT-1];
    logic signed [31:0] expected_conv [0:CONV_OUT-1];

    // =========================================================
    // 테스트 케이스 디렉토리 (plusargs로 오버라이드 가능)
    // 사용 예: vsim tb_cnn_npu_file_io +tc_dir=../test_vectors/tc_0001
    // =========================================================
    string tc_dir;
    initial begin
        if (!$value$plusargs("tc_dir=%s", tc_dir))
            tc_dir = "../test_vectors/tc_0000";
        $display("[TB] 테스트 케이스 디렉토리: %s", tc_dir);
    end

    // =========================================================
    // 파일 로드
    // =========================================================
    initial begin
        #1;  // tc_dir 초기화 완료 대기
        $readmemh({tc_dir, "/input_fmap.mem"},    input_fmap);
        $readmemh({tc_dir, "/weight_all.mem"},    weight_all);
        $readmemh({tc_dir, "/bias.mem"},           bias);
        $readmemh({tc_dir, "/expected_conv.mem"}, expected_conv);
        $readmemh({tc_dir, "/expected_relu.mem"}, expected_relu);
        $readmemh({tc_dir, "/expected_pool.mem"}, expected_pool);
        $display("[TB] 파일 로드 완료 (%0d 입력, %0d 기대 pool)",
                 IN_PIXELS, POOL_OUT);
    end

    // =========================================================
    // DUT 신호 선언
    // =========================================================
    logic        in_valid;
    logic        in_ready;
    logic [7:0]  in_data;
    logic        in_last;

    logic        w_wr_en;
    logic [9:0]  w_wr_addr;
    logic [7:0]  w_wr_data;

    logic        b_wr_en;
    logic [2:0]  b_wr_addr;
    logic [31:0] b_wr_data;

    logic        start;
    logic        busy;
    logic        done;

    logic        pool_valid;
    logic [7:0]  pool_data;
    logic [4:0]  pool_x;
    logic [4:0]  pool_y;
    logic [2:0]  pool_ch;

    // =========================================================
    // DUT 인스턴스화
    // NOTE: conv_layer_top.sv가 준비되면 아래 주석 해제
    // =========================================================
    /*
    conv_layer_top #(
        .IMG_H     (IMG_H),
        .IMG_W     (IMG_W),
        .C_IN      (C_IN),
        .C_OUT     (C_OUT),
        .SHIFT_BITS(SHIFT_BITS)
    ) DUT (
        .clk       (clk),
        .rstn      (rstn),
        .in_valid  (in_valid),
        .in_ready  (in_ready),
        .in_data   (in_data),
        .in_last   (in_last),
        .w_wr_en   (w_wr_en),
        .w_wr_addr (w_wr_addr),
        .w_wr_data (w_wr_data),
        .b_wr_en   (b_wr_en),
        .b_wr_addr (b_wr_addr),
        .b_wr_data (b_wr_data),
        .start     (start),
        .busy      (busy),
        .done      (done),
        .pool_valid(pool_valid),
        .pool_data (pool_data),
        .pool_x    (pool_x),
        .pool_y    (pool_y),
        .pool_ch   (pool_ch)
    );
    */

    // DUT 미연결 시 dummy 신호 (컴파일 경고 방지)
    assign in_ready   = 1'b1;
    assign busy       = 1'b0;
    assign done       = 1'b1;
    assign pool_valid = 1'b0;
    assign pool_data  = 8'h00;
    assign pool_x     = 5'h0;
    assign pool_y     = 5'h0;
    assign pool_ch    = 3'h0;

    // =========================================================
    // 검증 변수
    // =========================================================
    integer error_count;
    integer total_pixels;
    integer max_abs_diff;
    integer sum_abs_diff;
    integer pixel_idx;

    integer fp_report;
    integer fp_pool_log;

    // =========================================================
    // 출력 비교 태스크
    // =========================================================
    task automatic compare_pool_pixel(
        input [7:0] rtl_val,
        input [7:0] golden_val,
        input integer idx
    );
        integer diff;
        begin
            total_pixels++;
            // Signed 절대값 오차
            diff = $signed({1'b0, rtl_val}) - $signed({1'b0, golden_val});
            if (diff < 0) diff = -diff;

            sum_abs_diff += diff;
            if (diff > max_abs_diff) max_abs_diff = diff;

            if (diff > TOLERANCE) begin
                $display("[FAIL] pool[%0d]: RTL=0x%02X Golden=0x%02X diff=%0d @ %0t",
                         idx, rtl_val, golden_val, diff, $time);
                $fdisplay(fp_pool_log, "FAIL pool[%0d] RTL=%02X Golden=%02X diff=%0d",
                          idx, rtl_val, golden_val, diff);
                error_count++;
            end else begin
                $fdisplay(fp_pool_log, "PASS pool[%0d] RTL=%02X Golden=%02X",
                          idx, rtl_val, golden_val);
            end
        end
    endtask

    // =========================================================
    // 최종 보고서 출력
    // =========================================================
    task print_and_write_report();
        begin
            $display("==================================================");
            $display("CNN NPU Verification Report");
            $display("==================================================");
            $display("TC Dir       : %s", tc_dir);
            $display("Tolerance    : +/-%0d LSB", TOLERANCE);
            $display("Total Pixels : %0d", total_pixels);
            $display("PASS         : %0d", total_pixels - error_count);
            $display("FAIL         : %0d", error_count);
            $display("Max Diff     : %0d LSB", max_abs_diff);
            if (total_pixels > 0)
                $display("Sum Diff     : %0d (avg %.3f LSB)",
                         sum_abs_diff,
                         real'(sum_abs_diff) / real'(total_pixels));
            $display("==================================================");
            if (error_count == 0)
                $display(">>> 최종 결과: PASS <<<");
            else
                $display(">>> 최종 결과: FAIL (%0d errors) <<<", error_count);
            $display("==================================================");

            fp_report = $fopen("verification_report.txt", "w");
            $fdisplay(fp_report, "==================================================");
            $fdisplay(fp_report, "CNN NPU Verification Report");
            $fdisplay(fp_report, "==================================================");
            $fdisplay(fp_report, "TC Dir       : %s", tc_dir);
            $fdisplay(fp_report, "Tolerance    : +/-%0d LSB", TOLERANCE);
            $fdisplay(fp_report, "Total Pixels : %0d", total_pixels);
            $fdisplay(fp_report, "PASS         : %0d", total_pixels - error_count);
            $fdisplay(fp_report, "FAIL         : %0d", error_count);
            $fdisplay(fp_report, "Max Diff     : %0d LSB", max_abs_diff);
            $fdisplay(fp_report, "==================================================");
            if (error_count == 0)
                $fdisplay(fp_report, "Result: PASS");
            else
                $fdisplay(fp_report, "Result: FAIL");
            $fdisplay(fp_report, "==================================================");
            $fclose(fp_report);
            $display("[TB] 보고서 저장: verification_report.txt");
        end
    endtask

    // =========================================================
    // 메인 테스트 시퀀스
    // =========================================================
    initial begin
        error_count  = 0;
        total_pixels = 0;
        max_abs_diff = 0;
        sum_abs_diff = 0;
        pixel_idx    = 0;

        fp_pool_log = $fopen("rtl_pool_out.log", "w");
        $fdisplay(fp_pool_log, "# CNN NPU Pool Output Comparison Log");
        $fdisplay(fp_pool_log, "# TC: %s  Tolerance: +/-%0d", tc_dir, TOLERANCE);

        // 리셋
        rstn    = 0;
        in_valid= 0;
        in_data = 8'h00;
        in_last = 0;
        w_wr_en = 0;
        b_wr_en = 0;
        start   = 0;

        repeat(10) @(posedge clk);
        rstn = 1;
        repeat(5) @(posedge clk);
        $display("[TB] 리셋 완료 @ %0t", $time);

        // Weight 로드
        for (int i = 0; i < C_OUT * K_H * K_W; i++) begin
            @(posedge clk);
            w_wr_en   = 1;
            w_wr_addr = 10'(i);
            w_wr_data = weight_all[i];
        end
        @(posedge clk); w_wr_en = 0;

        // Bias 로드
        for (int i = 0; i < C_OUT; i++) begin
            @(posedge clk);
            b_wr_en   = 1;
            b_wr_addr = 3'(i);
            b_wr_data = bias[i];
        end
        @(posedge clk); b_wr_en = 0;
        $display("[TB] Weight/Bias 로드 완료");

        // Start
        @(posedge clk); start = 1;
        @(posedge clk); start = 0;

        // 입력 픽셀 공급
        for (int px = 0; px < IN_PIXELS; px++) begin
            @(posedge clk);
            while (!in_ready) @(posedge clk);
            in_valid = 1;
            in_data  = input_fmap[px];
            in_last  = (px == IN_PIXELS - 1) ? 1'b1 : 1'b0;
        end
        @(posedge clk); in_valid = 0; in_last = 0;
        $display("[TB] 입력 공급 완료 (%0d 픽셀)", IN_PIXELS);

        // Done 대기 (타임아웃 100,000 사이클)
        begin : wait_done
            integer tcnt;
            tcnt = 0;
            while (!done && tcnt < 100000) begin
                @(posedge clk); tcnt++;
            end
            if (!done) begin
                $display("[ERROR] Timeout: done 미발생");
                error_count++;
            end else begin
                $display("[TB] done @ %0t (after %0d cycles)", $time, tcnt);
            end
        end

        // Pool 출력 완료 대기 또는 타임아웃
        begin : wait_pool
            integer wcnt;
            wcnt = 0;
            while (pixel_idx < POOL_OUT && wcnt < 50000) begin
                @(posedge clk); wcnt++;
            end
        end

        $fclose(fp_pool_log);
        print_and_write_report();
        $finish;
    end

    // =========================================================
    // Pool 출력 모니터
    // =========================================================
    always @(posedge clk) begin
        if (pool_valid && pixel_idx < POOL_OUT) begin
            compare_pool_pixel(pool_data, expected_pool[pixel_idx], pixel_idx);
            pixel_idx++;
        end
    end

    // =========================================================
    // 전체 타임아웃
    // =========================================================
    initial begin
        #20_000_000;  // 20ms
        $display("[TIMEOUT] 시뮬레이션 강제 종료");
        $fclose(fp_pool_log);
        print_and_write_report();
        $finish;
    end

endmodule
