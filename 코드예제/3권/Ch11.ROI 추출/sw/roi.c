/**
 * roi.c
 * 3권 Ch11 — ROI 추출
 *
 * Frame Buffer에서 ROI를 추출하고 관리하는 기능 제공.
 * 빌드: Vitis Bare-metal BSP, frame_buffer_read.c(Ch10) 필요
 */

#include <stdint.h>
#include "xil_printf.h"
#include "xil_cache.h"
#include "memory_map.h"
#include "frame_buffer_read.h"  /* Ch10 픽셀 읽기 함수 */

/* ─── 상수 ─── */
#ifndef FRAME_WIDTH
  #define FRAME_WIDTH   1280
#endif
#ifndef FRAME_HEIGHT
  #define FRAME_HEIGHT  720
#endif
#define ROI_BUF_MAX_W   256
#define ROI_BUF_MAX_H   256

/* ─── 타입 ─── */
typedef struct {
    int x, y, width, height;
} roi_t;

typedef struct {
    uint8_t *data;
    int      width, height, stride, channels;
} image_tensor_t;

/* ─── 전역 버퍼 ─── */
static uint8_t       g_roi_buf[ROI_BUF_MAX_W * ROI_BUF_MAX_H * 3];
static image_tensor_t g_roi_tensor;
static roi_t          g_current_roi;
static int            g_roi_mode = 0;

/* ─── ROI 계산 ─── */

roi_t roi_center(int roi_w, int roi_h)
{
    roi_t r;
    r.x      = (FRAME_WIDTH  - roi_w) / 2;
    r.y      = (FRAME_HEIGHT - roi_h) / 2;
    r.width  = roi_w;
    r.height = roi_h;
    return r;
}

roi_t roi_clip(roi_t r)
{
    if (r.x < 0) { r.width  += r.x; r.x = 0; }
    if (r.y < 0) { r.height += r.y; r.y = 0; }
    if (r.x + r.width  > FRAME_WIDTH)  r.width  = FRAME_WIDTH  - r.x;
    if (r.y + r.height > FRAME_HEIGHT) r.height = FRAME_HEIGHT - r.y;
    if (r.width  <= 0) r.width  = 1;
    if (r.height <= 0) r.height = 1;
    return r;
}

roi_t roi_square_fit(roi_t base_roi)
{
    int sq = (base_roi.width < base_roi.height) ?
              base_roi.width : base_roi.height;
    roi_t r;
    r.x = base_roi.x + (base_roi.width  - sq) / 2;
    r.y = base_roi.y + (base_roi.height - sq) / 2;
    r.width = r.height = sq;
    return r;
}

/* ─── ROI 상태 관리 ─── */

void roi_set_center(int size)
{
    g_current_roi = roi_center(size, size);
    g_roi_mode = 0;
    xil_printf("[ROI] Center %dx%d at (%d,%d)\r\n",
               size, size, g_current_roi.x, g_current_roi.y);
}

void roi_set_custom(int x, int y, int w, int h)
{
    g_current_roi.x = x; g_current_roi.y = y;
    g_current_roi.width = w; g_current_roi.height = h;
    g_roi_mode = 1;
    xil_printf("[ROI] Custom (%d,%d) %dx%d\r\n", x, y, w, h);
}

roi_t roi_get_current(void) { return g_current_roi; }

/* ─── UART ROI 파서 ─── */

int roi_parse_uart(const char *line, roi_t *out_roi)
{
    roi_t r;
    if (sscanf(line, "ROI %d %d %d %d",
               &r.x, &r.y, &r.width, &r.height) == 4) {
        *out_roi = r;
        return 0;
    }
    return -1;
}

/* ─── 디버그 출력 ─── */

void roi_print(const roi_t *r, const char *label)
{
    xil_printf("[ROI] %s: (%d,%d) %dx%d end(%d,%d)\r\n",
               label, r->x, r->y, r->width, r->height,
               r->x + r->width - 1, r->y + r->height - 1);
}

void roi_dump_corners(uint32_t frame_base, const roi_t *r)
{
    rgb888_pixel_t tl = read_pixel(frame_base, r->x, r->y);
    rgb888_pixel_t tr = read_pixel(frame_base, r->x + r->width - 1, r->y);
    rgb888_pixel_t bl = read_pixel(frame_base, r->x, r->y + r->height - 1);
    rgb888_pixel_t br = read_pixel(frame_base,
                                   r->x + r->width  - 1,
                                   r->y + r->height - 1);
    xil_printf("[Corners] TL=(%d,%d,%d) TR=(%d,%d,%d)"
               " BL=(%d,%d,%d) BR=(%d,%d,%d)\r\n",
               tl.r,tl.g,tl.b, tr.r,tr.g,tr.b,
               bl.r,bl.g,bl.b, br.r,br.g,br.b);
}

/* ─── ROI 추출 ─── */

int roi_extract(uint32_t frame_base, const roi_t *r)
{
    if (r->width > ROI_BUF_MAX_W || r->height > ROI_BUF_MAX_H) {
        xil_printf("[ROI] ERROR: %dx%d > max %dx%d\r\n",
                   r->width, r->height, ROI_BUF_MAX_W, ROI_BUF_MAX_H);
        return -1;
    }
    copy_roi(frame_base, g_roi_buf, r->x, r->y, r->width, r->height);
    return r->width * r->height * 3;
}

void roi_to_tensor(const roi_t *r)
{
    g_roi_tensor.data     = g_roi_buf;
    g_roi_tensor.width    = r->width;
    g_roi_tensor.height   = r->height;
    g_roi_tensor.stride   = r->width * 3;
    g_roi_tensor.channels = 3;
}

uint8_t *roi_get_buf(void) { return g_roi_buf; }
const image_tensor_t *roi_get_tensor(void) { return &g_roi_tensor; }

/* ─── 전체 파이프라인 ─── */

int pipeline_extract_roi(uint32_t frame_base)
{
    roi_t r;
    int bytes;
    invalidate_frame_cache(0);
    r = roi_center(224, 224);
    r = roi_clip(r);
    bytes = roi_extract(frame_base, &r);
    if (bytes < 0) return -1;
    roi_to_tensor(&r);
    roi_print(&r, "Extracted");
    xil_printf("[ROI] %d bytes copied\r\n", bytes);
    return 0;
}
