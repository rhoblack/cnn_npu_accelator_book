// sobel_filter.sv
// 3×3 Sobel Edge Detection AXI4-Stream 필터
// 1권 Chapter 24 -- 3×3 영상 필터 설계
//
// 구조:
//   - Line Buffer 2개 (BRAM 추론: IMG_WIDTH >= 512 권장)
//   - Window Buffer 3×3 슬라이딩 레지스터
//   - Zero Padding 경계 처리
//   - Sobel X/Y 연산: 12비트 부호 있는 연산
//   - Edge Magnitude: |Gx| + |Gy| (L1 근사)
//   - 출력: {Edge, Edge, Edge} 24비트 (HDMI 연결)
//
// 입력: Grayscale 8비트 (rgb_to_gray 출력 연결 권장)
//       단, DATA_WIDTH=24이면 tdata[7:0]만 사용 (나머지 무시)
//
// 파이프라인 레이턴시:
//   Line Buffer 2개 → 출력이 입력보다 2라인 지연
//   TUSER/TLAST: 2단 지연 시프트 레지스터로 동기화
//
// Vivado Block Design 연결:
//   Pcam → MIPI CSI-2 → Demosaic → rgb_to_gray → sobel_filter → VDMA
//   파라미터 IMG_WIDTH, IMG_HEIGHT를 실제 해상도에 맞게 설정

module sobel_filter #(
    parameter int IMG_WIDTH   = 1280,  // 영상 가로 픽셀 수
    parameter int IMG_HEIGHT  = 720,   // 영상 세로 픽셀 수
    parameter int DATA_WIDTH  = 8,     // 입력 비트폭 (Grayscale 8비트)
    parameter int OUT_WIDTH   = 24     // 출력 비트폭 (HDMI RGB888: 24)
) (
    input  logic                   aclk,
    input  logic                   aresetn,

    // Slave 포트 (Grayscale 8비트 입력)
    input  logic [DATA_WIDTH-1:0]  s_axis_tdata,
    input  logic                   s_axis_tvalid,
    output logic                   s_axis_tready,
    input  logic                   s_axis_tlast,
    input  logic                   s_axis_tuser,    // SOF (Frame Start)

    // Master 포트 (Edge 결과 24비트 출력 {E,E,E})
    output logic [OUT_WIDTH-1:0]   m_axis_tdata,
    output logic                   m_axis_tvalid,
    input  logic                   m_axis_tready,
    output logic                   m_axis_tlast,
    output logic                   m_axis_tuser
);

    // ----------------------------------------------------------
    // 내부 신호: Grayscale 8비트 추출
    // DATA_WIDTH=24이면 LSB 8비트만 사용 (Gray채널)
    // DATA_WIDTH=8이면 전체 사용
    // ----------------------------------------------------------
    logic [7:0] gray_in;
    assign gray_in = (DATA_WIDTH >= 8) ? s_axis_tdata[7:0] : '0;

    // ----------------------------------------------------------
    // 주소 폭 파라미터
    // ----------------------------------------------------------
    localparam int ADDR_W = $clog2(IMG_WIDTH);
    localparam int ROW_W  = $clog2(IMG_HEIGHT);

    // ----------------------------------------------------------
    // Line Buffer (BRAM 추론)
    //   lb0: 2라인 전 픽셀 저장 (P[r-2][*])
    //   lb1: 1라인 전 픽셀 저장 (P[r-1][*])
    //
    // 동작:
    //   핸드셰이크 발생 시:
    //     lb0_rdata ← lb0[buf_addr]   (2라인 전 읽기)
    //     lb1_rdata ← lb1[buf_addr]   (1라인 전 읽기)
    //     lb0[buf_addr] ← lb1_rdata   (1라인 전 → 2라인 전으로 이동)
    //     lb1[buf_addr] ← gray_in     (현재 픽셀 → 1라인 전으로 저장)
    // ----------------------------------------------------------
    (* ram_style = "block" *)  // Vivado BRAM 강제 추론 어트리뷰트
    logic [7:0] lb0 [0:IMG_WIDTH-1];
    (* ram_style = "block" *)
    logic [7:0] lb1 [0:IMG_WIDTH-1];

    logic [ADDR_W-1:0] buf_addr = '0;  // 쓰기/읽기 공용 주소

    logic [7:0] lb0_rdata = 8'h00;   // Line Buffer 0 출력 (2라인 전)
    logic [7:0] lb1_rdata = 8'h00;   // Line Buffer 1 출력 (1라인 전)

    // Line Buffer 읽기/쓰기 (1클럭 지연 포함)
    always_ff @(posedge aclk) begin
        if (s_axis_tvalid && s_axis_tready) begin
            // BRAM 읽기 (동기 읽기 → 1클럭 지연)
            lb0_rdata <= lb0[buf_addr];
            lb1_rdata <= lb1[buf_addr];
            // BRAM 쓰기
            lb0[buf_addr] <= lb1_rdata;  // 1라인 전을 2라인 전으로
            lb1[buf_addr] <= gray_in;    // 현재 픽셀을 1라인 전으로
        end
    end

    // ----------------------------------------------------------
    // 행/열 카운터
    //   col_cnt: 현재 열 위치 (0 ~ IMG_WIDTH-1)
    //   row_cnt: 현재 행 위치 (0 ~ IMG_HEIGHT-1)
    // ----------------------------------------------------------
    logic [ADDR_W-1:0] col_cnt = '0;
    logic [ROW_W-1:0]  row_cnt = '0;

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            col_cnt  <= '0;
            row_cnt  <= '0;
            buf_addr <= '0;
        end else if (s_axis_tvalid && s_axis_tready) begin
            // buf_addr 업데이트
            buf_addr <= (buf_addr == ADDR_W'(IMG_WIDTH-1)) ? '0 : buf_addr + 1;

            if (s_axis_tlast) begin
                // 라인 끝: 열 카운터 리셋, 행 카운터 증가
                col_cnt <= '0;
                row_cnt <= (row_cnt == ROW_W'(IMG_HEIGHT-1)) ? '0 : row_cnt + 1;
            end else begin
                col_cnt <= col_cnt + 1;
            end
        end
    end

    // ----------------------------------------------------------
    // Window Buffer 슬라이딩 레지스터 (3×3)
    //   win[0][*]: 2라인 전 픽셀 (lb0 출력)
    //   win[1][*]: 1라인 전 픽셀 (lb1 출력)
    //   win[2][*]: 현재 라인 픽셀 (gray_in)
    //   열 방향: [0]=이전이전, [1]=이전, [2]=현재
    //
    // 슬라이딩: 새 픽셀이 들어올 때마다 각 행을 왼쪽으로 1칸 시프트
    //   이전: [A B C]   →   이후: [B C New]
    // ----------------------------------------------------------
    logic [7:0] win [0:2][0:2];

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            for (int r = 0; r < 3; r++)
                for (int c = 0; c < 3; c++)
                    win[r][c] <= 8'h00;
        end else if (s_axis_tvalid && s_axis_tready) begin
            // 행 0 (2라인 전): lb0 출력으로 업데이트
            win[0][0] <= win[0][1];
            win[0][1] <= win[0][2];
            win[0][2] <= lb0_rdata;    // Line Buffer 0 출력 (1클럭 지연 적용됨)

            // 행 1 (1라인 전): lb1 출력으로 업데이트
            win[1][0] <= win[1][1];
            win[1][1] <= win[1][2];
            win[1][2] <= lb1_rdata;    // Line Buffer 1 출력 (1클럭 지연 적용됨)

            // 행 2 (현재 라인): gray_in으로 업데이트
            win[2][0] <= win[2][1];
            win[2][1] <= win[2][2];
            win[2][2] <= gray_in;
        end
    end

    // ----------------------------------------------------------
    // Zero Padding: 경계 픽셀 마스킹
    //   행 경계 (row_cnt < 2): win[0][*] = 0
    //   열 경계 (col_cnt < 2): win[*][0] = 0
    //   열 우측 경계 (col_cnt >= IMG_WIDTH-1): win[*][2] = 0
    // ----------------------------------------------------------
    logic [7:0] wp [0:2][0:2];  // Zero-Padded Window

    always_comb begin
        // 기본값: Window Buffer 그대로
        for (int r = 0; r < 3; r++)
            for (int c = 0; c < 3; c++)
                wp[r][c] = win[r][c];

        // 상단 경계 처리 (2라인 버퍼가 채워지지 않은 경우)
        if (row_cnt < 2)
            for (int c = 0; c < 3; c++) wp[0][c] = 8'h00;

        // 좌측 경계 처리
        if (col_cnt < 2)
            for (int r = 0; r < 3; r++) wp[r][0] = 8'h00;

        // 우측 경계 처리
        if (col_cnt >= ADDR_W'(IMG_WIDTH - 1))
            for (int r = 0; r < 3; r++) wp[r][2] = 8'h00;
    end

    // ----------------------------------------------------------
    // Sobel X 연산 (수직 에지 검출)
    //   커널: [-1 0 1; -2 0 2; -1 0 1]
    //   범위: -255×4 ~ +255×4 = -1020 ~ +1020 (11비트 필요)
    //   → 12비트 부호 있는 연산 사용
    // ----------------------------------------------------------
    logic signed [11:0] gx;
    always_comb begin
        gx = (- $signed({4'b0, wp[0][0]}) + $signed({4'b0, wp[0][2]}))
           + ((-$signed({4'b0, wp[1][0]}) + $signed({4'b0, wp[1][2]})) <<< 1)
           + (- $signed({4'b0, wp[2][0]}) + $signed({4'b0, wp[2][2]}));
    end

    // ----------------------------------------------------------
    // Sobel Y 연산 (수평 에지 검출)
    //   커널: [-1 -2 -1; 0 0 0; 1 2 1]
    //   범위: -1020 ~ +1020 (12비트)
    // ----------------------------------------------------------
    logic signed [11:0] gy;
    always_comb begin
        gy = (- $signed({4'b0, wp[0][0]}) - ($signed({4'b0, wp[0][1]}) <<< 1) - $signed({4'b0, wp[0][2]}))
           + (  $signed({4'b0, wp[2][0]}) + ($signed({4'b0, wp[2][1]}) <<< 1) + $signed({4'b0, wp[2][2]}));
    end

    // ----------------------------------------------------------
    // Edge Magnitude: |Gx| + |Gy| (L1 근사)
    //   절댓값: 부호 비트가 1이면 2의 보수 취함
    //   합산: 최대 1020 + 1020 = 2040 → 12비트
    //   Saturation: 255 초과 → 255
    // ----------------------------------------------------------
    logic [11:0] abs_gx, abs_gy;
    logic [12:0] edge_mag;
    logic  [7:0] edge_out;

    always_comb begin
        // 절댓값
        abs_gx   = gx[11] ? (~gx[11:0] + 12'd1) : {1'b0, gx[10:0]};
        abs_gy   = gy[11] ? (~gy[11:0] + 12'd1) : {1'b0, gy[10:0]};

        // L1 합산 (13비트: 최대 2040+2040 불가, 실제 최대 2040 < 4096)
        edge_mag = {1'b0, abs_gx} + {1'b0, abs_gy};

        // 8비트 Saturation (255 초과 → FF)
        edge_out = (|edge_mag[12:8]) ? 8'hFF : edge_mag[7:0];
    end

    // ----------------------------------------------------------
    // 출력 타이밍 지연: TUSER/TLAST 2단 시프트 레지스터
    //   Line Buffer BRAM 읽기가 1클럭 지연되므로
    //   출력 데이터는 입력보다 약 2라인 + 몇 클럭 지연됨
    //   TUSER/TLAST도 동일하게 지연시켜 동기화
    // ----------------------------------------------------------
    logic tuser_d [0:2];  // [0]=1클럭 지연, [1]=2클럭, [2]=3클럭
    logic tlast_d [0:2];
    logic tvalid_d[0:2];

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            for (int i = 0; i < 3; i++) begin
                tuser_d[i]  <= 1'b0;
                tlast_d[i]  <= 1'b0;
                tvalid_d[i] <= 1'b0;
            end
        end else if (s_axis_tvalid && s_axis_tready) begin
            tuser_d[0]  <= s_axis_tuser;
            tlast_d[0]  <= s_axis_tlast;
            tvalid_d[0] <= s_axis_tvalid;
            for (int i = 1; i < 3; i++) begin
                tuser_d[i]  <= tuser_d[i-1];
                tlast_d[i]  <= tlast_d[i-1];
                tvalid_d[i] <= tvalid_d[i-1];
            end
        end
    end

    // ----------------------------------------------------------
    // TREADY 논리
    // ----------------------------------------------------------
    assign s_axis_tready = !m_axis_tvalid || m_axis_tready;

    // ----------------------------------------------------------
    // 출력 레지스터
    //   edge_out을 3채널로 복제: {E, E, E} (HDMI RGB888 호환)
    //   TUSER/TLAST는 2단 지연된 값 사용
    // ----------------------------------------------------------
    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tdata  <= '0;
            m_axis_tvalid <= 1'b0;
            m_axis_tlast  <= 1'b0;
            m_axis_tuser  <= 1'b0;
        end else begin
            if (s_axis_tvalid && s_axis_tready) begin
                m_axis_tdata  <= {edge_out, edge_out, edge_out};
                m_axis_tvalid <= tvalid_d[1];   // 2클럭 지연
                m_axis_tlast  <= tlast_d[1];
                m_axis_tuser  <= tuser_d[1];
            end else if (m_axis_tready) begin
                m_axis_tvalid <= 1'b0;
            end
        end
    end

endmodule
