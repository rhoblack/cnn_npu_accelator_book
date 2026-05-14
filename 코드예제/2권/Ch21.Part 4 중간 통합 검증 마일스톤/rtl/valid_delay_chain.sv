// =============================================================================
// valid_delay_chain.sv
// 2권 Chapter 21: Part 4 중간 통합 검증 마일스톤 — 유틸리티 모듈
//
// 기능:
//   valid 신호를 N클럭 지연시키는 파라미터화된 시프트 레지스터
//   파이프라인 레이턴시 보상에 사용
//
// 사용 예:
//   // BRAM 레이턴시 1클럭 보상
//   valid_delay_chain #(.DELAY(1)) u_bram_dly (.clk, .rst,
//       .valid_in(fmap_addr_valid), .valid_out(mac_valid_in));
//
//   // MAC Array 레이턴시 3클럭 보상
//   valid_delay_chain #(.DELAY(3)) u_mac_dly (.clk, .rst,
//       .valid_in(mac_valid_in), .valid_out(fifo_s_tvalid));
// =============================================================================

`timescale 1ns / 1ps

module valid_delay_chain #(
    parameter int DELAY = 1   // 지연 클럭 수 (1 이상)
) (
    input  logic clk,
    input  logic rst,
    input  logic valid_in,
    output logic valid_out
);

    generate
        if (DELAY == 0) begin : gen_passthrough
            // 지연 없이 통과
            assign valid_out = valid_in;
        end else begin : gen_delay
            // DELAY 길이의 시프트 레지스터
            logic [DELAY-1:0] pipe;
            always_ff @(posedge clk or posedge rst) begin
                if (rst)
                    pipe <= '0;
                else
                    pipe <= {pipe[DELAY-2:0], valid_in};
            end
            assign valid_out = pipe[DELAY-1];
        end
    endgenerate

endmodule
