/**
 * resize.c
 * 3권 Ch13 — Resize / Downsampling
 *
 * Grayscale INT8 이미지 리사이즈 함수 모음
 * - Nearest Neighbor (범용)
 * - 정수 배율 다운샘플 (최적화)
 * - Block Average (앨리어싱 감소)
 * - 3단계 파이프라인 (224→28)
 */

#include <stdint.h>
#include "xil_printf.h"

/* ─── 중간 버퍼 ─── */
static int8_t g_resize_tmp1[112 * 112];
static int8_t g_resize_tmp2[56 * 56];
static int8_t g_resize_out[28 * 28];

/* ─── Nearest Neighbor (범용) ─── */

/**
 * nearest_neighbor_resize
 * Q8.8 고정소수점 배율 사용, 비정수 배율도 지원
 */
void nearest_neighbor_resize(const int8_t *src,
                             int src_w, int src_h,
                             int8_t *dst,
                             int dst_w, int dst_h)
{
    int dx, dy;
    uint32_t x_ratio = ((uint32_t)src_w << 8) / (uint32_t)dst_w;
    uint32_t y_ratio = ((uint32_t)src_h << 8) / (uint32_t)dst_h;
    for (dy = 0; dy < dst_h; dy++) {
        int sy = (int)(((uint32_t)dy * y_ratio) >> 8);
        if (sy >= src_h) sy = src_h - 1;
        for (dx = 0; dx < dst_w; dx++) {
            int sx = (int)(((uint32_t)dx * x_ratio) >> 8);
            if (sx >= src_w) sx = src_w - 1;
            dst[dy * dst_w + dx] = src[sy * src_w + sx];
        }
    }
}

/* ─── 정수 배율 다운샘플 ─── */

void downsample_integer(const int8_t *src,
                        int src_w, int src_h,
                        int8_t *dst,
                        int dst_w, int dst_h,
                        int step)
{
    int dx, dy;
    for (dy = 0; dy < dst_h; dy++) {
        for (dx = 0; dx < dst_w; dx++) {
            dst[dy * dst_w + dx] =
                src[(dy * step) * src_w + (dx * step)];
        }
    }
}

/* ─── 224→28 전용 (step=8) ─── */

void pixel_skip_8x(const int8_t *src, int8_t *dst)
{
    int dx, dy;
    for (dy = 0; dy < 28; dy++) {
        for (dx = 0; dx < 28; dx++) {
            dst[dy * 28 + dx] = src[(dy * 8) * 224 + (dx * 8)];
        }
    }
}

/* ─── Block Average (8×8 블록) ─── */

void block_average_resize(const int8_t *src, int8_t *dst)
{
    int dx, dy, bx, by;
    for (dy = 0; dy < 28; dy++) {
        for (dx = 0; dx < 28; dx++) {
            int32_t sum = 0;
            for (by = 0; by < 8; by++) {
                for (bx = 0; bx < 8; bx++) {
                    sum += (int32_t)(uint8_t)
                           src[(dy*8 + by) * 224 + (dx*8 + bx)];
                }
            }
            dst[dy * 28 + dx] = (int8_t)(sum >> 6); /* / 64 */
        }
    }
}

/* ─── 3단계 파이프라인 224→112→56→28 ─── */

void resize_224_to_28_staged(const int8_t *src, int8_t *dst)
{
    downsample_integer(src, 224, 224, g_resize_tmp1, 112, 112, 2);
    downsample_integer(g_resize_tmp1, 112, 112, g_resize_tmp2, 56, 56, 2);
    downsample_integer(g_resize_tmp2, 56, 56, dst, 28, 28, 2);
}

/* ─── 결과 접근자 ─── */

int8_t *resize_get_out(void) { return g_resize_out; }

/* ─── 전체 파이프라인 통합 ─── */

/**
 * pipeline_resize_224_to_28
 * 224×224 INT8 Gray → 28×28 INT8 Gray
 * @src: grayscale.c의 g_gray_buf (224×224)
 * @return: 0(성공)
 */
int pipeline_resize_224_to_28(const int8_t *src)
{
    resize_224_to_28_staged(src, g_resize_out);
    xil_printf("[RESIZE] 224x224 → 28x28 완료\r\n");
    return 0;
}
