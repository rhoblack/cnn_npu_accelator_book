// =============================================================
// tb_sobel_fileio.sv
// 역할: Python 골든 모델 출력과 RTL 결과를 파일 I/O로 비교
// 1권 Chapter 29 -- 1권 최종 프로젝트 (Level 3)
//
// 사전 요구:
//   1. python/golden_sobel.py를 실행하여 두 파일을 생성:
//      - input_pixels.txt
//      - expected_sobel.txt
//   2. 두 파일을 Vivado 시뮬레이션 작업 디렉토리에 복사:
//      <project>.sim/sim_1/behav/xsim/
//
// DUT: sobel_filter.sv (Ch24)
//   - 포트명 sobel_filter (FRAME_WIDTH, FRAME_HEIGHT 파라미터 포함)
//   - 입력: s_axis_tdata[23:0] (R=상위, B=하위), Grayscale 시 G 채널만 사용
//   - 출력: m_axis_tdata[23:0] (에지 강도를 {val,val,val}로 복제)
//
// 시뮬레이션: Vivado Simulator (xsim)
// =============================================================
`timescale 1ns/1ps

module tb_sobel_fileio;

    localparam int CLK_PERIOD = 10;
    localparam int IMG_W      = 8;
    localparam int IMG_H      = 8;
    localparam int TOTAL_PX   = IMG_W * IMG_H;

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

    // DUT: Ch24 sobel_filter 모듈
    sobel_filter #(
        .FRAME_WIDTH (IMG_W),
        .FRAME_HEIGHT(IMG_H)
    ) dut (
        .aclk          (aclk),
        .aresetn       (aresetn),
        .s_axis_tdata  (s_axis_tdata),
        .s_axis_tvalid (s_axis_tvalid),
        .s_axis_tready (s_axis_tready),
        .s_axis_tlast  (s_axis_tlast),
        .s_axis_tuser  (s_axis_tuser),
        .m_axis_tdata  (m_axis_tdata),
        .m_axis_tvalid (m_axis_tvalid),
        .m_axis_tready (m_axis_tready),
        .m_axis_tlast  (m_axis_tlast),
        .m_axis_tuser  (m_axis_tuser)
    );

    initial aclk = 0;
    always #(CLK_PERIOD/2) aclk = ~aclk;

    // 파일 핸들
    integer fp_in, fp_exp, fp_out;
    integer tuser_v, tlast_v, pix_v;
    integer exp_pix;
    integer pass_cnt, fail_cnt;
    integer row, col;

    initial begin
        aresetn       = 0;
        s_axis_tvalid = 0;
        m_axis_tready = 1;
        pass_cnt = 0;
        fail_cnt = 0;
        repeat(5) @(posedge aclk);
        aresetn = 1;
        repeat(3) @(posedge aclk);

        // 입력 파일 열기
        fp_in  = $fopen("input_pixels.txt",  "r");
        fp_exp = $fopen("expected_sobel.txt", "r");
        fp_out = $fopen("rtl_output.txt",    "w");

        if (fp_in == 0 || fp_exp == 0) begin
            $display("[ERROR] 파일을 열 수 없음. golden_sobel.py를 먼저 실행하세요.");
            $finish;
        end

        $display("=== Sobel File I/O Testbench 시작 ===");
        $display("  이미지 크기: %0dx%0d", IMG_H, IMG_W);

        // 입력 스트림 전송
        // 파일 형식: "tuser tlast pixel(hex)"
        for (row = 0; row < IMG_H; row++) begin
            for (col = 0; col < IMG_W; col++) begin
                $fscanf(fp_in, "%d %d %h", tuser_v, tlast_v, pix_v);
                @(posedge aclk);
                // Grayscale 픽셀을 24비트 RGB로 확장 (R=G=B=gray)
                s_axis_tdata  = {8'(pix_v), 8'(pix_v), 8'(pix_v)};
                s_axis_tvalid = 1;
                s_axis_tuser  = tuser_v[0];
                s_axis_tlast  = tlast_v[0];

                // tready 대기
                while (!s_axis_tready) @(posedge aclk);
            end
        end
        @(posedge aclk);
        s_axis_tvalid = 0;
        s_axis_tlast  = 0;
        s_axis_tuser  = 0;

        // 출력 수집 및 비교
        // 유효 출력 픽셀: row>=1, col>=1 (경계 픽셀은 0 또는 무시)
        // sobel_filter의 Line Buffer 채움 지연으로 인해 출력은 2라인 지연
        for (row = 0; row < IMG_H; row++) begin
            for (col = 0; col < IMG_W; col++) begin
                $fscanf(fp_exp, "%h", exp_pix);
                @(posedge aclk);
                while (!m_axis_tvalid) @(posedge aclk);

                $fwrite(fp_out, "%02X\n", m_axis_tdata[7:0]);

                // 유효 비교 영역: 경계 제외
                if (row >= 2 && col >= 2) begin
                    if (m_axis_tdata[7:0] === 8'(exp_pix)) begin
                        pass_cnt++;
                    end else begin
                        $display("[FAIL] (%0d,%0d) exp=%02X got=%02X",
                                 row, col, exp_pix, m_axis_tdata[7:0]);
                        fail_cnt++;
                    end
                end
            end
        end

        $fclose(fp_in);
        $fclose(fp_exp);
        $fclose(fp_out);

        $display("=== 검증 결과 ===");
        $display("PASS: %0d  FAIL: %0d", pass_cnt, fail_cnt);
        if (fail_cnt == 0)
            $display("*** ALL PASS ***");
        else
            $display("*** FAIL 있음 -- RTL 확인 필요 ***");

        $finish;
    end

endmodule
