/**
 * overlay.h
 * HDMI Frame Buffer 직접 Pixel Write 기반 Overlay 모듈
 * Zybo Z7-20 Bare-metal 환경 (Vitis / Xilinx SDK)
 *
 * 의존성:
 *   - xil_cache.h  (Xil_DCacheFlushRange)
 *   - xil_types.h  (UINTPTR, u32)
 *   - memory_map.h (FRAME_BUFFER_BASE, FB_WIDTH, FB_HEIGHT)
 *
 * 포맷: XRGB8888 (4bytes/pixel, 최상위 바이트 무시)
 *   pixel = 0x00_RR_GG_BB
 */

#ifndef OVERLAY_H
#define OVERLAY_H

#include <stdint.h>
#include "xil_cache.h"

/* ── 해상도 및 포맷 상수 ─────────────────────────────────── */
#ifndef FB_WIDTH
#define FB_WIDTH        1280
#endif
#ifndef FB_HEIGHT
#define FB_HEIGHT       720
#endif
#define FB_BPP          4                          /* bytes per pixel (XRGB8888) */
#define FB_STRIDE       (FB_WIDTH * FB_BPP)        /* 한 행의 바이트 수           */
#define FB_SIZE         (FB_STRIDE * FB_HEIGHT)    /* 전체 Frame Buffer 바이트    */

/* ── Frame Buffer 베이스 주소 ────────────────────────────── */
#ifndef FRAME_BUFFER_BASE
#define FRAME_BUFFER_BASE   0x10000000UL
#endif

/* ── 자주 쓰는 색상 상수 (0x00RRGGBB) ──────────────────── */
#define COLOR_BLACK     0x00000000UL
#define COLOR_WHITE     0x00FFFFFFUL
#define COLOR_RED       0x00FF0000UL
#define COLOR_GREEN     0x0000FF00UL
#define COLOR_BLUE      0x000000FFUL
#define COLOR_YELLOW    0x00FFFF00UL
#define COLOR_CYAN      0x0000FFFFUL
#define COLOR_MAGENTA   0x00FF00FFUL
#define COLOR_ORANGE    0x00FF8000UL

/* ── 공개 함수 선언 ──────────────────────────────────────── */

/**
 * overlay_init() — Overlay 모듈 초기화
 * @param fb_base : Frame Buffer 물리 베이스 주소
 */
void overlay_init(uint32_t fb_base);

/**
 * overlay_draw_pixel() — 단일 픽셀 쓰기
 * @param x, y  : 픽셀 좌표 (0-based)
 * @param color : XRGB8888 색상 값
 */
void overlay_draw_pixel(int x, int y, uint32_t color);

/**
 * overlay_draw_hline() — 수평 선분 그리기
 * @param x0, x1 : 시작/끝 x (x0 <= x1)
 * @param y      : y 좌표
 * @param color  : 색상
 * @param thick  : 선 두께 (픽셀 단위, 아래 방향으로 확장)
 */
void overlay_draw_hline(int x0, int x1, int y, uint32_t color, int thick);

/**
 * overlay_draw_vline() — 수직 선분 그리기
 * @param x      : x 좌표
 * @param y0, y1 : 시작/끝 y (y0 <= y1)
 * @param color  : 색상
 * @param thick  : 선 두께 (오른쪽 방향으로 확장)
 */
void overlay_draw_vline(int x, int y0, int y1, uint32_t color, int thick);

/**
 * overlay_draw_box() — 사각형 테두리 그리기
 * @param x, y  : 좌상단 좌표
 * @param w, h  : 너비, 높이
 * @param color : 색상
 * @param thick : 선 두께
 */
void overlay_draw_box(int x, int y, int w, int h, uint32_t color, int thick);

/**
 * overlay_fill_rect() — 사각형 영역 채우기
 * @param x, y  : 좌상단 좌표
 * @param w, h  : 너비, 높이
 * @param color : 채울 색상
 */
void overlay_fill_rect(int x, int y, int w, int h, uint32_t color);

/**
 * overlay_clear_region() — 영역 지우기 (검정으로 채우기)
 */
void overlay_clear_region(int x, int y, int w, int h);

/**
 * overlay_flush() — 변경된 Frame Buffer를 DDR에 Write-back
 * Overlay 쓰기 완료 후 반드시 호출해야 VDMA가 최신 데이터를 읽음
 */
void overlay_flush(void);

/**
 * overlay_flush_region() — 특정 영역만 Cache Flush
 * 전체 Flush 대신 변경 영역만 Flush하여 성능 개선
 * @param x, y : 좌상단 좌표
 * @param w, h : 너비, 높이
 */
void overlay_flush_region(int x, int y, int w, int h);

/**
 * debug_fill_stripes() — 진단용 줄무늬 패턴 채우기
 * 화면 전체를 6가지 색상 줄무늬로 채워 HDMI 출력 동작 확인
 */
void debug_fill_stripes(void);

/**
 * debug_fill_solid() — 진단용 단색 화면 채우기
 * @param color : 채울 색상
 */
void debug_fill_solid(uint32_t color);

#endif /* OVERLAY_H */
