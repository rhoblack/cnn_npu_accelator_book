/**
 * overlay.c
 * HDMI Frame Buffer 직접 Pixel Write 기반 Overlay 구현
 * Zybo Z7-20 Bare-metal 환경
 *
 * 빌드 환경: Vitis 2022.1 / Xilinx SDK
 * 컴파일러 옵션: -O2 -Wall
 *
 * 참고:
 *   - Frame Buffer 포맷: RGB888 (3바이트/픽셀)
 *   - ARM Cortex-A9 캐시 활성화 상태를 가정
 *   - overlay_flush() 호출 없이는 VDMA에서 변경 내용 보이지 않음
 */

#include "overlay.h"
#include "xil_cache.h"
#include <string.h>

/* ── 내부 상태 변수 ──────────────────────────────────────── */
static volatile uint8_t  *g_fb = NULL;   /* RGB888 Frame Buffer 포인터 */
static uint32_t           g_fb_base = 0; /* 베이스 주소 (Cache Flush에 사용) */

/* ── 내부 유틸 매크로 ────────────────────────────────────── */

/* 좌표가 Frame Buffer 범위 안에 있는지 확인 */
#define IN_BOUNDS(x, y) \
    ((x) >= 0 && (x) < FB_WIDTH && (y) >= 0 && (y) < FB_HEIGHT)

/* 값을 [lo, hi] 범위로 클리핑 */
#define CLIP(v, lo, hi) \
    ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))

static inline void fb_write_rgb888(int x, int y, uint32_t color)
{
    volatile uint8_t *p = g_fb + (y * FB_STRIDE) + (x * FB_BPP);
    p[0] = (uint8_t)((color >> 16) & 0xFFu);  /* R */
    p[1] = (uint8_t)((color >> 8)  & 0xFFu);  /* G */
    p[2] = (uint8_t)( color        & 0xFFu);  /* B */
}

/* ── 구현 ────────────────────────────────────────────────── */

/**
 * overlay_init() — 모듈 초기화
 */
void overlay_init(uint32_t fb_base)
{
    g_fb_base = fb_base;
    g_fb      = (volatile uint8_t *)fb_base;
}

/**
 * overlay_draw_pixel() — 단일 픽셀 쓰기
 * 범위 검사 포함: 경계 밖 좌표는 무시
 */
void overlay_draw_pixel(int x, int y, uint32_t color)
{
    if (!IN_BOUNDS(x, y)) return;
    fb_write_rgb888(x, y, color);
}

/**
 * overlay_draw_hline() — 수평 선분 그리기
 * thick: 선 두께 (y 방향으로 thick 픽셀 반복)
 */
void overlay_draw_hline(int x0, int x1, int y, uint32_t color, int thick)
{
    /* x0 <= x1 정렬 */
    if (x0 > x1) { int t = x0; x0 = x1; x1 = t; }
    /* 경계 클리핑 */
    x0 = CLIP(x0, 0, FB_WIDTH - 1);
    x1 = CLIP(x1, 0, FB_WIDTH - 1);

    for (int t = 0; t < thick; t++) {
        int cy = y + t;
        if (cy < 0 || cy >= FB_HEIGHT) continue;
        for (int x = x0; x <= x1; x++) {
            fb_write_rgb888(x, cy, color);
        }
    }
}

/**
 * overlay_draw_vline() — 수직 선분 그리기
 * thick: 선 두께 (x 방향으로 thick 픽셀 반복)
 */
void overlay_draw_vline(int x, int y0, int y1, uint32_t color, int thick)
{
    /* y0 <= y1 정렬 */
    if (y0 > y1) { int t = y0; y0 = y1; y1 = t; }
    /* 경계 클리핑 */
    y0 = CLIP(y0, 0, FB_HEIGHT - 1);
    y1 = CLIP(y1, 0, FB_HEIGHT - 1);

    for (int t = 0; t < thick; t++) {
        int cx = x + t;
        if (cx < 0 || cx >= FB_WIDTH) continue;
        for (int y = y0; y <= y1; y++) {
            fb_write_rgb888(cx, y, color);
        }
    }
}

/**
 * overlay_draw_box() — 사각형 테두리 그리기
 *
 * 좌표계:
 *   (x, y)         — 좌상단
 *   (x+w-1, y)     — 우상단
 *   (x, y+h-1)     — 좌하단
 *   (x+w-1, y+h-1) — 우하단
 *
 * thick 만큼 선을 안쪽으로 두껍게 그림 (바깥 경계 기준)
 */
void overlay_draw_box(int x, int y, int w, int h, uint32_t color, int thick)
{
    int x1 = x + w - 1;
    int y1 = y + h - 1;

    /* 상단 변 */
    overlay_draw_hline(x, x1, y, color, thick);
    /* 하단 변: 두께만큼 위로 올라가도록 y1-(thick-1) 시작 */
    overlay_draw_hline(x, x1, y1 - (thick - 1), color, thick);
    /* 좌측 변 (상하단과 겹치지 않게 y+thick ~ y1-thick) */
    overlay_draw_vline(x, y + thick, y1 - thick, color, thick);
    /* 우측 변 */
    overlay_draw_vline(x1 - (thick - 1), y + thick, y1 - thick, color, thick);
}

/**
 * overlay_fill_rect() — 사각형 영역 채우기
 */
void overlay_fill_rect(int x, int y, int w, int h, uint32_t color)
{
    int x_end = CLIP(x + w, 0, FB_WIDTH);
    int y_end = CLIP(y + h, 0, FB_HEIGHT);
    int x_st  = CLIP(x, 0, FB_WIDTH);
    int y_st  = CLIP(y, 0, FB_HEIGHT);

    for (int cy = y_st; cy < y_end; cy++) {
        for (int cx = x_st; cx < x_end; cx++) {
            fb_write_rgb888(cx, cy, color);
        }
    }
}

/**
 * overlay_clear_region() — 영역을 검정으로 지우기
 */
void overlay_clear_region(int x, int y, int w, int h)
{
    overlay_fill_rect(x, y, w, h, COLOR_BLACK);
}

/**
 * overlay_flush() — 전체 Frame Buffer Cache Flush
 * ARM Cortex-A9 Data Cache를 DDR로 Write-back
 * VDMA가 갱신된 픽셀을 읽으려면 이 함수 호출 필수
 */
void overlay_flush(void)
{
    Xil_DCacheFlushRange((UINTPTR)g_fb_base, FB_SIZE);
}

/**
 * overlay_flush_region() — 특정 사각형 영역만 Cache Flush
 * 전체 Flush보다 빠르나, 영역 경계를 캐시 라인(32바이트) 크기로 정렬해야 함
 *
 * 주의: ARM Cortex-A9 캐시 라인 = 32바이트이다.
 *       RGB888은 픽셀 경계와 캐시 라인 경계가 항상 일치하지 않으므로,
 *       성능이 중요하면 row_addr/row_len을 32바이트 단위로 확장한다.
 */
void overlay_flush_region(int x, int y, int w, int h)
{
    /* 각 행을 개별 Flush */
    for (int cy = y; cy < y + h && cy < FB_HEIGHT; cy++) {
        UINTPTR row_addr = (UINTPTR)g_fb_base
                         + (UINTPTR)(cy * FB_STRIDE)
                         + (UINTPTR)(x  * FB_BPP);
        UINTPTR row_len  = (UINTPTR)(w * FB_BPP);
        Xil_DCacheFlushRange(row_addr, row_len);
    }
}

/**
 * debug_fill_stripes() — 진단용 줄무늬 패턴
 * 화면 전체를 60픽셀 높이 6가지 색 줄무늬로 채움
 * HDMI 출력 동작 확인용
 */
void debug_fill_stripes(void)
{
    static const uint32_t colors[6] = {
        COLOR_RED, COLOR_GREEN, COLOR_BLUE,
        COLOR_YELLOW, COLOR_CYAN, COLOR_MAGENTA
    };
    for (int y = 0; y < FB_HEIGHT; y++) {
        uint32_t c = colors[(y / 60) % 6];
        for (int x = 0; x < FB_WIDTH; x++) {
            fb_write_rgb888(x, y, c);
        }
    }
    overlay_flush();
}

/**
 * debug_fill_solid() — 진단용 단색 화면 채우기
 */
void debug_fill_solid(uint32_t color)
{
    for (int y = 0; y < FB_HEIGHT; y++) {
        for (int x = 0; x < FB_WIDTH; x++) {
            fb_write_rgb888(x, y, color);
        }
    }
    overlay_flush();
}
