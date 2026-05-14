// reset_sync.sv
// Ch25. Clock 도메인 분석과 Reset 동기화
// Asynchronous Assert / Synchronous De-assert Reset 동기화 모듈
//
// 사용 방법:
//   reset_sync #(.STAGES(2)) u_rst (
//       .arst_n(ps_rst_n), .clk(fclk0), .srst_n(axi_rst_n)
//   );
//
// 주의: STAGES는 반드시 2 이상이어야 함
//       (* ASYNC_REG = "TRUE" *) 속성이 없으면 Vivado CDC 경고 발생

module reset_sync #(
    parameter int STAGES = 2  // 동기화 단수 (권장: 2~3)
)(
    input  logic arst_n,   // 비동기 리셋 입력 (Active Low, 외부 공급)
    input  logic clk,      // 목표 클럭 도메인 클럭
    output logic srst_n    // 동기화된 리셋 출력 (Active Low)
);

    // ASYNC_REG 속성: Vivado에게 이 FF들이 CDC Synchronizer임을 명시
    // 효과:
    //   1. Vivado P&R이 이 FF들을 같은 Slice에 배치 (전파 시간 최소화)
    //   2. Timing 분석에서 이 경로를 CDC로 처리 (False Path로 분류 가능)
    //   3. report_cdc에서 "Safe" 경로로 인식
    (* ASYNC_REG = "TRUE" *) logic [STAGES-1:0] sync_chain;

    always_ff @(posedge clk or negedge arst_n) begin
        if (!arst_n) begin
            // Async Assert: arst_n이 0이 되는 즉시 (클럭 무관) 리셋
            sync_chain <= '0;
        end else begin
            // Sync De-assert: arst_n이 1이 된 후 STAGES 클럭 뒤 해제
            // 체인 동작: {sync_chain[STAGES-2:0], 1'b1}
            // → sync_chain[0] = 1 (첫 클럭)
            // → sync_chain[1] = sync_chain[0] (두 번째 클럭)
            // → ... → sync_chain[STAGES-1] = 1 (STAGES번째 클럭)
            sync_chain <= (sync_chain << 1) | 1'b1;
        end
    end

    // 최상위 비트가 동기화된 리셋 출력
    assign srst_n = sync_chain[STAGES-1];

endmodule
