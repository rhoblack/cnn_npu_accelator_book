/**
 * @file    axi_dma.c
 * @brief   AXI DMA MM2S/S2MM 드라이버 구현
 * @book    3권 임베디드 비전 CNN NPU 통합 프로젝트
 * @chapter Ch16. AXI DMA로 CNN 입력 전송
 */

#include "axi_dma.h"

/* ============================================================
 *  내부 매크로
 * ============================================================ */
#define DMA_REG(offset) \
    (*((volatile uint32_t*)((AXI_DMA_BASE) + (uint32_t)(offset))))

/* ============================================================
 *  MM2S 채널
 * ============================================================ */

int dma_mm2s_init(void)
{
    /* 소프트 리셋 */
    DMA_REG(MM2S_DMACR_OFFSET) = DMA_CTRL_RESET;

    uint32_t timeout = 10000U;
    while ((DMA_REG(MM2S_DMACR_OFFSET) & DMA_CTRL_RESET) && timeout--) {}
    if (timeout == 0U) {
        xil_printf("[DMA] MM2S reset timeout\r\n");
        return -1;
    }

    /* Run + IOC IRQ Enable */
    DMA_REG(MM2S_DMACR_OFFSET) = DMA_CTRL_RUN | DMA_CTRL_IOC_IRQEN;

    xil_printf("[DMA] MM2S init OK DMACR=0x%08X DMASR=0x%08X\r\n",
               DMA_REG(MM2S_DMACR_OFFSET), DMA_REG(MM2S_DMASR_OFFSET));
    return 0;
}

int dma_mm2s_start(uint32_t src_addr, uint32_t length)
{
    if ((src_addr & 0x3FU) != 0U) {
        xil_printf("[DMA] MM2S src not 64B aligned: 0x%08X\r\n", src_addr);
        return -1;
    }
    if (length == 0U || length > 0x00FFFFFFU) {
        xil_printf("[DMA] MM2S invalid length: %u\r\n", length);
        return -1;
    }

    /* Halted 상태면 Run 재설정 */
    if (DMA_REG(MM2S_DMASR_OFFSET) & DMA_STAT_HALTED) {
        DMA_REG(MM2S_DMACR_OFFSET) = DMA_CTRL_RUN | DMA_CTRL_IOC_IRQEN;
    }

    DMA_REG(MM2S_SA_OFFSET)     = src_addr;
    DMA_REG(MM2S_LENGTH_OFFSET) = length;   /* 쓰기 시 전송 시작 */

    return 0;
}

int dma_mm2s_wait(void)
{
    uint32_t elapsed = 0U;
    const uint32_t step = 10U;

    while (elapsed < DMA_POLL_TIMEOUT_US) {
        uint32_t sr = DMA_REG(MM2S_DMASR_OFFSET);

        if (sr & DMA_STAT_ERR_IRQ) {
            xil_printf("[DMA] MM2S ERROR DMASR=0x%08X\r\n", sr);
            return -2;
        }
        if (sr & DMA_STAT_IOC_IRQ) {
            /* 플래그 클리어 */
            DMA_REG(MM2S_DMASR_OFFSET) = DMA_STAT_IOC_IRQ;
            return 0;
        }

        for (volatile uint32_t i = 0; i < 1000U; i++) {}
        elapsed += step;
    }

    xil_printf("[DMA] MM2S TIMEOUT DMASR=0x%08X\r\n",
               DMA_REG(MM2S_DMASR_OFFSET));
    return -1;
}

/* ============================================================
 *  S2MM 채널
 * ============================================================ */

int dma_s2mm_init(void)
{
    DMA_REG(S2MM_DMACR_OFFSET) = DMA_CTRL_RESET;

    uint32_t timeout = 10000U;
    while ((DMA_REG(S2MM_DMACR_OFFSET) & DMA_CTRL_RESET) && timeout--) {}
    if (timeout == 0U) {
        xil_printf("[DMA] S2MM reset timeout\r\n");
        return -1;
    }

    DMA_REG(S2MM_DMACR_OFFSET) = DMA_CTRL_RUN | DMA_CTRL_IOC_IRQEN;

    xil_printf("[DMA] S2MM init OK DMACR=0x%08X DMASR=0x%08X\r\n",
               DMA_REG(S2MM_DMACR_OFFSET), DMA_REG(S2MM_DMASR_OFFSET));
    return 0;
}

int dma_s2mm_start(uint32_t dst_addr, uint32_t length)
{
    if ((dst_addr & 0x3FU) != 0U) {
        xil_printf("[DMA] S2MM dst not 64B aligned: 0x%08X\r\n", dst_addr);
        return -1;
    }
    if (length == 0U || length > 0x00FFFFFFU) {
        xil_printf("[DMA] S2MM invalid length: %u\r\n", length);
        return -1;
    }

    if (DMA_REG(S2MM_DMASR_OFFSET) & DMA_STAT_HALTED) {
        DMA_REG(S2MM_DMACR_OFFSET) = DMA_CTRL_RUN | DMA_CTRL_IOC_IRQEN;
    }

    DMA_REG(S2MM_DA_OFFSET)     = dst_addr;
    DMA_REG(S2MM_LENGTH_OFFSET) = length;   /* 쓰기 시 수신 대기 시작 */

    return 0;
}

int dma_s2mm_wait(void)
{
    uint32_t elapsed = 0U;
    const uint32_t step = 10U;

    while (elapsed < DMA_POLL_TIMEOUT_US) {
        uint32_t sr = DMA_REG(S2MM_DMASR_OFFSET);

        if (sr & DMA_STAT_ERR_IRQ) {
            xil_printf("[DMA] S2MM ERROR DMASR=0x%08X\r\n", sr);
            return -2;
        }
        if (sr & DMA_STAT_IOC_IRQ) {
            DMA_REG(S2MM_DMASR_OFFSET) = DMA_STAT_IOC_IRQ;
            return 0;
        }

        for (volatile uint32_t i = 0; i < 1000U; i++) {}
        elapsed += step;
    }

    xil_printf("[DMA] S2MM TIMEOUT DMASR=0x%08X\r\n",
               DMA_REG(S2MM_DMASR_OFFSET));
    return -1;
}

/* ============================================================
 *  통합 초기화
 * ============================================================ */

int dma_init(void)
{
    int ret;
    ret = dma_mm2s_init();
    if (ret != 0) return ret;
    ret = dma_s2mm_init();
    return ret;
}

/* ============================================================
 *  Cache 관리
 * ============================================================ */

void dma_cache_flush_before_tx(uint32_t buf_addr, uint32_t length)
{
    uint32_t flush_len = ((length + 63U) / 64U) * 64U;
    Xil_DCacheFlushRange((UINTPTR)buf_addr, flush_len);
}

void dma_cache_invalidate_after_rx(uint32_t buf_addr, uint32_t length)
{
    uint32_t inv_len = ((length + 63U) / 64U) * 64U;
    Xil_DCacheInvalidateRange((UINTPTR)buf_addr, inv_len);
}

/* ============================================================
 *  전체 전송 시퀀스
 * ============================================================ */

int dma_cnn_transfer(uint32_t src_addr, uint32_t dst_addr)
{
    int ret;

    /* 1. Input Buffer Cache Flush */
    dma_cache_flush_before_tx(src_addr, CNN_INPUT_ALIGNED);

    /* 2. S2MM 먼저 설정 (순서 중요!) */
    ret = dma_s2mm_start(dst_addr, CNN_OUTPUT_BUF_SIZE);
    if (ret != 0) return ret;

    /* 3. MM2S 전송 시작 */
    ret = dma_mm2s_start(src_addr, CNN_INPUT_BYTES);
    if (ret != 0) return ret;

    /* 4. MM2S 완료 대기 */
    ret = dma_mm2s_wait();
    if (ret != 0) {
        xil_printf("[DMA] CNN transfer MM2S fail: %d\r\n", ret);
        return ret;
    }

    /* 5. S2MM 완료 대기 */
    ret = dma_s2mm_wait();
    if (ret != 0) {
        xil_printf("[DMA] CNN transfer S2MM fail: %d\r\n", ret);
        return ret;
    }

    /* 6. Output Buffer Cache Invalidate */
    dma_cache_invalidate_after_rx(dst_addr, CNN_OUTPUT_BUF_SIZE);

    return 0;
}

/* ============================================================
 *  디버깅 유틸
 * ============================================================ */

void dma_dump_registers(void)
{
    xil_printf("=== AXI DMA Register Dump (base=0x%08X) ===\r\n", AXI_DMA_BASE);
    xil_printf("  MM2S_DMACR  [0x00] = 0x%08X\r\n", DMA_REG(MM2S_DMACR_OFFSET));
    xil_printf("  MM2S_DMASR  [0x04] = 0x%08X\r\n", DMA_REG(MM2S_DMASR_OFFSET));
    xil_printf("  MM2S_SA     [0x18] = 0x%08X\r\n", DMA_REG(MM2S_SA_OFFSET));
    xil_printf("  MM2S_LENGTH [0x28] = 0x%08X\r\n", DMA_REG(MM2S_LENGTH_OFFSET));
    xil_printf("  S2MM_DMACR  [0x30] = 0x%08X\r\n", DMA_REG(S2MM_DMACR_OFFSET));
    xil_printf("  S2MM_DMASR  [0x34] = 0x%08X\r\n", DMA_REG(S2MM_DMASR_OFFSET));
    xil_printf("  S2MM_DA     [0x48] = 0x%08X\r\n", DMA_REG(S2MM_DA_OFFSET));
    xil_printf("  S2MM_LENGTH [0x58] = 0x%08X\r\n", DMA_REG(S2MM_LENGTH_OFFSET));
    xil_printf("============================================\r\n");
}
