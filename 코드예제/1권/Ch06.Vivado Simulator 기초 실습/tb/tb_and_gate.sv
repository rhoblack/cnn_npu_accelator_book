// tb_and_gate.sv
// and_gate 모듈 Testbench — Ch06 실습 6-A
// Simulation Sources에 추가하고 tb_and_gate를 Simulation Top으로 설정
//
// 실행 방법: Vivado → Run Simulation → Run Behavioral Simulation

`timescale 1ns / 1ps

module tb_and_gate;

    // DUT(Device Under Test)에 연결할 신호 선언
    logic a, b, y;

    // DUT 인스턴스화
    and_gate uut (
        .a(a),
        .b(b),
        .y(y)
    );

    // 자극(Stimulus) 생성
    initial begin
        $display("=== AND Gate Simulation Start ===");

        a = 1'b0; b = 1'b0; #10;
        $display("t=%0t  a=%b b=%b y=%b", $time, a, b, y);

        a = 1'b0; b = 1'b1; #10;
        $display("t=%0t  a=%b b=%b y=%b", $time, a, b, y);

        a = 1'b1; b = 1'b0; #10;
        $display("t=%0t  a=%b b=%b y=%b", $time, a, b, y);

        a = 1'b1; b = 1'b1; #10;
        $display("t=%0t  a=%b b=%b y=%b", $time, a, b, y);

        $display("=== Simulation done ===");
        $finish;
    end

endmodule
