/**
 * cnn_driver.h
 * Chapter 33 — Bare-metal CNN Accelerator 드라이버 헤더
 */
#ifndef CNN_DRIVER_H
#define CNN_DRIVER_H

#include <stdint.h>
#include "xaxidma.h"

/* 초기화 */
int  cnn_accel_init(XAxiDma *dma);

/* 레지스터 설정 */
void cnn_accel_set_input  (uint32_t phys_addr);
void cnn_accel_set_weight (uint32_t phys_addr);
void cnn_accel_set_output (uint32_t phys_addr);
void cnn_accel_set_size   (uint8_t h, uint8_t w);
void cnn_accel_set_config (uint8_t num_filters, uint8_t stride, uint8_t padding);

/* 제어 */
void cnn_accel_start(void);
void cnn_accel_reset(void);
int  cnn_accel_wait_done(uint32_t timeout_us);

/* 고수준 추론 */
int  cnn_run_conv_layer(const uint8_t *input,
                        uint8_t input_h, uint8_t input_w,
                        uint8_t *output, uint32_t output_size,
                        uint8_t num_filters);

#endif /* CNN_DRIVER_H */
