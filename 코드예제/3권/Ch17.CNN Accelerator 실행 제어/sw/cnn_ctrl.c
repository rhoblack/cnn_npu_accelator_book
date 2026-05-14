/**
 * @file    cnn_ctrl.c
 * @brief   CNN Accelerator AXI4-Lite 실행 제어 구현
 * @book    3권 임베디드 비전 CNN NPU 통합 프로젝트
 * @chapter Ch17. CNN Accelerator 실행 제어
 */

#include "cnn_ctrl.h"
#include "axi_dma.h"   /* dma_cnn_transfer, dma_cache_invalidate_after_rx */
#include <string.h>

/* ============================================================
 *  내부 매크로
 * ============================================================ */
#define CNN_REG(off) \
    (*((volatile uint32_t*)((CNN_ACCEL_BASE) + (uint32_t)(off))))

/* ============================================================
 *  레지스터 접근
 * ============================================================ */

uint32_t cnn_reg_read(uint32_t offset)
{
    return CNN_REG(offset);
}

void cnn_reg_write(uint32_t offset, uint32_t value)
{
    CNN_REG(offset) = value;
}

/* ============================================================
 *  Weight 로드
 * ============================================================ */

void cnn_load_weights(const int8_t *weights, uint32_t size)
{
    int8_t *dst = (int8_t*)DDR_CNN_WEIGHT_BASE;
    memcpy(dst, weights, size);
    /* Cache Flush — CNN이 Weight를 읽기 전에 DDR에 반영 */
    Xil_DCacheFlushRange((UINTPTR)DDR_CNN_WEIGHT_BASE,
                         ((size + 63U) / 64U) * 64U);
    xil_printf("[CNN] weights loaded: %u B @ 0x%08X\r\n",
               size, DDR_CNN_WEIGHT_BASE);
}

/* ============================================================
 *  설정 헬퍼
 * ============================================================ */

static void cnn_set_input_addr(uint32_t addr)
{
    cnn_reg_write(CNN_REG_INPUT_ADDR, addr);
}

static void cnn_set_weight_addr_reg(uint32_t addr)
{
    cnn_reg_write(CNN_REG_WEIGHT_ADDR, addr);
}

static void cnn_set_output_addr(uint32_t addr)
{
    cnn_reg_write(CNN_REG_OUTPUT_ADDR, addr);
}

static void cnn_set_image_size(uint8_t h, uint8_t w)
{
    cnn_reg_write(CNN_REG_IMG_SIZE,
                  ((uint32_t)h << 8) | (uint32_t)w);
}

static void cnn_set_config(uint8_t in_ch, uint8_t filters)
{
    cnn_reg_write(CNN_REG_CONFIG,
                  ((uint32_t)filters << 4) | (uint32_t)(in_ch & 0x0FU));
}

/* ============================================================
 *  실행 제어
 * ============================================================ */

void cnn_start(uint32_t input_addr, uint32_t output_addr)
{
    cnn_set_input_addr(input_addr);
    cnn_set_weight_addr_reg(DDR_CNN_WEIGHT_BASE);
    cnn_set_output_addr(output_addr);
    cnn_set_image_size((uint8_t)CNN_INPUT_H, (uint8_t)CNN_INPUT_W);
    cnn_set_config(1U, 8U);

    /* 메모리 배리어: 모든 레지스터 쓰기 완료 보장 */
    __asm volatile("dsb" ::: "memory");

    /* Start 비트 Set */
    cnn_reg_write(CNN_REG_CTRL, CNN_CTRL_START);
}

int cnn_wait_done(void)
{
    uint32_t elapsed_ms = 0U;

    while (elapsed_ms < CNN_EXEC_TIMEOUT_MS) {
        uint32_t status = cnn_reg_read(CNN_REG_STATUS);

        /* 오류 확인 */
        if (status & CNN_STAT_ERR_MASK) {
            xil_printf("[CNN] ERROR STATUS=0x%08X\r\n", status);
            return -2;
        }

        /* 완료 확인 */
        if (status & CNN_STAT_DONE) {
            uint32_t cyc = cnn_reg_read(CNN_REG_DONE_CYCLES);
            xil_printf("[CNN] Done: %u cycles (%.1f us @100MHz)\r\n",
                       cyc, (float)cyc / 100.0f);
            return 0;
        }

        /* ~1 ms 지연 */
        for (volatile uint32_t i = 0U; i < 100000U; i++) {}
        elapsed_ms++;
    }

    xil_printf("[CNN] TIMEOUT STATUS=0x%08X\r\n",
               cnn_reg_read(CNN_REG_STATUS));
    return -1;
}

void cnn_reset(void)
{
    cnn_reg_write(CNN_REG_CTRL, CNN_CTRL_RESET);
    for (volatile int i = 0; i < 100; i++) {}
    cnn_reg_write(CNN_REG_CTRL, 0x00U);
    xil_printf("[CNN] reset. STATUS=0x%08X\r\n",
               cnn_reg_read(CNN_REG_STATUS));
}

void cnn_dump_registers(void)
{
    xil_printf("=== CNN Accelerator Registers (base=0x%08X) ===\r\n",
               CNN_ACCEL_BASE);
    xil_printf("  CTRL        [0x00] = 0x%08X\r\n", CNN_REG(0x00U));
    xil_printf("  STATUS      [0x04] = 0x%08X\r\n", CNN_REG(0x04U));
    xil_printf("  INPUT_ADDR  [0x08] = 0x%08X\r\n", CNN_REG(0x08U));
    xil_printf("  WEIGHT_ADDR [0x0C] = 0x%08X\r\n", CNN_REG(0x0CU));
    xil_printf("  OUTPUT_ADDR [0x10] = 0x%08X\r\n", CNN_REG(0x10U));
    xil_printf("  IMG_SIZE    [0x14] = 0x%08X\r\n", CNN_REG(0x14U));
    xil_printf("  CONFIG      [0x18] = 0x%08X\r\n", CNN_REG(0x18U));
    xil_printf("  DONE_CYCLES [0x1C] = 0x%08X\r\n", CNN_REG(0x1CU));
    xil_printf("================================================\r\n");
}

/* ============================================================
 *  전체 추론 시퀀스
 * ============================================================ */

int cnn_run_inference(uint32_t input_addr, uint32_t output_addr)
{
    int ret;

    /* 1. DMA 전송 (Cache Flush 포함) */
    ret = dma_cnn_transfer(input_addr, output_addr);
    if (ret != 0) {
        xil_printf("[CNN] DMA failed: %d\r\n", ret);
        return ret;
    }

    /* 2. CNN 설정 및 Start */
    cnn_start(input_addr, output_addr);

    /* 3. Done 대기 */
    ret = cnn_wait_done();
    if (ret != 0) {
        xil_printf("[CNN] inference failed: %d\r\n", ret);
        cnn_reset();
        return ret;
    }

    /* 4. Output Buffer Cache Invalidate (추가 보험) */
    dma_cache_invalidate_after_rx(output_addr, CNN_OUTPUT_BUF_SIZE);

    return 0;
}
