// counter4.sv
// 4비트 업 카운터 — 0~15 순환, active-low 비동기 리셋
// 용도: 시뮬레이션 연습 + always_ff 패턴 학습
// 빌드 환경: Vivado 2022.2 (Design Sources에 추가)

`timescale 1ns / 1ps

module counter4 #(
    parameter int DATA_WIDTH = 4   // 카운터 비트 폭 (기본 4비트)
) (
    input  logic                     clk,    // 클럭
    input  logic                     rst_n,  // active-low 리셋
    input  logic                     en,     // 카운터 활성화 (1=카운트, 0=홀드)
    output logic [DATA_WIDTH-1:0]    cnt,    // 카운터 출력
    output logic                     ovf     // 최대값(2^N-1)에서 1클럭 HIGH
);

    // -- 카운터 레지스터 --------------------------------------------------------
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            // 비동기 리셋: rst_n이 0이 되는 즉시 (클럭 상관없이)
            cnt <= '0;
        end else if (en) begin
            // 클럭 상승 엣지 + en=1 일 때만 증가
            cnt <= cnt + 1;  // DATA_WIDTH 비트 오버플로 시 자동으로 0으로 돌아옴
        end
        // en=0 이면 cnt 유지 (else 없어도 always_ff에서 자동 홀드)
    end

    // -- 오버플로 검출 ----------------------------------------------------------
    // cnt가 최대값(2^N-1)이고 en이 1일 때 다음 클럭에서 오버플로
    assign ovf = en & (&cnt);  // &cnt = cnt의 모든 비트 AND -> 전부 1이면 1
    //  4비트 예: cnt=4'b1111 이면 (&cnt)=1 -> ovf=1

endmodule
