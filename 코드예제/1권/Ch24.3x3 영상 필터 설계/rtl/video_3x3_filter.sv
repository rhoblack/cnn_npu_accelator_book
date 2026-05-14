// video_3x3_filter.sv
// 3×3 다중 영상 필터 (Blur, Gaussian, Sharpen, Sobel X, Sobel Y, Edge)
// 1권 Chapter 24 -- 3×3 영상 필터 설계
//
// filter_sel로 필터 선택:
//   0: Bypass (원본)
//   1: Blur (9픽셀 합산, 1/8 근사)
//   2: Gaussian Blur (가중치 합 16, >>4)
//   3: Sharpen (중심 ×5, 상하좌우 -1)
//   4: Sobel X (수직 에지)
//   5: Sobel Y (수평 에지)
//   6: Edge Magnitude (|Gx|+|Gy|)
//
// 입력: Grayscale 8비트 (DATA_WIDTH=8)
// 출력: 24비트 {result, result, result}
//
// Ch20 Testbench와 연결 가능 (filter_sel 고정 후 사용)

module video_3x3_filter #(
    parameter int IMG_WIDTH   = 1280,
    parameter int IMG_HEIGHT  = 720,
    parameter int DATA_WIDTH  = 8,
    parameter int OUT_WIDTH   = 24
) (
    input  logic                   aclk,
    input  logic                   aresetn,

    // 필터 선택 (0~6)
    input  logic [2:0]             filter_sel,

    // Slave 포트
    input  logic [DATA_WIDTH-1:0]  s_axis_tdata,
    input  logic                   s_axis_tvalid,
    output logic                   s_axis_tready,
    input  logic                   s_axis_tlast,
    input  logic                   s_axis_tuser,

    // Master 포트
    output logic [OUT_WIDTH-1:0]   m_axis_tdata,
    output logic                   m_axis_tvalid,
    input  logic                   m_axis_tready,
    output logic                   m_axis_tlast,
    output logic                   m_axis_tuser
);

    localparam int ADDR_W = $clog2(IMG_WIDTH);
    localparam int ROW_W  = $clog2(IMG_HEIGHT);

    logic [7:0] gray_in;
    assign gray_in = s_axis_tdata[7:0];

    // ----------------------------------------------------------
    // Line Buffer (BRAM 추론)
    // ----------------------------------------------------------
    (* ram_style = "block" *) logic [7:0] lb0 [0:IMG_WIDTH-1];
    (* ram_style = "block" *) logic [7:0] lb1 [0:IMG_WIDTH-1];

    logic [ADDR_W-1:0] buf_addr  = '0;
    logic [7:0]        lb0_rdata = 8'h00;
    logic [7:0]        lb1_rdata = 8'h00;

    always_ff @(posedge aclk) begin
        if (s_axis_tvalid && s_axis_tready) begin
            lb0_rdata     <= lb0[buf_addr];
            lb1_rdata     <= lb1[buf_addr];
            lb0[buf_addr] <= lb1_rdata;
            lb1[buf_addr] <= gray_in;
        end
    end

    // ----------------------------------------------------------
    // 행/열 카운터
    // ----------------------------------------------------------
    logic [ADDR_W-1:0] col_cnt = '0;
    logic [ROW_W-1:0]  row_cnt = '0;

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            col_cnt <= '0; row_cnt <= '0; buf_addr <= '0;
        end else if (s_axis_tvalid && s_axis_tready) begin
            buf_addr <= (buf_addr == ADDR_W'(IMG_WIDTH-1)) ? '0 : buf_addr + 1;
            if (s_axis_tlast) begin
                col_cnt <= '0;
                row_cnt <= (row_cnt == ROW_W'(IMG_HEIGHT-1)) ? '0 : row_cnt + 1;
            end else
                col_cnt <= col_cnt + 1;
        end
    end

    // ----------------------------------------------------------
    // Window Buffer (3×3)
    // ----------------------------------------------------------
    logic [7:0] win [0:2][0:2];

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            for (int r=0; r<3; r++) for (int c=0; c<3; c++) win[r][c] <= '0;
        end else if (s_axis_tvalid && s_axis_tready) begin
            win[0][0] <= win[0][1]; win[0][1] <= win[0][2]; win[0][2] <= lb0_rdata;
            win[1][0] <= win[1][1]; win[1][1] <= win[1][2]; win[1][2] <= lb1_rdata;
            win[2][0] <= win[2][1]; win[2][1] <= win[2][2]; win[2][2] <= gray_in;
        end
    end

    // ----------------------------------------------------------
    // Zero Padding
    // ----------------------------------------------------------
    logic [7:0] wp [0:2][0:2];
    always_comb begin
        for (int r=0; r<3; r++) for (int c=0; c<3; c++) wp[r][c] = win[r][c];
        if (row_cnt < 2) for (int c=0; c<3; c++) wp[0][c] = '0;
        if (col_cnt < 2) for (int r=0; r<3; r++) wp[r][0] = '0;
        if (col_cnt >= ADDR_W'(IMG_WIDTH-1)) for (int r=0; r<3; r++) wp[r][2] = '0;
    end

    // ----------------------------------------------------------
    // Blur (9픽셀 합산 >> 3 = 1/8 근사)
    // ----------------------------------------------------------
    logic [11:0] blur_sum;
    logic  [7:0] blur_out;
    always_comb begin
        blur_sum = {4'b0, wp[0][0]} + {4'b0, wp[0][1]} + {4'b0, wp[0][2]}
                 + {4'b0, wp[1][0]} + {4'b0, wp[1][1]} + {4'b0, wp[1][2]}
                 + {4'b0, wp[2][0]} + {4'b0, wp[2][1]} + {4'b0, wp[2][2]};
        blur_out = blur_sum[10:3];   // >> 3 (1/8 근사)
    end

    // ----------------------------------------------------------
    // Gaussian Blur ([1 2 1; 2 4 2; 1 2 1] / 16)
    // ----------------------------------------------------------
    logic [11:0] gauss_sum;
    logic  [7:0] gauss_out;
    always_comb begin
        gauss_sum = {4'b0, wp[0][0]}
                  + {3'b0, wp[0][1], 1'b0}     // ×2
                  + {4'b0, wp[0][2]}
                  + {3'b0, wp[1][0], 1'b0}     // ×2
                  + {2'b0, wp[1][1], 2'b0}     // ×4
                  + {3'b0, wp[1][2], 1'b0}     // ×2
                  + {4'b0, wp[2][0]}
                  + {3'b0, wp[2][1], 1'b0}     // ×2
                  + {4'b0, wp[2][2]};
        gauss_out = gauss_sum[11:4];  // >> 4 (1/16)
    end

    // ----------------------------------------------------------
    // Sharpen ([0 -1 0; -1 5 -1; 0 -1 0])
    // ----------------------------------------------------------
    logic signed [11:0] sharp_sum;
    logic          [7:0] sharp_out;
    always_comb begin
        sharp_sum = - $signed({4'b0, wp[0][1]})
                    - $signed({4'b0, wp[1][0]})
                    + ($signed({4'b0, wp[1][1]}) * 12'sd5)
                    - $signed({4'b0, wp[1][2]})
                    - $signed({4'b0, wp[2][1]});
        if (sharp_sum < 0)        sharp_out = 8'h00;
        else if (sharp_sum > 255) sharp_out = 8'hFF;
        else                      sharp_out = sharp_sum[7:0];
    end

    // ----------------------------------------------------------
    // Sobel X ([-1 0 1; -2 0 2; -1 0 1])
    // ----------------------------------------------------------
    logic signed [11:0] gx;
    always_comb begin
        gx = (- $signed({4'b0, wp[0][0]}) + $signed({4'b0, wp[0][2]}))
           + ((-$signed({4'b0, wp[1][0]}) + $signed({4'b0, wp[1][2]})) <<< 1)
           + (- $signed({4'b0, wp[2][0]}) + $signed({4'b0, wp[2][2]}));
    end

    logic [11:0] abs_gx;
    logic  [7:0] sobel_x_out;
    always_comb begin
        abs_gx      = gx[11] ? (~gx[11:0] + 12'd1) : {1'b0, gx[10:0]};
        sobel_x_out = (|abs_gx[11:8]) ? 8'hFF : abs_gx[7:0];
    end

    // ----------------------------------------------------------
    // Sobel Y ([-1 -2 -1; 0 0 0; 1 2 1])
    // ----------------------------------------------------------
    logic signed [11:0] gy;
    always_comb begin
        gy = (- $signed({4'b0, wp[0][0]}) - ($signed({4'b0, wp[0][1]}) <<< 1) - $signed({4'b0, wp[0][2]}))
           + (  $signed({4'b0, wp[2][0]}) + ($signed({4'b0, wp[2][1]}) <<< 1) + $signed({4'b0, wp[2][2]}));
    end

    logic [11:0] abs_gy;
    logic  [7:0] sobel_y_out;
    always_comb begin
        abs_gy      = gy[11] ? (~gy[11:0] + 12'd1) : {1'b0, gy[10:0]};
        sobel_y_out = (|abs_gy[11:8]) ? 8'hFF : abs_gy[7:0];
    end

    // ----------------------------------------------------------
    // Edge Magnitude: |Gx| + |Gy|
    // ----------------------------------------------------------
    logic [12:0] edge_mag;
    logic  [7:0] edge_out;
    always_comb begin
        edge_mag = {1'b0, abs_gx} + {1'b0, abs_gy};
        edge_out = (|edge_mag[12:8]) ? 8'hFF : edge_mag[7:0];
    end

    // ----------------------------------------------------------
    // 필터 선택 MUX
    // ----------------------------------------------------------
    logic [7:0] selected;
    always_comb begin
        case (filter_sel)
            3'd0: selected = gray_in;      // Bypass
            3'd1: selected = blur_out;     // Blur
            3'd2: selected = gauss_out;    // Gaussian
            3'd3: selected = sharp_out;    // Sharpen
            3'd4: selected = sobel_x_out;  // Sobel X
            3'd5: selected = sobel_y_out;  // Sobel Y
            3'd6: selected = edge_out;     // Edge Magnitude
            default: selected = gray_in;
        endcase
    end

    // ----------------------------------------------------------
    // TUSER/TLAST 지연 (2단)
    // ----------------------------------------------------------
    logic tuser_d [0:2];
    logic tlast_d [0:2];
    logic tvalid_d[0:2];

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            for (int i=0; i<3; i++) begin
                tuser_d[i] <= 0; tlast_d[i] <= 0; tvalid_d[i] <= 0;
            end
        end else if (s_axis_tvalid && s_axis_tready) begin
            tuser_d[0]  <= s_axis_tuser;
            tlast_d[0]  <= s_axis_tlast;
            tvalid_d[0] <= s_axis_tvalid;
            for (int i=1; i<3; i++) begin
                tuser_d[i]  <= tuser_d[i-1];
                tlast_d[i]  <= tlast_d[i-1];
                tvalid_d[i] <= tvalid_d[i-1];
            end
        end
    end

    // ----------------------------------------------------------
    // TREADY 논리 및 출력 레지스터
    // ----------------------------------------------------------
    assign s_axis_tready = !m_axis_tvalid || m_axis_tready;

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tdata  <= '0;
            m_axis_tvalid <= 0;
            m_axis_tlast  <= 0;
            m_axis_tuser  <= 0;
        end else begin
            if (s_axis_tvalid && s_axis_tready) begin
                m_axis_tdata  <= {selected, selected, selected};
                m_axis_tvalid <= tvalid_d[1];
                m_axis_tlast  <= tlast_d[1];
                m_axis_tuser  <= tuser_d[1];
            end else if (m_axis_tready)
                m_axis_tvalid <= 0;
        end
    end

endmodule
