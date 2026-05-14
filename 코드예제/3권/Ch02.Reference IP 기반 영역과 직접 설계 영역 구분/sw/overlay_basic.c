/**
 * overlay_basic.c
 * ---------------
 * 3권 Chapter 2 — PS 직접 쓰기 방식 HDMI Overlay 기본 구현
 *
 * Frame Buffer에 직접 픽셀을 쓰는 방식으로 Overlay를 구현합니다.
 * - draw_pixel: 단일 픽셀 쓰기
 * - draw_hline / draw_vline: 수평/수직 선 그리기
 * - draw_box: 사각형 박스 외곽선 그리기
 * - draw_filled_box: 채워진 사각형
 * - draw_char: 단순 비트맵 폰트 문자 (5×7)
 * - draw_string: 문자열 렌더링
 *
 * 사용 환경: Xilinx Vitis Bare-metal (Zynq-7020)
 */

#include <stdint.h>
#include <string.h>
#include "xil_cache.h"

/* ============================================================
 * 1. 타입 및 상수 정의
 * ============================================================ */

/* RGB888 색상 상수 */
#define COLOR_WHITE    0x00FFFFFFUL
#define COLOR_BLACK    0x00000000UL
#define COLOR_RED      0x00FF0000UL
#define COLOR_GREEN    0x0000FF00UL
#define COLOR_BLUE     0x000000FFUL
#define COLOR_YELLOW   0x00FFFF00UL
#define COLOR_CYAN     0x0000FFFFUL
#define COLOR_MAGENTA  0x00FF00FFUL

/* 디폴트 해상도 */
#define FRAME_WIDTH    1280
#define FRAME_HEIGHT   720
#define BYTES_PER_PIXEL 4   /* RGB888 + 패딩 (32비트 정렬) */

/* Overlay 컨텍스트 */
typedef struct {
    uint32_t *buf;          /* Frame Buffer 포인터 */
    uint32_t  width;        /* 프레임 너비 */
    uint32_t  height;       /* 프레임 높이 */
    uint32_t  buf_size;     /* 버퍼 크기 (bytes) */
} overlay_ctx_t;


/* ============================================================
 * 2. 기본 픽셀 쓰기 함수
 * ============================================================ */

/**
 * overlay_init - Overlay 컨텍스트 초기화
 */
void overlay_init(overlay_ctx_t *ctx, uint32_t *frame_buf,
                  uint32_t width, uint32_t height)
{
    ctx->buf    = frame_buf;
    ctx->width  = width;
    ctx->height = height;
    ctx->buf_size = width * height * BYTES_PER_PIXEL;
}

/**
 * draw_pixel - 단일 픽셀 쓰기 (경계 검사 포함)
 * @x, @y: 픽셀 좌표 (0,0 = 좌상단)
 * @color: RGB888 색상 (상위 8비트 무시)
 */
static inline void draw_pixel(overlay_ctx_t *ctx,
                               int x, int y, uint32_t color)
{
    if (x < 0 || x >= (int)ctx->width)  return;
    if (y < 0 || y >= (int)ctx->height) return;
    ctx->buf[y * ctx->width + x] = color;
}

/**
 * draw_hline - 수평 선 그리기
 */
void draw_hline(overlay_ctx_t *ctx, int x0, int x1, int y, uint32_t color)
{
    if (x0 > x1) { int t = x0; x0 = x1; x1 = t; }
    for (int x = x0; x <= x1; x++) {
        draw_pixel(ctx, x, y, color);
    }
}

/**
 * draw_vline - 수직 선 그리기
 */
void draw_vline(overlay_ctx_t *ctx, int x, int y0, int y1, uint32_t color)
{
    if (y0 > y1) { int t = y0; y0 = y1; y1 = t; }
    for (int y = y0; y <= y1; y++) {
        draw_pixel(ctx, x, y, color);
    }
}

/**
 * draw_box - 사각형 외곽선 그리기
 * @thickness: 선 두께 (픽셀)
 */
void draw_box(overlay_ctx_t *ctx,
              int x0, int y0, int x1, int y1,
              int thickness, uint32_t color)
{
    for (int t = 0; t < thickness; t++) {
        draw_hline(ctx, x0+t, x1-t, y0+t, color);   /* 상단 */
        draw_hline(ctx, x0+t, x1-t, y1-t, color);   /* 하단 */
        draw_vline(ctx, x0+t, y0+t, y1-t, color);   /* 좌측 */
        draw_vline(ctx, x1-t, y0+t, y1-t, color);   /* 우측 */
    }
}

/**
 * draw_filled_box - 채워진 사각형
 */
void draw_filled_box(overlay_ctx_t *ctx,
                     int x0, int y0, int x1, int y1,
                     uint32_t color)
{
    for (int y = y0; y <= y1; y++) {
        draw_hline(ctx, x0, x1, y, color);
    }
}


/* ============================================================
 * 3. 비트맵 폰트 (5×7 픽셀, ASCII 0x30~0x3A: 숫자+콜론)
 * ============================================================ */

/* 5×7 폰트 데이터 (각 문자 = 5바이트, 각 바이트 = 7비트 높이)
 * 비트 7이 최상단 픽셀 */
static const uint8_t font5x7[11][5] = {
    /* '0' */ {0x3E, 0x51, 0x49, 0x45, 0x3E},
    /* '1' */ {0x00, 0x42, 0x7F, 0x40, 0x00},
    /* '2' */ {0x42, 0x61, 0x51, 0x49, 0x46},
    /* '3' */ {0x21, 0x41, 0x45, 0x4B, 0x31},
    /* '4' */ {0x18, 0x14, 0x12, 0x7F, 0x10},
    /* '5' */ {0x27, 0x45, 0x45, 0x45, 0x39},
    /* '6' */ {0x3C, 0x4A, 0x49, 0x49, 0x30},
    /* '7' */ {0x01, 0x71, 0x09, 0x05, 0x03},
    /* '8' */ {0x36, 0x49, 0x49, 0x49, 0x36},
    /* '9' */ {0x06, 0x49, 0x49, 0x29, 0x1E},
    /* ':' */ {0x00, 0x36, 0x36, 0x00, 0x00},
};

/**
 * draw_digit - 단일 숫자 문자 그리기 (0~9)
 * @scale: 문자 확대 배율 (1=원본, 2=2배, ...)
 */
void draw_digit(overlay_ctx_t *ctx, int x, int y,
                int digit, int scale, uint32_t fg, uint32_t bg)
{
    if (digit < 0 || digit > 9) return;

    const uint8_t *glyph = font5x7[digit];

    for (int col = 0; col < 5; col++) {
        uint8_t col_data = glyph[col];
        for (int row = 0; row < 7; row++) {
            uint32_t color = (col_data & (0x40 >> row)) ? fg : bg;
            /* scale 배율 적용 */
            for (int sy = 0; sy < scale; sy++) {
                for (int sx = 0; sx < scale; sx++) {
                    draw_pixel(ctx,
                               x + col * scale + sx,
                               y + row * scale + sy,
                               color);
                }
            }
        }
    }
}

/**
 * draw_number - 정수 숫자 문자열 그리기 (최대 5자리)
 * @num: 0 ~ 99999
 * @scale: 문자 확대 배율
 */
void draw_number(overlay_ctx_t *ctx, int x, int y,
                 int num, int scale, uint32_t fg, uint32_t bg)
{
    char buf[8];
    int len = 0;
    int char_w = (5 + 1) * scale;  /* 문자 너비 + 간격 */

    /* 숫자를 문자 배열로 변환 */
    if (num == 0) {
        buf[len++] = 0;
    } else {
        int tmp = num;
        while (tmp > 0 && len < 6) {
            buf[len++] = tmp % 10;
            tmp /= 10;
        }
        /* 역순 정렬 */
        for (int i = 0; i < len / 2; i++) {
            char t = buf[i]; buf[i] = buf[len-1-i]; buf[len-1-i] = t;
        }
    }

    /* 각 자리 그리기 */
    for (int i = 0; i < len; i++) {
        draw_digit(ctx, x + i * char_w, y, (int)buf[i], scale, fg, bg);
    }
}

/**
 * draw_label - "Class: N" 형식 레이블 그리기
 * 예: Class: 7 → ROI 박스 위에 표시
 */
void draw_class_label(overlay_ctx_t *ctx,
                      int x, int y,
                      int class_id,
                      int scale,
                      uint32_t fg, uint32_t bg)
{
    /* "Cls:" 텍스트 — 실제 구현에서는 전체 알파벳 폰트 필요
     * 교재에서는 숫자만 표시하는 단순화 버전 */
    draw_filled_box(ctx, x, y, x + 40*scale, y + 7*scale, bg);

    /* 클래스 번호 표시 */
    draw_digit(ctx, x, y, class_id % 10, scale, fg, bg);
}


/* ============================================================
 * 4. CNN 결과 Overlay 렌더링
 * ============================================================ */

/**
 * overlay_cnn_result - CNN 추론 결과를 화면에 표시
 *
 * @roi_x, @roi_y: ROI 좌상단 좌표 (원본 해상도 기준)
 * @roi_w, @roi_h: ROI 크기
 * @class_id:      분류 결과 (0~9)
 * @confidence:    신뢰도 (0~100, 백분율)
 */
void overlay_cnn_result(overlay_ctx_t *ctx,
                        int roi_x, int roi_y,
                        int roi_w, int roi_h,
                        int class_id,
                        int confidence)
{
    uint32_t box_color   = COLOR_GREEN;
    uint32_t label_bg    = COLOR_GREEN;
    uint32_t label_fg    = COLOR_BLACK;
    int scale = 2;

    /* ROI 박스 그리기 */
    draw_box(ctx, roi_x, roi_y, roi_x + roi_w, roi_y + roi_h,
             2, box_color);

    /* 클래스 번호 레이블 (박스 왼쪽 상단) */
    int label_y = (roi_y > 20) ? roi_y - 16 * scale : roi_y + 4;
    draw_filled_box(ctx,
                    roi_x, label_y,
                    roi_x + 8 * scale, label_y + 7 * scale,
                    label_bg);
    draw_digit(ctx, roi_x + scale, label_y, class_id % 10,
               scale, label_fg, label_bg);

    /* 신뢰도 표시 (우상단 고정 위치) */
    int conf_x = ctx->width - 80;
    int conf_y = 10;
    draw_filled_box(ctx, conf_x, conf_y,
                    conf_x + 70, conf_y + 16, COLOR_BLACK);
    draw_number(ctx, conf_x, conf_y,
                confidence, 2, COLOR_WHITE, COLOR_BLACK);
}

/**
 * overlay_flush_cache - Overlay 버퍼 Cache Flush
 * VDMA가 업데이트된 Overlay를 읽도록 강제
 */
void overlay_flush_cache(overlay_ctx_t *ctx)
{
    Xil_DCacheFlushRange((UINTPTR)ctx->buf, ctx->buf_size);
}

/**
 * overlay_clear - 특정 영역 클리어 (검정으로)
 */
void overlay_clear_region(overlay_ctx_t *ctx,
                           int x0, int y0, int x1, int y1)
{
    draw_filled_box(ctx, x0, y0, x1, y1, COLOR_BLACK);
}
