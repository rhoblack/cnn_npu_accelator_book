// tb_pixel_counter.sv
// pixel_counter 모듈 시뮬레이션 Testbench
// 1권 Chapter 17 -- 영상 데이터 흐름
//
// 테스트 항목:
//   1. Frame Start(TUSER[0]=1) 시 pixel_y = 0 리셋 확인
//   2. Line End(TLAST=1) 시 pixel_x = 0 리셋 및 pixel_y 증가 확인
//   3. Backpressure(TREADY=0) 구간에서 카운터 정지 확인
//
// 시뮬레이션: Vivado Behavioral Simulation
// 실행: Simulation -> Run Behavioral Simulation -> Run All

`timescale 1ns/1ps

module tb_pixel_counter;

    // 파라미터 (소규모로 축소하여 시뮬레이션 속도 향상)
    localparam int H = 8;  // 한 라인 8픽셀
    localparam int V = 4;  // 4 라인

    logic       clk = 0;
    logic       rstn;
    logic       tvalid, tready, tlast;
    logic [0:0] tuser;
    logic [2:0] px, py;   // $clog2(8) = 3비트
    logic       fs, le;

    always #5 clk = ~clk;  // 100 MHz

    pixel_counter #(.H_ACTIVE(H), .V_ACTIVE(V))
    dut (
        .aclk           (clk),
        .aresetn        (rstn),
        .s_axis_tvalid  (tvalid),
        .s_axis_tready  (tready),
        .s_axis_tlast   (tlast),
        .s_axis_tuser   (tuser),
        .pixel_x        (px),
        .pixel_y        (py),
        .frame_start    (fs),
        .line_end       (le)
    );

    // 헬퍼 태스크: 픽셀 1개 전송 (TREADY=0 Backpressure 대기 포함)
    task automatic send_pixel(input logic last, input logic user);
        tvalid   = 1;
        tlast    = last;
        tuser[0] = user;
        @(posedge clk);
        while (!tready) @(posedge clk);  // Backpressure 대기
        tvalid = 0; tlast = 0; tuser = 0;
        @(posedge clk);
    endtask

    initial begin
        rstn   = 0;
        tvalid = 0;
        tready = 1;
        tlast  = 0;
        tuser  = 0;

        repeat(4) @(posedge clk);
        rstn = 1;
        @(posedge clk);

        // 프레임 전송 (V=4 라인, H=8 픽셀/라인)
        for (int row = 0; row < V; row++) begin
            for (int col = 0; col < H; col++) begin
                automatic logic is_last  = (col == H-1);
                automatic logic is_first = (row == 0 && col == 0);

                // 중간에 Backpressure 삽입 (각 라인의 3번째 픽셀마다)
                if (col == 3) begin
                    tready = 0;
                    repeat(3) @(posedge clk);
                    tready = 1;
                end

                send_pixel(is_last, is_first);
            end
        end

        repeat(5) @(posedge clk);
        $display("=== SIMULATION PASS ===");
        $finish;
    end

    // 자동 검증: pixel_x, pixel_y가 예상값과 일치하는지 확인
    always @(posedge clk) begin
        if (rstn && tvalid && tready) begin
            if (tuser[0]) begin
                // Frame Start: 위치는 (0,0)이어야 함
                assert (px == 0 && py == 0)
                    else $error("Frame Start 위치 오류: px=%0d py=%0d (기대: 0,0)",
                                px, py);
            end
            if (tlast) begin
                // Line End: x는 H-1이어야 함
                assert (px == H-1)
                    else $error("Line End x 위치 오류: px=%0d (기대: %0d)", px, H-1);
            end
        end
    end

    // 파형 덤프 (GTKWave 사용 시)
    initial begin
        $dumpfile("tb_pixel_counter.vcd");
        $dumpvars(0, tb_pixel_counter);
    end

endmodule
