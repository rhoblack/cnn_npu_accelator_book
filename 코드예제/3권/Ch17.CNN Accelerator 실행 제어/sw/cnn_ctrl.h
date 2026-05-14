/**
 * @file    cnn_ctrl.h
 * @brief   CNN Accelerator AXI4-Lite 실행 제어 드라이버
 * @book    3권 임베디드 비전 CNN NPU 통합 프로젝트
 * @chapter Ch17. CNN Accelerator 실행 제어
 */

#ifndef CNN_CTRL_H
#define CNN_CTRL_H

#include <stdint.h>
#include "xil_cache.h"
#include "xil_printf.h"

/* ============================================================
 *  CNN Accelerator 기저 주소
 * ============================================================ */
#ifndef CNN_ACCEL_BASE
#define CNN_ACCEL_BASE       0x43C00000U
#endif

/* ============================================================
 *  레지스터 오프셋
 * ============================================================ */
#define CNN_REG_CTRL         0x00U
#define CNN_REG_STATUS       0x04U
#define CNN_REG_INPUT_ADDR   0x08U
#define CNN_REG_WEIGHT_ADDR  0x0CU
#define CNN_REG_OUTPUT_ADDR  0x10U
#define CNN_REG_IMG_SIZE     0x14U
#define CNN_REG_CONFIG       0x18U
#define CNN_REG_DONE_CYCLES  0x1CU

/* ============================================================
 *  비트 정의
 * ============================================================ */
#define CNN_CTRL_START       (1U << 0)
#define CNN_CTRL_RESET       (1U << 1)
#define CNN_STAT_BUSY        (1U << 0)
#define CNN_STAT_DONE        (1U << 1)
#define CNN_STAT_ERR_MASK    (3U << 2)

/* ============================================================
 *  메모리 주소 상수 (memory_map.h 기준)
 * ============================================================ */
#ifndef DDR_CNN_WEIGHT_BASE
#define DDR_CNN_WEIGHT_BASE  0x21000000U
#endif
#ifndef DDR_CNN_OUTPUT_BASE
#define DDR_CNN_OUTPUT_BASE  0x22000000U
#endif
#ifndef CNN_OUTPUT_BUF_SIZE
#define CNN_OUTPUT_BUF_SIZE  64U
#endif
#ifndef CNN_INPUT_H
#define CNN_INPUT_H          28U
#endif
#ifndef CNN_INPUT_W
#define CNN_INPUT_W          28U
#endif

/* ============================================================
 *  타임아웃
 * ============================================================ */
#define CNN_EXEC_TIMEOUT_MS  500U

/* ============================================================
 *  공개 API
 * ============================================================ */

/** AXI4-Lite 레지스터 읽기 */
uint32_t cnn_reg_read(uint32_t offset);

/** AXI4-Lite 레지스터 쓰기 */
void cnn_reg_write(uint32_t offset, uint32_t value);

/** Weight를 DDR Weight Buffer에 로드 */
void cnn_load_weights(const int8_t *weights, uint32_t size);

/** CNN Accelerator 설정 및 Start */
void cnn_start(uint32_t input_addr, uint32_t output_addr);

/** Done 대기 (Polling with Timeout) */
int cnn_wait_done(void);

/** 소프트 리셋 */
void cnn_reset(void);

/** 레지스터 덤프 (디버깅) */
void cnn_dump_registers(void);

/** DMA + CNN 추론 전체 시퀀스 */
int cnn_run_inference(uint32_t input_addr, uint32_t output_addr);

#endif /* CNN_CTRL_H */
