// addr_gen_1d.sv
// 1D Address Generator — 0부터 DEPTH-1까지 순환 카운터
// Chapter 20. Address Generator 설계 (2권 Part 4)
//
// 파라미터:
//   DEPTH — 주소 공간 크기 (기본: 784 = 28×28)
//
// 인터페이스:
//   clk   — 클럭
//   rst   — 비동기 리셋 (active-high)
//   en    — 주소 증가 인에이블
//   addr  — 현재 주소 출력
//   done  — DEPTH-1 도달 시 1클럭 펄스

module addr_gen_1d #(
    parameter int DEPTH = 784   // 28×28
) (
    input  logic                     clk,
    input  logic                     rst,
    input  logic                     en,
    output logic [$clog2(DEPTH)-1:0] addr,
    output logic                     done
);

    always_ff @(posedge clk or posedge rst) begin
        if (rst)
            addr <= '0;
        else if (en) begin
            if (addr == DEPTH - 1)
                addr <= '0;
            else
                addr <= addr + 1'b1;
        end
    end

    // done: 마지막 주소에 도달한 클럭에서 1클럭 펄스
    assign done = en && (addr == DEPTH - 1);

endmodule
