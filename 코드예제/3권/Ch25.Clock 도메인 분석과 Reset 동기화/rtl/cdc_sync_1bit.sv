// cdc_sync_1bit.sv
// Ch25. Clock 도메인 분석과 Reset 동기화
// 단일 비트 Clock Domain Crossing 2-Flop Synchronizer
//
// 적용 대상:
//   - 단일 비트 상태 신호 (enable, done, valid 등)
//   - 느리게 변하는 신호 (샘플링 윈도우 > 목적지 클럭 주기)
//
// 적용 불가:
//   - 다중 비트 데이터 버스 (Gray 코드 또는 ASYNC FIFO 사용)
//   - 연속 펄스 신호 (펄스 폭 > 목적지 클럭 주기 × 2 이상)
//
// 사용 방법:
//   cdc_sync_1bit u_sync (
//       .src_data(overlay_done_src),
//       .dst_clk(axi_clk), .dst_rst_n(axi_rst_n),
//       .dst_data(overlay_done_dst)
//   );

module cdc_sync_1bit #(
    parameter int STAGES = 2  // 동기화 단수 (권장: 2, 고신뢰성: 3)
)(
    input  logic src_data,   // 소스 클럭 도메인 신호 (비동기 입력)
    input  logic dst_clk,    // 목적지 클럭 도메인 클럭
    input  logic dst_rst_n,  // 목적지 도메인 Active-Low 리셋
    output logic dst_data    // 동기화된 출력
);

    // ASYNC_REG: Vivado CDC 분석 도구에게 이 FF들이 Synchronizer임을 명시
    (* ASYNC_REG = "TRUE" *) logic [STAGES-1:0] sync_ff;

    always_ff @(posedge dst_clk or negedge dst_rst_n) begin
        if (!dst_rst_n) begin
            sync_ff <= '0;
        end else begin
            sync_ff <= {sync_ff[STAGES-2:0], src_data};
        end
    end

    assign dst_data = sync_ff[STAGES-1];

endmodule


// ─── 시스템 Reset 제어 모듈 ───────────────────────────────────
// system_reset_ctrl.sv
// 3권 통합 시스템 Reset 분배 모듈
// PS에서 제공하는 단일 ps_rst_n을 각 클럭 도메인에 맞게 동기화

module system_reset_ctrl (
    input  logic ps_fclk0,       // 100 MHz (AXI + CNN 클럭)
    input  logic pixel_clk,      // 148.5 MHz (HDMI Pixel 클럭)
    input  logic ps_rst_n,       // PS 제공 리셋 (Active Low)
    output logic axi_rst_n,      // AXI 도메인용 동기화된 리셋
    output logic cnn_rst_n,      // CNN Core 도메인 리셋 (axi_rst_n 공유)
    output logic pixel_rst_n     // Pixel 도메인용 동기화된 리셋
);

    // AXI 도메인 리셋 동기화 (ps_fclk0 = 100 MHz)
    reset_sync #(.STAGES(2)) u_axi_rst (
        .arst_n (ps_rst_n),
        .clk    (ps_fclk0),
        .srst_n (axi_rst_n)
    );

    // CNN Core는 AXI와 같은 클럭 도메인 → 동일 리셋 사용
    assign cnn_rst_n = axi_rst_n;

    // Pixel 도메인 리셋 동기화 (pixel_clk = 148.5 MHz)
    reset_sync #(.STAGES(2)) u_pix_rst (
        .arst_n (ps_rst_n),
        .clk    (pixel_clk),
        .srst_n (pixel_rst_n)
    );

endmodule
