// =============================================================================
// signed_mac_demo.sv
// signed/unsigned 혼합 위험 데모 + 올바른 수정 예시
// 2권 Chapter 12 — SystemVerilog RTL 핵심 문법
// =============================================================================
// 목적: INT8 × INT8 곱셈에서 부호 처리 오류 패턴과 올바른 패턴을 비교
// =============================================================================

`timescale 1ns/1ps

module signed_mac_demo (
    input  logic        [7:0] pixel_u,     // unsigned INT8 픽셀 (0~255)
    input  logic signed [7:0] weight_s,    // signed INT8 가중치 (-128~127)
    output logic signed [15:0] result_wrong, // 잘못된 곱셈 결과
    output logic signed [15:0] result_ok     // 올바른 곱셈 결과
);

    // -------------------------------------------------------------------------
    // 잘못된 방법: unsigned * signed → 연산 전 unsigned로 변환됨
    // pixel_u가 unsigned이면 weight_s도 unsigned로 해석됨
    // 예: pixel_u=0xFF(255), weight_s=0xFF(-1)
    //     wrong: 255 × 255 = 65025 (잘못된 결과)
    //     ok:    255 × (-1) = -255  (올바른 결과)
    // -------------------------------------------------------------------------
    assign result_wrong = pixel_u * weight_s; // 버그! unsigned 우선 적용

    // -------------------------------------------------------------------------
    // 올바른 방법: $signed() 캐스팅으로 강제 signed 처리
    // -------------------------------------------------------------------------
    assign result_ok = $signed(pixel_u) * weight_s;

endmodule
