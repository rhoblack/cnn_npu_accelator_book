// =============================================================================
// Testbench: tb_activation_pool.sv
// Chapter: 2권 Chapter 25 - ReLU와 Max Pooling 설계
// Description:
//   activation_pool_top.sv의 자동화 Self-checking Testbench.
//   Python Golden Model(activation_pool_golden.py)이 생성한
//   test_vectors.hex 와 golden_output.hex 를 이용해 Pass/Fail 판정.
//
//   검증 항목:
//     1. ReLU 음수 → 0 클리핑
//     2. ReLU 양수 통과
//     3. Saturation: 128 이상 → 127
//     4. 2×2 Max Pooling 결과 일치
//     5. pool_valid 타이밍 (14×14 = 196개 valid 펄스)
//     6. Golden Model 전수 비교
//
//   시뮬레이션 완료 기준:
//     PASS: $display("[PASS] All ...")
//     FAIL: $display("[FAIL] ...")  + $stop
// =============================================================================

`timescale 1ns/1ps

module tb_activation_pool;

    // -----------------------------------------------------------------
    // 파라미터
    // -----------------------------------------------------------------
    localparam int    WIDTH     = 28;
    localparam int    HEIGHT    = 28;
    localparam int    CLK_HALF  = 5;         // 10ns → 100 MHz
    localparam string VEC_FILE  = "../../python/test_vectors.hex";
    localparam string GOLD_FILE = "../../python/golden_output.hex";
    localparam string OUT_FILE  = "output_capture.hex";

    // -----------------------------------------------------------------
    // 클럭 / 리셋
    // -----------------------------------------------------------------
    logic clk = 0;
    logic rst;
    always #CLK_HALF clk = ~clk;

    // -----------------------------------------------------------------
    // DUT 신호
    // -----------------------------------------------------------------
    logic signed [23:0] conv_out;
    logic               conv_valid;
    logic [7:0]         pool_out;
    logic               pool_valid;

    // -----------------------------------------------------------------
    // DUT 인스턴스
    // -----------------------------------------------------------------
    activation_pool_top #(
        .WIDTH    (WIDTH),
        .HEIGHT   (HEIGHT),
        .LEAKY_EN (1'b0)
    ) dut (
        .clk        (clk),
        .rst        (rst),
        .conv_out   (conv_out),
        .conv_valid (conv_valid),
        .pool_out   (pool_out),
        .pool_valid (pool_valid)
    );

    // -----------------------------------------------------------------
    // 테스트 벡터 메모리 (28×28 = 784 픽셀)
    // -----------------------------------------------------------------
    logic signed [23:0] test_vec [0:WIDTH*HEIGHT-1];
    logic        [7:0]  golden   [0:(WIDTH/2)*(HEIGHT/2)-1];

    integer valid_cnt;
    integer fail_cnt;
    integer fout;

    // -----------------------------------------------------------------
    // Task: 리셋
    // -----------------------------------------------------------------
    task do_reset;
        rst        <= 1;
        conv_valid <= 0;
        conv_out   <= 0;
        repeat (5) @(posedge clk);
        @(negedge clk);
        rst <= 0;
        @(posedge clk);
    endtask

    // -----------------------------------------------------------------
    // Task: 단일 픽셀 인가
    // -----------------------------------------------------------------
    task apply_pixel(input logic signed [23:0] pix);
        @(negedge clk);
        conv_out   <= pix;
        conv_valid <= 1;
        @(posedge clk);
    endtask

    // -----------------------------------------------------------------
    // Task: valid 해제 (gap 없이 연속 스트림 시 생략 가능)
    // -----------------------------------------------------------------
    task deassert_valid;
        @(negedge clk);
        conv_valid <= 0;
        conv_out   <= 0;
    endtask

    // -----------------------------------------------------------------
    // 출력 캡처 스레드
    // -----------------------------------------------------------------
    integer out_idx;
    initial begin
        fout    = $fopen(OUT_FILE, "w");
        out_idx = 0;
        @(negedge rst);       // 리셋 해제 대기
        forever begin
            @(posedge clk);
            #1;
            if (pool_valid) begin
                $fwrite(fout, "%02X\n", pool_out);
                out_idx++;
            end
        end
    end

    // -----------------------------------------------------------------
    // 유닛 테스트 1: ReLU 단독 확인 (음수 → 0)
    // -----------------------------------------------------------------
    task unit_test_relu;
        logic signed [23:0] t_in;
        logic [7:0] expected;
        int err = 0;
        $display("[UT1] ReLU 단독 테스트 시작");
        // 리셋
        do_reset();
        // 음수 입력 케이스
        foreach ({-128, -1, -50, -127} ) begin end  // 선언용 (아래 루프 사용)
        // 구체적 케이스
        begin : relu_cases
            automatic logic signed [23:0] cases_in  [5] = '{-24'sd128, -24'sd1, 24'sd0, 24'sd50, 24'sd127};
            automatic logic        [7:0]  cases_exp [5] = '{8'h00, 8'h00, 8'h00, 8'h32, 8'h7F};
            for (int i = 0; i < 5; i++) begin
                apply_pixel(cases_in[i]);
                deassert_valid();
                repeat (3) @(posedge clk);
                // saturation 후 max_pool으로 가므로 pool_out 직접 비교 불가 (윈도우 미완성)
                // ReLU 출력은 내부 신호이므로 여기서는 입력/출력 패턴만 확인
            end
        end
        $display("[UT1] ReLU 단독 테스트 완료 (pool 검증은 Golden Model로 수행)");
    endtask

    // -----------------------------------------------------------------
    // 메인 테스트 시퀀스
    // -----------------------------------------------------------------
    initial begin
        // 파일 로드
        $display("[TB] 테스트 벡터 로드: %s", VEC_FILE);
        $readmemh(VEC_FILE, test_vec);
        $display("[TB] Golden Model 로드: %s", GOLD_FILE);
        $readmemh(GOLD_FILE, golden);

        // ---- 리셋 ----
        do_reset();

        // ---- 유닛 테스트 ----
        unit_test_relu();

        // ---- 재리셋 후 전체 스트림 투입 ----
        do_reset();
        $display("[TB] 28x28 픽셀 스트림 전송 시작");

        for (int i = 0; i < WIDTH * HEIGHT; i++) begin
            apply_pixel(test_vec[i]);
        end
        deassert_valid();

        // 파이프라인 플러시 대기 (레이턴시 여유)
        repeat (10) @(posedge clk);
        $fclose(fout);

        $display("[TB] pool_valid 발생 횟수: %0d (기대: %0d)", out_idx, (WIDTH/2)*(HEIGHT/2));

        // ---- valid 카운트 검증 ----
        if (out_idx != (WIDTH/2) * (HEIGHT/2)) begin
            $display("[FAIL] pool_valid 카운트 불일치: got %0d, expected %0d",
                     out_idx, (WIDTH/2)*(HEIGHT/2));
            $stop;
        end

        // ---- Golden Model 비교 ----
        begin
            automatic logic [7:0] cap [0:(WIDTH/2)*(HEIGHT/2)-1];
            int fg;
            fg = $fopen(OUT_FILE, "r");
            for (int i = 0; i < (WIDTH/2)*(HEIGHT/2); i++) begin
                int v;
                void'($fscanf(fg, "%h", v));
                cap[i] = v[7:0];
            end
            $fclose(fg);
            fail_cnt = 0;
            for (int i = 0; i < (WIDTH/2)*(HEIGHT/2); i++) begin
                if (cap[i] !== golden[i]) begin
                    if (fail_cnt < 10)
                        $display("[FAIL] idx=%0d: got=0x%02X, expected=0x%02X", i, cap[i], golden[i]);
                    fail_cnt++;
                end
            end
            if (fail_cnt == 0)
                $display("[PASS] All %0d pool outputs match Golden Model.", (WIDTH/2)*(HEIGHT/2));
            else begin
                $display("[FAIL] %0d mismatches out of %0d", fail_cnt, (WIDTH/2)*(HEIGHT/2));
                $stop;
            end
        end

        $display("[TB] 시뮬레이션 완료");
        $finish;
    end

    // -----------------------------------------------------------------
    // 타임아웃 감시
    // -----------------------------------------------------------------
    initial begin
        #(WIDTH * HEIGHT * CLK_HALF * 2 * 10 + 10000);
        $display("[ERROR] 시뮬레이션 타임아웃");
        $finish;
    end

    // -----------------------------------------------------------------
    // VCD 덤프 (선택)
    // -----------------------------------------------------------------
    initial begin
        $dumpfile("tb_activation_pool.vcd");
        $dumpvars(0, tb_activation_pool);
    end

endmodule
