// and_gate.sv
// 2입력 AND 게이트 — Vivado Simulator 기초 실습 (Ch06)
// 빌드 환경: Vivado 2022.2 (Design Sources에 추가)

`timescale 1ns / 1ps

module and_gate (
    input  logic a,
    input  logic b,
    output logic y
);
    assign y = a & b;
endmodule
