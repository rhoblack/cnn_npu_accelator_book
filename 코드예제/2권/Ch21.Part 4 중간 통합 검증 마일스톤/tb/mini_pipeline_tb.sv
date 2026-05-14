// =============================================================================
// mini_pipeline_tb.sv — Part 4 통합 Testbench
// 2권 Chapter 21: Part 4 중간 통합 검증 마일스톤
//
// 검증:
//   1. Feature Map, Weight BRAM 초기화 ($readmemh)
//   2. start 신호로 파이프라인 시작
//   3. 출력 FIFO에서 결과 수집
//   4. Python 기대값(expected_out.txt)과 bit-exact 비교
//   5. 전체 N_FILTERS×OUT_H×OUT_W 출력 검증
// =============================================================================

`timescale 1ns / 1ps

module mini_pipeline_tb;

    // =========================================================================
    // 파라미터
    // =========================================================================
    localparam int IN_W      = 28;
    localparam int IN_H      = 28;
    localparam int K         = 3;
    localparam int STRIDE    = 1;
    localparam int PAD       = 0;
    localparam int N_FILTERS = 8;
    localparam int DATA_W    = 8;
    localparam int ACC_W     = 32;
    localparam int OUT_W     = 26;
    localparam int OUT_H     = 26;
    localparam int N_OUT     = N_FILTERS * OUT_H * OUT_W;  // 5408
    localparam real CLK_T    = 10.0;

    // =========================================================================
    // DUT 신호
    // =========================================================================
    logic        clk, rst, start;
    logic        fmap_we;
    logic [9:0]  fmap_waddr;
    logic [7:0]  fmap_wdata;
    logic        wt_we;
    logic [5:0]  wt_waddr;
    logic [7:0]  wt_wdata;
    logic [ACC_W-1:0] m_tdata;
    logic             m_tvalid, m_tready, m_tlast;
    logic             busy, done;

    mini_pipeline_top #(
        .IN_W(IN_W), .IN_H(IN_H), .K(K), .STRIDE(STRIDE),
        .PAD(PAD), .N_FILTERS(N_FILTERS),
        .DATA_W(DATA_W), .ACC_W(ACC_W)
    ) u_dut (.*);

    initial clk = 0; always #(CLK_T/2) clk = ~clk;

    // =========================================================================
    // 초기화 데이터
    // =========================================================================
    logic [DATA_W-1:0]  fmap_init  [0:IN_W*IN_H-1];    // 784개
    logic [DATA_W-1:0]  weight_init[0:N_FILTERS*K*K-1]; // 72개
    logic signed [ACC_W-1:0] exp_out[0:N_OUT-1];

    int pass_cnt = 0, fail_cnt = 0;
    int recv_idx = 0;

    // =========================================================================
    // 파일 로드
    // =========================================================================
    initial begin
        int fd, ret;
        $readmemh("fmap_data.mem",   fmap_init);
        $readmemh("weight_data.mem", weight_init);

        fd = $fopen("expected_out.txt", "r");
        if (fd == 0) begin
            $display("[WARN] expected_out.txt 없음. mini_pipeline_expected.py 실행 필요.");
        end else begin
            for (int i = 0; i < N_OUT; i++)
                ret = $fscanf(fd, "%d\n", exp_out[i]);
            $fclose(fd);
            $display("[INFO] 기대값 %0d개 로드 완료", N_OUT);
        end
    end

    // =========================================================================
    // BRAM 초기화 태스크
    // =========================================================================
    task do_bram_init();
        // Feature Map BRAM 초기화
        for (int i = 0; i < IN_W*IN_H; i++) begin
            @(posedge clk);
            fmap_we    = 1'b1;
            fmap_waddr = i;
            fmap_wdata = fmap_init[i];
        end
        @(posedge clk); fmap_we = 1'b0;

        // Weight BRAM 초기화
        for (int i = 0; i < N_FILTERS*K*K; i++) begin
            @(posedge clk);
            wt_we    = 1'b1;
            wt_waddr = i;
            wt_wdata = weight_init[i];
        end
        @(posedge clk); wt_we = 1'b0;
        $display("[INFO] BRAM 초기화 완료");
    endtask

    // =========================================================================
    // 결과 수집
    // =========================================================================
    initial begin : collector
        m_tready = 1'b0;
        wait(rst === 1'b0);
        repeat(10) @(posedge clk);
        m_tready = 1'b1;

        // 파이프라인 시작 이후 결과 수집
        forever begin
            @(posedge clk);
            if (m_tvalid && m_tready && recv_idx < N_OUT) begin
                if (m_tdata === exp_out[recv_idx]) begin
                    pass_cnt++;
                end else begin
                    $display("[FAIL] Out[%0d]: got=%0d, exp=%0d",
                             recv_idx, $signed(m_tdata), exp_out[recv_idx]);
                    fail_cnt++;
                end
                recv_idx++;

                if (recv_idx == N_OUT) begin
                    $display("===================================");
                    $display("수신 완료: %0d개", recv_idx);
                    $display("PASS=%0d, FAIL=%0d", pass_cnt, fail_cnt);
                    if (fail_cnt == 0)
                        $display("ALL %0d OUTPUTS PASSED (bit-exact)", pass_cnt);
                    else
                        $display("%0d OUTPUTS FAILED", fail_cnt);
                    $finish;
                end
            end
        end
    end

    // =========================================================================
    // 메인
    // =========================================================================
    initial begin
        $display("===== Part 4 Mini Pipeline Testbench =====");
        $display("IN=%0d×%0d, K=%0d, STRIDE=%0d, Filters=%0d",
                 IN_W, IN_H, K, STRIDE, N_FILTERS);
        $display("Expected output: %0d pixels", N_OUT);

        // 리셋
        rst = 1'b1; start = 1'b0;
        fmap_we = 0; wt_we = 0;
        repeat(4) @(posedge clk);
        rst = 1'b0;
        @(posedge clk);

        // BRAM 초기화
        do_bram_init();

        // 파이프라인 시작
        @(posedge clk); start = 1'b1;
        @(posedge clk); start = 1'b0;
        $display("[INFO] 파이프라인 시작");

        // done 대기
        wait(done);
        $display("[INFO] Address Generator 완료 (done=1)");
    end

    initial begin #100000000; $display("[TIMEOUT]"); $finish; end

endmodule
