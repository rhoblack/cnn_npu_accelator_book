/**
 * cnn_input_gen.c
 * 3권 Ch14 — INT8 Quantization + CNN Input Buffer 생성
 *
 * Frame Buffer → ROI → Gray → Resize → Quantize → DDR CNN Input
 * Ch10~Ch14 전체 파이프라인 통합 최상위 함수 제공
 */

#include <stdint.h>
#include "xil_printf.h"
#include "xil_cache.h"
#include "memory_map.h"

/* ─── Saturation Quantization ─── */

static inline int8_t quantize_sat(int32_t val)
{
    if (val >  127) return  127;
    if (val < -128) return (int8_t)-128;
    return (int8_t)val;
}

/* Asymmetric 버전 (Zero Point 적용) */
static inline int8_t quantize_asymmetric(uint8_t gray,
                                         uint16_t scale_inv_fp8,
                                         int16_t  zero_point)
{
    int32_t q = ((int32_t)gray * scale_inv_fp8 + 128) >> 8;
    q += zero_point;
    return quantize_sat(q);
}

/* ─── CNN Input 버퍼 (스택 할당 사용 시 784 bytes) ─── */
static int8_t g_cnn_input[28 * 28];

/* ─── 전체 파이프라인 ─── */

/**
 * generate_cnn_input_buffer
 * Frame Buffer → 28×28 INT8 CNN Input
 * Ch10~Ch14 모든 단계 통합
 *
 * @frame_base: Frame Buffer DDR 주소
 * @return: 0(성공), -1(실패)
 */
int generate_cnn_input_buffer(uint32_t frame_base)
{
    int ret;

    /* Ch10: 캐시 무효화 */
    invalidate_frame_cache(0);

    /* Ch11: ROI 추출 224×224 */
    {
        roi_t roi = roi_center(224, 224);
        roi = roi_clip(roi);
        ret = roi_extract(frame_base, &roi);
        if (ret < 0) return -1;
    }

    /* Ch12: Grayscale + 정규화 */
    {
        const image_tensor_t *t = roi_get_tensor();
        ret = convert_roi_to_gray_input(t->data, t->width, t->height);
        if (ret < 0) return -1;
    }

    /* Ch13: Resize 224→28 */
    pipeline_resize_224_to_28(gray_get_buf());

    /* Ch14: 최종 Quantization + Saturation */
    {
        const int8_t *resized = resize_get_out();
        int i;
        for (i = 0; i < 784; i++) {
            g_cnn_input[i] = quantize_sat((int32_t)resized[i]);
        }
    }

    xil_printf("[CNN_INPUT] 생성 완료 (28x28=784 bytes)\r\n");
    return 0;
}

/**
 * store_cnn_input_to_ddr - DDR CNN Input Buffer에 저장 후 캐시 Flush
 */
void store_cnn_input_to_ddr(void)
{
    volatile int8_t *dst = (volatile int8_t *)CNN_INPUT_BASE;
    int i;
    for (i = 0; i < 784; i++) dst[i] = g_cnn_input[i];
    Xil_DCacheFlushRange(CNN_INPUT_BASE, 784);
    xil_printf("[CNN_INPUT] DDR 0x%08X 저장 + Flush 완료\r\n",
               (unsigned int)CNN_INPUT_BASE);
}

int8_t *cnn_input_get_buf(void) { return g_cnn_input; }

/* ─── 디버그 ─── */

void cnn_input_dump_uart(void)
{
    const int8_t *buf = g_cnn_input;
    int i;
    outbyte('C'); outbyte('I'); outbyte('N'); outbyte('N');
    outbyte(0x1C); outbyte(0x00);  /* 너비=28 */
    outbyte(0x1C); outbyte(0x00);  /* 높이=28 */
    for (i = 0; i < 784; i++) outbyte((uint8_t)buf[i]);
    outbyte(0xDE); outbyte(0xAD); outbyte(0xBE); outbyte(0xEF);
    xil_printf("[CNN_INPUT] UART Dump 완료\r\n");
}

void cnn_input_stats_uart(void)
{
    const int8_t *buf = g_cnn_input;
    int i, nonzero = 0;
    int32_t sum = 0;
    int8_t mn = 127, mx = -128;
    for (i = 0; i < 784; i++) {
        if (buf[i] > mx) mx = buf[i];
        if (buf[i] < mn) mn = buf[i];
        sum += buf[i];
        if (buf[i] != 0) nonzero++;
    }
    xil_printf("[CNN_INPUT] min=%d max=%d mean=%d nonzero=%d/784\r\n",
               (int)mn, (int)mx, (int)(sum/784), nonzero);
}
