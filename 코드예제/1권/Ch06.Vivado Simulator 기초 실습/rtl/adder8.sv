// adder8.sv
// 8비트 덧셈기 (캐리 입력/출력 포함)
// 용도: 실습 6-C Self-Checking Testbench 작성 대상
// 빌드 환경: Vivado 2022.2 (Design Sources에 추가)

`timescale 1ns / 1ps

module adder8 (
    input  logic [7:0] a,    // 피연산자 A
    input  logic [7:0] b,    // 피연산자 B
    input  logic       cin,  // 캐리 입력
    output logic [7:0] sum,  // 합 (8비트)
    output logic       cout  // 캐리 출력 (오버플로 검출용)
);
    // 9비트 중간 결과로 캐리 처리
    assign {cout, sum} = {1'b0, a} + {1'b0, b} + cin;
endmodule
