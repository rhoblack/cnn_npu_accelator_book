/**
 * frame_buffer_read.c
 * 3권 Ch10 — Frame Buffer에서 영상 데이터 읽기
 *
 * VDMA Frame Buffer(DDR)에서 픽셀을 읽고 UART로 Dump하는 기능 제공.
 * 빌드: Vitis Bare-metal BSP, xil_cache.h, xil_printf.h 필요
 */

#include <stdint.h>
#include "xil_cache.h"
#include "xil_printf.h"
#include "memory_map.h"   /* FRAME_BUFFER_0, FRAME_WIDTH 등 */

/* ─── 해상도·포맷 상수 ─── */
#ifndef FRAME_WIDTH
  #define FRAME_WIDTH          1280
#endif
#ifndef FRAME_HEIGHT
  #define FRAME_HEIGHT         720
#endif
#ifndef FRAME_BYTES_PER_PIX
  #define FRAME_BYTES_PER_PIX  3
#endif
#ifndef FRAME_STRIDE
  #define FRAME_STRIDE         3840   /* 1280 * 3 */
#endif

/* ─── 타입 정의 ─── */
typedef struct { uint8_t r; uint8_t g; uint8_t b; } rgb888_pixel_t;

/* ─── 내부 유틸 ─── */
static inline uint8_t *pixel_addr(uint32_t frame_base, int x, int y)
{
    return (uint8_t *)(frame_base
                       + (uint32_t)y * FRAME_STRIDE
                       + (uint32_t)x * FRAME_BYTES_PER_PIX);
}

/* ─── 공개 API ─── */

/**
 * invalidate_frame_cache - Frame Buffer 읽기 전 캐시 무효화
 * @buf_id: 버퍼 인덱스 (0/1/2)
 */
void invalidate_frame_cache(uint32_t buf_id)
{
    uint32_t base;
    switch (buf_id) {
    case 0: base = FRAME_BUFFER_0; break;
    case 1: base = FRAME_BUFFER_1; break;
    case 2: base = FRAME_BUFFER_2; break;
    default: return;
    }
    Xil_DCacheInvalidateRange(base,
        (uint32_t)FRAME_HEIGHT * FRAME_STRIDE);
}

/**
 * read_pixel - 단일 픽셀 읽기
 */
rgb888_pixel_t read_pixel(uint32_t frame_base, int x, int y)
{
    rgb888_pixel_t px;
    const uint8_t *addr = pixel_addr(frame_base, x, y);
    px.r = addr[0]; px.g = addr[1]; px.b = addr[2];
    return px;
}

/**
 * copy_roi - ROI 영역을 dst 버퍼로 복사 (row-major, RGB888)
 */
void copy_roi(uint32_t frame_base, uint8_t *dst,
              int roi_x, int roi_y, int roi_w, int roi_h)
{
    int row, col;
    for (row = 0; row < roi_h; row++) {
        const uint8_t *src_row = pixel_addr(frame_base, roi_x, roi_y + row);
        uint8_t       *dst_row = dst + row * roi_w * FRAME_BYTES_PER_PIX;
        for (col = 0; col < roi_w * FRAME_BYTES_PER_PIX; col++) {
            dst_row[col] = src_row[col];
        }
    }
}

/**
 * frame_dump_uart - ROI를 UART Raw Binary로 전송
 * 헤더: "FDUMP" + 너비(2B LE) + 높이(2B LE)
 * 푸터: 0xDE 0xAD 0xBE 0xEF
 */
void frame_dump_uart(uint32_t frame_base,
                     int roi_x, int roi_y, int roi_w, int roi_h)
{
    int row, col;
    uint8_t header[9] = {
        'F','D','U','M','P',
        (uint8_t)(roi_w & 0xFF), (uint8_t)(roi_w >> 8),
        (uint8_t)(roi_h & 0xFF), (uint8_t)(roi_h >> 8)
    };
    for (int i = 0; i < 9; i++) outbyte(header[i]);
    for (row = 0; row < roi_h; row++) {
        const uint8_t *src = pixel_addr(frame_base, roi_x, roi_y + row);
        for (col = 0; col < roi_w * FRAME_BYTES_PER_PIX; col++) {
            outbyte(src[col]);
        }
    }
    outbyte(0xDE); outbyte(0xAD); outbyte(0xBE); outbyte(0xEF);
}

/**
 * hex_dump_pixels - 소규모 픽셀 Hex ASCII 출력
 */
void hex_dump_pixels(uint32_t frame_base,
                     int x_start, int y_start,
                     int count_x, int count_y)
{
    int x, y;
    xil_printf("=== Frame Hex Dump (%d,%d) %dx%d ===\r\n",
               x_start, y_start, count_x, count_y);
    for (y = y_start; y < y_start + count_y; y++) {
        for (x = x_start; x < x_start + count_x; x++) {
            rgb888_pixel_t px = read_pixel(frame_base, x, y);
            xil_printf("[%3d,%3d] R=%3d G=%3d B=%3d  ", x, y,
                       px.r, px.g, px.b);
        }
        xil_printf("\r\n");
    }
}

/**
 * demo_frame_read - 동작 확인용 데모
 */
void demo_frame_read(void)
{
    invalidate_frame_cache(0);
    rgb888_pixel_t c = read_pixel(FRAME_BUFFER_0,
                                  FRAME_WIDTH / 2, FRAME_HEIGHT / 2);
    xil_printf("Center pixel: R=%d G=%d B=%d\r\n", c.r, c.g, c.b);
    /* 화면 중앙 32x32 ROI Dump */
    frame_dump_uart(FRAME_BUFFER_0,
                    FRAME_WIDTH/2  - 16,
                    FRAME_HEIGHT/2 - 16,
                    32, 32);
}
