// video_params_pkg.sv
// 영상 처리 시스템 공통 파라미터 패키지
// 1권 Chapter 17 -- 영상 데이터 흐름
//
// 사용 방법:
//   import video_params_pkg::*;
//
// 지원 해상도:
//   VGA  : 640x480  @ 60Hz  (픽셀 클럭 25.2 MHz)
//   HD   : 1280x720 @ 60Hz  (픽셀 클럭 74.25 MHz) <- 본 교재 기본
//   FHD  : 1920x1080 @ 60Hz (픽셀 클럭 148.5 MHz)

package video_params_pkg;

    // ──────────────────────────────────────────
    // 지원 해상도 파라미터
    // ──────────────────────────────────────────

    // 640x480 VGA (Pcam 테스트용, 처리 부하 낮음)
    parameter int VGA_H       = 640;
    parameter int VGA_V       = 480;
    parameter int VGA_H_TOTAL = 800;    // Active + H-Blank
    parameter int VGA_V_TOTAL = 525;    // Active + V-Blank
    parameter int VGA_FPS     = 60;
    // VGA pixel clock = 800 * 525 * 60 = 25.175 MHz (25.2 MHz 사용)

    // 1280x720 HD (본 교재 기본 해상도)
    parameter int HD_H        = 1280;
    parameter int HD_V        = 720;
    parameter int HD_H_TOTAL  = 1650;   // Active 1280 + H-Blank 370
    parameter int HD_V_TOTAL  = 750;    // Active 720  + V-Blank 30
    parameter int HD_FPS      = 60;
    // HD pixel clock = 1650 * 750 * 60 = 74.25 MHz

    // 1920x1080 FHD (고해상도 확장 실습용)
    parameter int FHD_H       = 1920;
    parameter int FHD_V       = 1080;
    parameter int FHD_H_TOTAL = 2200;
    parameter int FHD_V_TOTAL = 1125;
    parameter int FHD_FPS     = 60;
    // FHD pixel clock = 2200 * 1125 * 60 = 148.5 MHz

    // ──────────────────────────────────────────
    // 픽셀 형식 파라미터
    // ──────────────────────────────────────────
    parameter int PIXEL_WIDTH_RGB888  = 24;  // R[23:16] G[15:8] B[7:0]
    parameter int PIXEL_WIDTH_GRAY8   = 8;   // Grayscale 8비트
    parameter int BYTES_PER_PIXEL_RGB = 3;   // RGB888: 3바이트/픽셀

    // ──────────────────────────────────────────
    // 프레임 버퍼 크기 계산 함수
    // ──────────────────────────────────────────
    function automatic int frame_bytes(int h, int v, int bpp);
        return h * v * bpp;
    endfunction

    // 대역폭 계산 (바이트/초)
    function automatic longint bandwidth_bps(int h, int v, int fps, int bpp);
        return longint'(h) * v * fps * bpp;
    endfunction

endpackage
