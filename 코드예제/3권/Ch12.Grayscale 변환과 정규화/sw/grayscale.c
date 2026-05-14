/**
 * grayscale.c
 * 3권 Ch12 — Grayscale 변환과 정규화
 *
 * RGB888 ROI 버퍼를 INT8 Grayscale로 변환한다.
 * BT.601 정수 근사: gray = (77R + 150G + 29B) >> 8
 * 정규화: norm = gray >> 1  (0~127, [0,1.0] 근사)
 */

#include <stdint.h>
#include "xil_printf.h"

#define GRAY_BUF_MAX_W  256
#define GRAY_BUF_MAX_H  256

static int8_t g_gray_buf[GRAY_BUF_MAX_W * GRAY_BUF_MAX_H];

/* ─── 변환 함수 ─── */

/**
 * grayscale_normalize_bt601
 * @src    입력 RGB888 (H × W × 3 bytes)
 * @dst    출력 INT8 Gray (H × W × 1 bytes), 범위 0~127
 * @width  너비
 * @height 높이
 */
void grayscale_normalize_bt601(const uint8_t *src, int8_t *dst,
                               int width, int height)
{
    int i, total = width * height;
    for (i = 0; i < total; i++) {
        uint32_t r = src[i*3 + 0];
        uint32_t g = src[i*3 + 1];
        uint32_t b = src[i*3 + 2];
        uint32_t gray = (77u * r + 150u * g + 29u * b) >> 8;
        dst[i] = (int8_t)(gray >> 1);  /* 0~127 */
    }
}

/**
 * contrast_stretch - 대비 스트레칭 (단일 픽셀)
 */
uint8_t contrast_stretch(uint8_t val,
                          uint8_t min_val, uint8_t max_val)
{
    if (max_val == min_val) return 128;
    if (val <= min_val)     return 0;
    if (val >= max_val)     return 255;
    return (uint8_t)(((uint32_t)(val - min_val) * 255u)
                     / (max_val - min_val));
}

/**
 * convert_roi_to_gray_input
 * ROI RGB888 버퍼를 INT8 Gray로 변환해 g_gray_buf에 저장
 */
int convert_roi_to_gray_input(const uint8_t *roi_data,
                               int width, int height)
{
    if (width > GRAY_BUF_MAX_W || height > GRAY_BUF_MAX_H) {
        xil_printf("[GRAY] ERROR: %dx%d > max %dx%d\r\n",
                   width, height, GRAY_BUF_MAX_W, GRAY_BUF_MAX_H);
        return -1;
    }
    grayscale_normalize_bt601(roi_data, g_gray_buf, width, height);
    xil_printf("[GRAY] %dx%d → INT8 변환 완료\r\n", width, height);
    return width * height;
}

int8_t *gray_get_buf(void) { return g_gray_buf; }

/* ─── 디버그 ─── */

void gray_dump_uart(const int8_t *buf, int width, int height)
{
    int i;
    uint8_t header[9] = {
        'G','D','U','M','P',
        (uint8_t)(width  & 0xFF), (uint8_t)(width  >> 8),
        (uint8_t)(height & 0xFF), (uint8_t)(height >> 8)
    };
    for (i = 0; i < 9; i++) outbyte(header[i]);
    for (i = 0; i < width * height; i++) outbyte((uint8_t)buf[i]);
    outbyte(0xDE); outbyte(0xAD); outbyte(0xBE); outbyte(0xEF);
    xil_printf("[GRAY] Dump %d bytes\r\n", width * height);
}

void gray_print_stats(const int8_t *buf, int width, int height)
{
    int i, total = width * height;
    int32_t sum = 0;
    int8_t  mn = 127, mx = -128;
    for (i = 0; i < total; i++) {
        if (buf[i] < mn) mn = buf[i];
        if (buf[i] > mx) mx = buf[i];
        sum += buf[i];
    }
    xil_printf("[GRAY] Stats: min=%d max=%d mean=%d\r\n",
               (int)mn, (int)mx, (int)(sum / total));
}
