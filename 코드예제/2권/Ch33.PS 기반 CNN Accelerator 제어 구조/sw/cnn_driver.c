/**
 * cnn_driver.c
 * Chapter 33 — Bare-metal CNN Accelerator 드라이버
 *
 * ARM PS에서 AXI4-Lite를 통해 CNN 가속기를 제어하는
 * 완전한 Bare-metal 드라이버.
 *
 * 계층 구조:
 *   - 레지스터 접근 레이어 (저수준)
 *   - 제어 레이어 (중간 수준)
 *   - 추론 레이어 (고수준)
 *
 * 빌드: Xilinx Vitis / SDK + Zynq-7020 BSP
 */

#include "cnn_driver.h"
#include "xil_cache.h"
#include "xaxidma.h"
#include "xparameters.h"
#include "xil_printf.h"
#include "sleep.h"
#include <string.h>
#include <stdint.h>

/* =========================================================
 * 레지스터 맵 (Ch32와 동일)
 * ========================================================= */
#define CNN_BASE           0x43C00000U
#define REG_CTRL           0x00U
#define REG_INPUT_ADDR     0x04U
#define REG_WEIGHT_ADDR    0x08U
#define REG_OUTPUT_ADDR    0x0CU
#define REG_STATUS         0x10U
#define REG_SIZE           0x14U
#define REG_CONFIG         0x18U
/* 제어 비트 */
#define CTRL_START         (1U << 0)
#define CTRL_RESET         (1U << 1)
/* 상태 비트 */
#define STATUS_DONE        (1U << 0)
#define STATUS_BUSY        (1U << 1)
#define STATUS_ERROR       (1U << 2)
/* =========================================================
 * 내부 DDR 버퍼 (32바이트 정렬 필수)
 * ========================================================= */
#define CACHE_LINE  32U
#define MAX_INPUT   (28*28)   /* MNIST 최대 입력: 784 바이트 */
#define MAX_OUTPUT  (13*13*8) /* MaxPool 후 최대 출력 */
static uint8_t g_input_buf[MAX_INPUT]   __attribute__((aligned(CACHE_LINE)));
static uint8_t g_output_buf[MAX_OUTPUT] __attribute__((aligned(CACHE_LINE)));
/* 전역 DMA 인스턴스 (외부에서 초기화 후 포인터 전달) */
static XAxiDma *g_dma = NULL;
/* =========================================================
 * 레지스터 접근 레이어 (저수준)
 * ========================================================= */
static inline void cnn_reg_write(uint32_t offset, uint32_t val) {
    *(volatile uint32_t *)(CNN_BASE + offset) = val;
}
static inline uint32_t cnn_reg_read(uint32_t offset) {
    return *(volatile uint32_t *)(CNN_BASE + offset);
}
/* =========================================================
 * 제어 레이어 (중간 수준)
 * ========================================================= */
/**
 * cnn_accel_init() — 드라이버 초기화
 * @dma: XAxiDma 인스턴스 포인터 (이미 초기화된 상태)
 * 반환: 0(성공), -1(실패)
 */
int cnn_accel_init(XAxiDma *dma) {
    if (dma == NULL) {
        xil_printf("[CNN] ERROR: DMA instance is NULL\r\n");
        return -1;
    }
    g_dma = dma;
    /* 소프트 리셋으로 초기 상태 보장 */
    cnn_reg_write(REG_CTRL, CTRL_RESET);
    usleep(10); /* 리셋 안정화 대기 */
    cnn_reg_write(REG_CTRL, 0U);
    xil_printf("[CNN] Accelerator initialized (base=0x%08X)\r\n", CNN_BASE);
    return 0;
}
/**
 * cnn_accel_set_input() — 입력 Feature Map 주소 설정
 */
void cnn_accel_set_input(uint32_t phys_addr) {
    cnn_reg_write(REG_INPUT_ADDR, phys_addr);
}
/**
 * cnn_accel_set_weight() — Weight 주소 설정
 */
void cnn_accel_set_weight(uint32_t phys_addr) {
    cnn_reg_write(REG_WEIGHT_ADDR, phys_addr);
}
/**
 * cnn_accel_set_output() — 출력 Feature Map 주소 설정
 */
void cnn_accel_set_output(uint32_t phys_addr) {
    cnn_reg_write(REG_OUTPUT_ADDR, phys_addr);
}
/**
 * cnn_accel_set_size() — Feature Map 크기 설정
 * @h: 높이 (픽셀)
 * @w: 너비 (픽셀)
 */
void cnn_accel_set_size(uint8_t h, uint8_t w) {
    cnn_reg_write(REG_SIZE, ((uint32_t)h << 8) | (uint32_t)w);
}
/**
 * cnn_accel_set_config() — 필터/스트라이드/패딩 설정
 * @num_filters: 출력 필터 수 (1~8)
 * @stride: Stride (1 or 2)
 * @padding: 0=Valid, 1=Same
 */
void cnn_accel_set_config(uint8_t num_filters, uint8_t stride, uint8_t padding) {
    uint32_t cfg = ((uint32_t)(padding & 0x3) << 8)
                 | ((uint32_t)(stride  & 0xF) << 4)
                 | ((uint32_t)(num_filters & 0xF));
    cnn_reg_write(REG_CONFIG, cfg);
}
/**
 * cnn_accel_start() — CNN 가속기 추론 시작
 */
void cnn_accel_start(void) {
    cnn_reg_write(REG_CTRL, CTRL_START);
}
/**
 * cnn_accel_reset() — 소프트웨어 리셋
 */
void cnn_accel_reset(void) {
    cnn_reg_write(REG_CTRL, CTRL_RESET);
    usleep(10);
    cnn_reg_write(REG_CTRL, 0U);
    xil_printf("[CNN] Soft reset applied.\r\n");
}
/**
 * cnn_accel_wait_done() — 추론 완료 폴링 (타임아웃 포함)
 * @timeout_us: 최대 대기 시간 (마이크로초)
 * 반환: 0(완료), -1(타임아웃), -2(가속기 오류)
 */
int cnn_accel_wait_done(uint32_t timeout_us) {
    uint32_t elapsed = 0U;
    uint32_t status;
    while (1) {
        status = cnn_reg_read(REG_STATUS);
        /* 오류 확인 */
        if (status & STATUS_ERROR) {
            xil_printf("[CNN] ERROR detected, status=0x%08X\r\n", status);
            cnn_accel_reset();
            return -2;
        }
        /* 완료 확인 */
        if (status & STATUS_DONE) {
            return 0; /* 성공 */
        }
        /* 타임아웃 확인 */
        usleep(1U);
        elapsed++;
        if (elapsed >= timeout_us) {
            xil_printf("[CNN] TIMEOUT after %u us, status=0x%08X\r\n",
                       timeout_us, status);
            cnn_accel_reset();
            return -1;
        }
    }
}
/* =========================================================
 * 추론 레이어 (고수준)
 * ========================================================= */
/**
 * cnn_run_conv_layer() — Conv+ReLU+MaxPool 1회 실행
 *
 * 전체 흐름:
 *   1. 입력 데이터 복사 → g_input_buf
 *   2. Cache Flush (입력 버퍼)
 *   3. 레지스터 설정
 *   4. START
 *   5. DONE 폴링
 *   6. Cache Invalidate (출력 버퍼)
 *   7. 결과 복사
 *
 * @input: 입력 Feature Map (INT8)
 * @input_h, input_w: 입력 크기
 * @output: 출력 버퍼 (호출자 제공)
 * @output_size: 출력 버퍼 크기 (바이트)
 * @num_filters: 출력 채널 수
 * 반환: 0(성공), 음수(오류)
 */
int cnn_run_conv_layer(const uint8_t *input,
                       uint8_t input_h, uint8_t input_w,
                       uint8_t *output, uint32_t output_size,
                       uint8_t num_filters)
{
    int ret;
    uint32_t input_size = (uint32_t)input_h * input_w;
    /* [1] 입력 데이터 복사 */
    if (input_size > MAX_INPUT) {
        xil_printf("[CNN] Input too large: %u > %u\r\n", input_size, MAX_INPUT);
        return -3;
    }
    memcpy(g_input_buf, input, input_size);
    /* [2] Cache Flush: 캐시 → DDR 반영 */
    Xil_DCacheFlushRange((INTPTR)g_input_buf,
                         (input_size + CACHE_LINE - 1) & ~(CACHE_LINE - 1));
    /* [3] 레지스터 설정 */
    cnn_accel_set_input ((uint32_t)(uintptr_t)g_input_buf);
    cnn_accel_set_output((uint32_t)(uintptr_t)g_output_buf);
    cnn_accel_set_size  (input_h, input_w);
    cnn_accel_set_config(num_filters, 1U, 1U); /* stride=1, same padding */
    /* [4] 가속기 시작 */
    cnn_accel_start();
    /* [5] 완료 폴링 (최대 100 ms) */
    ret = cnn_accel_wait_done(100000U);
    if (ret != 0) return ret;
    /* [6] Cache Invalidate: 캐시 무효화 → DDR 최신 데이터 로드 */
    uint32_t out_aligned = (output_size + CACHE_LINE - 1) & ~(CACHE_LINE - 1);
    Xil_DCacheInvalidateRange((INTPTR)g_output_buf, out_aligned);
    /* [7] 결과 복사 */
    if (output_size > MAX_OUTPUT) output_size = MAX_OUTPUT;
    memcpy(output, g_output_buf, output_size);
    xil_printf("[CNN] Conv layer done: %ux%u -> filters=%u\r\n",
               input_h, input_w, num_filters);
    return 0;
}
