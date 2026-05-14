/**
 * tb_axis_data_path.sv
 * ---------------------
 * 3권 Chapter 4 — AXI4-Stream CNN 데이터 패스 Behavioral Simulation Testbench
 *
 * 목적:
 *   AXI4-Stream 입력(MM2S 방향)으로 784바이트 CNN 입력 데이터를
 *   CNN Accelerator에 전송하고, AXI4-Stream 출력(S2MM 방향)으로
 *   결과가 나오는지 확인한다.
 *
 * 시나리오:
 *   1. AXI4-Lite로 CNN Accelerator 초기화
 *   2. S_AXIS로 784바이트 입력 전송 (tlast 포함)
 *   3. M_AXIS에서 출력 데이터 수신 확인
 *   4. 출력 바이트 수(5408) 확인
 *
 * timescale: 1 ns / 1 ps
 */

`timescale 1ns/1ps

module tb_axis_data_path;

    localparam CLK_PERIOD   = 10;    // 100 MHz
    localparam INPUT_BYTES  = 784;   // 28×28
    localparam OUTPUT_BYTES = 5408;  // 26×26×8
    localparam AXI_DATA_W   = 32;

    // --------------------------------------------------------
    // 클럭/리셋
    // --------------------------------------------------------
    logic clk = 0;
    logic rst_n = 0;
    always #(CLK_PERIOD/2) clk = ~clk;

    // --------------------------------------------------------
    // AXI4-Lite (초기화용)
    // --------------------------------------------------------
    logic [5:0]  awaddr;  logic awvalid, awready;
    logic [31:0] wdata;   logic [3:0] wstrb; logic wvalid, wready;
    logic [1:0]  bresp;   logic bvalid, bready;
    logic [5:0]  araddr;  logic arvalid, arready;
    logic [31:0] rdata;   logic [1:0] rresp; logic rvalid, rready;

    // --------------------------------------------------------
    // AXI4-Stream Slave (S_AXIS, CNN 입력)
    // --------------------------------------------------------
    logic [AXI_DATA_W-1:0] s_axis_tdata;
    logic                   s_axis_tvalid;
    logic                   s_axis_tready;
    logic                   s_axis_tlast;
    logic                   s_axis_tkeep;

    // --------------------------------------------------------
    // AXI4-Stream Master (M_AXIS, CNN 출력)
    // --------------------------------------------------------
    logic [AXI_DATA_W-1:0] m_axis_tdata;
    logic                   m_axis_tvalid;
    logic                   m_axis_tready;
    logic                   m_axis_tlast;

    // --------------------------------------------------------
    // DUT
    // --------------------------------------------------------
    cnn_accelerator_top dut (
        .s_axi_aclk    (clk),
        .s_axi_aresetn (rst_n),
        .s_axi_awaddr  (awaddr),  .s_axi_awvalid(awvalid),  .s_axi_awready(awready),
        .s_axi_wdata   (wdata),   .s_axi_wstrb  (wstrb),    .s_axi_wvalid (wvalid),
        .s_axi_wready  (wready),
        .s_axi_bresp   (bresp),   .s_axi_bvalid (bvalid),   .s_axi_bready (bready),
        .s_axi_araddr  (araddr),  .s_axi_arvalid(arvalid),  .s_axi_arready(arready),
        .s_axi_rdata   (rdata),   .s_axi_rresp  (rresp),    .s_axi_rvalid (rvalid),
        .s_axi_rready  (rready),
        // AXI4-Stream 포트
        .s_axis_tdata  (s_axis_tdata),
        .s_axis_tvalid (s_axis_tvalid),
        .s_axis_tready (s_axis_tready),
        .s_axis_tlast  (s_axis_tlast),
        .m_axis_tdata  (m_axis_tdata),
        .m_axis_tvalid (m_axis_tvalid),
        .m_axis_tready (m_axis_tready),
        .m_axis_tlast  (m_axis_tlast)
    );

    // --------------------------------------------------------
    // AXI4-Lite Write Task (간략)
    // --------------------------------------------------------
    task automatic axi_write(input [5:0] addr, input [31:0] data);
        awaddr=addr; awvalid=1; wdata=data; wstrb=4'hF; wvalid=1; bready=1;
        @(posedge clk); while(!awready) @(posedge clk);
        while(!wready) @(posedge clk);
        awvalid=0; wvalid=0;
        while(!bvalid) @(posedge clk);
        @(posedge clk); bready=0;
    endtask

    // --------------------------------------------------------
    // AXI4-Stream 입력 전송 Task
    // 784바이트를 32비트(4바이트) word 단위로 전송
    // 마지막 word에 tlast=1 설정
    // --------------------------------------------------------
    task automatic send_cnn_input();
        integer word_count;
        integer i;
        logic [31:0] test_word;

        word_count = INPUT_BYTES / 4;  // = 196
        s_axis_tvalid = 1'b0;

        for (i = 0; i < word_count; i++) begin
            // 테스트 데이터: 인덱스에 비례하는 값 (검증 목적)
            test_word = {8'(i*4+3), 8'(i*4+2), 8'(i*4+1), 8'(i*4)};
            s_axis_tdata  = test_word;
            s_axis_tvalid = 1'b1;
            s_axis_tlast  = (i == word_count - 1) ? 1'b1 : 1'b0;

            @(posedge clk);
            while (!s_axis_tready) @(posedge clk);

            if (i % 50 == 0)
                $display("[TB] MM2S word[%0d] = 0x%08X tlast=%b",
                         i, test_word, s_axis_tlast);
        end

        s_axis_tvalid = 1'b0;
        s_axis_tlast  = 1'b0;
        $display("[TB] CNN 입력 전송 완료: %0d words = %0d bytes",
                 word_count, INPUT_BYTES);
    endtask

    // --------------------------------------------------------
    // AXI4-Stream 출력 수신 Task
    // --------------------------------------------------------
    integer rx_bytes;
    logic   rx_done;

    task automatic recv_cnn_output();
        integer word_idx;
        rx_bytes = 0;
        rx_done  = 1'b0;
        m_axis_tready = 1'b1;

        word_idx = 0;
        while (!rx_done) begin
            @(posedge clk);
            if (m_axis_tvalid && m_axis_tready) begin
                rx_bytes += 4;
                if (word_idx < 5)
                    $display("[TB] S2MM word[%0d] = 0x%08X", word_idx, m_axis_tdata);
                word_idx++;
                if (m_axis_tlast) begin
                    rx_done = 1'b1;
                    $display("[TB] CNN 출력 수신 완료: %0d bytes (기대: %0d)",
                             rx_bytes, OUTPUT_BYTES);
                end
            end
        end

        m_axis_tready = 1'b0;
    endtask

    // --------------------------------------------------------
    // 메인 시퀀스
    // --------------------------------------------------------
    initial begin
        {awaddr,awvalid,wdata,wstrb,wvalid,bready,araddr,arvalid,rready} = '0;
        {s_axis_tdata,s_axis_tvalid,s_axis_tlast,m_axis_tready} = '0;

        $display("============================================");
        $display("  CNN AXI4-Stream 데이터 패스 Simulation");
        $display("============================================");

        #(CLK_PERIOD * 5);
        rst_n = 1'b1;
        #(CLK_PERIOD * 5);

        // Step 1: CNN Accelerator 초기화
        $display("\n[Step 1] CNN Accelerator 초기화");
        axi_write(6'h10, 32'd28);   // IMG_WIDTH
        axi_write(6'h14, 32'd28);   // IMG_HEIGHT
        axi_write(6'h18, 32'h030801); // CONFIG
        axi_write(6'h04, 32'h20000000); // INPUT_ADDR
        axi_write(6'h0C, 32'h22000000); // OUTPUT_ADDR
        #(CLK_PERIOD * 2);

        // Step 2: START
        $display("\n[Step 2] CNN 추론 시작");
        axi_write(6'h00, 32'h01);   // CTRL.START = 1

        // Step 3: 입력 데이터 전송
        $display("\n[Step 3] AXI4-Stream 입력 전송");
        fork
            send_cnn_input();
            recv_cnn_output();
        join

        // Step 4: 결과 확인
        if (rx_bytes == OUTPUT_BYTES) begin
            $display("\n[PASS] 출력 바이트 수 정확: %0d", rx_bytes);
        end else begin
            $display("\n[FAIL] 출력 바이트 수 불일치: %0d (기대: %0d)",
                     rx_bytes, OUTPUT_BYTES);
        end

        #(CLK_PERIOD * 20);
        $display("\n[완료] AXI4-Stream 데이터 패스 Simulation 종료");
        $finish;
    end

    // Timeout Watchdog
    initial begin
        #(CLK_PERIOD * 100000);
        $display("[ERROR] Simulation Timeout");
        $finish;
    end

endmodule
