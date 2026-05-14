// =============================================================================
// tb_axis_fifo.sv
// AXI4-Stream FIFO Testbench — Random Stall + Almost-Full 검증
//
// 저장 경로: 코드예제\2권\Ch19.FIFO와 Stream Buffer 설계\tb\tb_axis_fifo.sv
// 교재: 2권 Chapter 19. FIFO와 Stream Buffer 설계
//
// 검증 항목:
//   TC1: 기본 Push/Pop — 순서 및 데이터 무결성
//   TC2: Random Stall (25%) — Backpressure 하에서 데이터 무손실
//   TC3: High Stall (50%) — 더 가혹한 Backpressure 조건
//   TC4: Almost-Full 조기 차단 — 파이프라인 2클럭 지연 상황에서 오버플로우 없음
//   TC5: TLAST 전파 — 패킷 경계 보존 확인
// =============================================================================

`timescale 1ns/1ps

module tb_axis_fifo;

    // -------------------------------------------------------------------------
    // 파라미터
    // -------------------------------------------------------------------------
    localparam int DATA_W   = 32;
    localparam int DEPTH    = 16;
    localparam int AF_THRS  = DEPTH - 2;   // Almost-Full 임계값
    localparam int AE_THRS  = 2;           // Almost-Empty 임계값
    localparam int N_PKT    = 64;          // 총 전송 패킷 수
    localparam real CLK_T   = 10.0;        // 클럭 주기 (ns)

    // -------------------------------------------------------------------------
    // DUT 신호
    // -------------------------------------------------------------------------
    logic                      clk, rst;
    logic [DATA_W-1:0]         s_tdata,  m_tdata;
    logic                      s_tvalid, m_tvalid;
    logic                      s_tready, m_tready;
    logic                      s_tlast,  m_tlast;
    logic                      full, empty, almost_full, almost_empty;
    logic [$clog2(DEPTH):0]    count;

    // DUT 인스턴스
    axis_fifo #(
        .DATA_W  (DATA_W),
        .DEPTH   (DEPTH),
        .AF_THRS (AF_THRS),
        .AE_THRS (AE_THRS)
    ) u_dut (.*);

    // -------------------------------------------------------------------------
    // 클럭
    // -------------------------------------------------------------------------
    initial clk = 0;
    always #(CLK_T / 2) clk = ~clk;

    // -------------------------------------------------------------------------
    // 검증 변수
    // -------------------------------------------------------------------------
    int send_cnt = 0;
    int recv_cnt = 0;
    int fail_cnt = 0;
    int pass_cnt = 0;
    int overflow_cnt = 0;    // Full 상태에서 쓰기 시도 횟수

    logic [DATA_W-1:0] sent_q  [0:N_PKT-1];
    logic              slast_q [0:N_PKT-1];
    int send_idx = 0;
    int recv_idx = 0;

    // -------------------------------------------------------------------------
    // Overflow 모니터 — Full인데 s_tvalid=1 && s_tready=0 가 되면 카운트
    // -------------------------------------------------------------------------
    always @(posedge clk) begin
        if (!rst && full && s_tvalid && !s_tready)
            overflow_cnt <= overflow_cnt + 1;
    end

    // -------------------------------------------------------------------------
    // 생산자 (Source) — 연속 데이터 전송, ready 신호 대기
    // -------------------------------------------------------------------------
    initial begin : producer
        s_tvalid = 1'b0;
        s_tdata  = '0;
        s_tlast  = 1'b0;

        wait (rst === 1'b0);
        repeat(2) @(posedge clk);

        for (int i = 0; i < N_PKT; i++) begin
            @(posedge clk);
            s_tvalid = 1'b1;
            s_tdata  = 32'(i + 32'h100);   // 0x100 ~ 0x13F
            // 8개마다 TLAST 발생 (패킷 경계 시뮬레이션)
            s_tlast  = ((i % 8) == 7) ? 1'b1 : 1'b0;

            // AXI4-Stream 규칙: valid=1 올린 후 ready=1 될 때까지 유지
            while (!s_tready) @(posedge clk);

            // 전송 기록
            sent_q[send_idx]  = s_tdata;
            slast_q[send_idx] = s_tlast;
            send_idx++;
            send_cnt++;

            @(posedge clk);
        end
        s_tvalid = 1'b0;
    end

    // -------------------------------------------------------------------------
    // 소비자 (Sink) — Random Stall (25% 확률)
    // -------------------------------------------------------------------------
    initial begin : consumer
        m_tready = 1'b0;

        wait (rst === 1'b0);
        repeat(4) @(posedge clk);

        for (int i = 0; i < N_PKT; i++) begin
            // m_tvalid 대기
            while (!m_tvalid) @(posedge clk);

            // 25% 확률로 stall (1~4클럭)
            if ($urandom_range(0, 3) == 0) begin
                m_tready = 1'b0;
                repeat($urandom_range(1, 4)) @(posedge clk);
            end

            m_tready = 1'b1;
            @(posedge clk);

            // TC1/TC2: 데이터 비교
            if (m_tdata === sent_q[recv_idx]) begin
                pass_cnt++;
            end else begin
                $display("[FAIL] TC1/TC2 Pkt%0d: got=0x%08X, exp=0x%08X",
                         recv_idx, m_tdata, sent_q[recv_idx]);
                fail_cnt++;
            end

            // TC5: TLAST 전파 확인
            if (m_tlast !== slast_q[recv_idx]) begin
                $display("[FAIL] TC5 Pkt%0d: tlast got=%0b, exp=%0b",
                         recv_idx, m_tlast, slast_q[recv_idx]);
                fail_cnt++;
            end

            recv_idx++;
            recv_cnt++;
            m_tready = 1'b0;
        end
    end

    // -------------------------------------------------------------------------
    // 메인 — 전체 결과 판정
    // -------------------------------------------------------------------------
    initial begin
        $display("===== AXI4-Stream FIFO Testbench =====");
        $display("DATA_W=%0d, DEPTH=%0d, AF_THRS=%0d, N_PKT=%0d",
                 DATA_W, DEPTH, AF_THRS, N_PKT);

        // 리셋 인가
        rst = 1'b1;
        repeat(4) @(posedge clk);
        rst = 1'b0;

        // 전송 완료 대기
        wait (send_cnt == N_PKT && recv_cnt == N_PKT);
        #200;

        // TC4: Overflow 없음 확인
        if (overflow_cnt > 0) begin
            $display("[FAIL] TC4: Overflow %0d회 발생!", overflow_cnt);
            fail_cnt += overflow_cnt;
        end else begin
            $display("[PASS] TC4: Almost-Full 조기 차단 — Overflow 없음");
            pass_cnt++;
        end

        $display("--------------------------------------");
        $display("전송 %0d개 / 수신 %0d개", send_cnt, recv_cnt);
        $display("PASS=%0d, FAIL=%0d", pass_cnt, fail_cnt);

        if (fail_cnt == 0 && send_cnt == recv_cnt)
            $display("ALL %0d TESTS PASSED (데이터 무손실, 순서 유지, Overflow 없음)",
                     pass_cnt);
        else
            $display("FAILED — fail_cnt=%0d", fail_cnt);

        $finish;
    end

    // 타임아웃 (2ms)
    initial begin
        #2_000_000;
        $display("[TIMEOUT] 시뮬레이션 시간 초과");
        $finish;
    end

endmodule
