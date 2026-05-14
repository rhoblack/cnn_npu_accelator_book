// =============================================================================
// Module: relu.sv
// Chapter: 2권 Chapter 25 - ReLU와 Max Pooling 설계
// Description:
//   INT8 signed (혹은 wide signed) 값에 ReLU / Leaky ReLU를 적용한다.
//   ReLU  : x < 0 이면 0, 그 외 x 그대로 출력
//   Leaky : x < 0 이면 x >>> 3 (alpha = 1/8 근사), 그 외 x 그대로 출력
//   레이턴시: 1 클럭 (등록 후 출력)
// Parameters:
//   DATA_W   : 입력/출력 데이터 비트폭 (기본 24)
//   LEAKY_EN : 1이면 Leaky ReLU 활성화, 0이면 표준 ReLU
// Ports:
//   clk       : 시스템 클럭 (상승 에지 동작)
//   rst       : 동기 리셋 (active high)
//   data_in   : Conv Core 출력 (signed, DATA_W비트)
//   valid_in  : data_in 유효 신호
//   data_out  : ReLU 적용 결과 (signed, DATA_W비트)
//   valid_out : data_out 유효 신호
// =============================================================================

`timescale 1ns/1ps

module relu #(
    parameter int DATA_W   = 24,
    parameter bit LEAKY_EN = 1'b0
) (
    input  logic                        clk,
    input  logic                        rst,
    input  logic signed [DATA_W-1:0]    data_in,
    input  logic                        valid_in,
    output logic signed [DATA_W-1:0]    data_out,
    output logic                        valid_out
);

    // -----------------------------------------------------------------
    // 조합 논리: ReLU / Leaky ReLU 선택
    // -----------------------------------------------------------------
    logic signed [DATA_W-1:0] relu_comb;

    always_comb begin
        if (data_in[DATA_W-1]) begin
            // 음수 구간
            if (LEAKY_EN)
                relu_comb = data_in >>> 3;   // Leaky: alpha = 1/8
            else
                relu_comb = '0;              // ReLU: 0으로 고정
        end else begin
            relu_comb = data_in;             // 양수 그대로 통과
        end
    end

    // -----------------------------------------------------------------
    // 1클럭 레지스터 (타이밍 클로저 + valid 동기화)
    // -----------------------------------------------------------------
    always_ff @(posedge clk) begin
        if (rst) begin
            data_out  <= '0;
            valid_out <= 1'b0;
        end else begin
            data_out  <= relu_comb;
            valid_out <= valid_in;
        end
    end

endmodule
