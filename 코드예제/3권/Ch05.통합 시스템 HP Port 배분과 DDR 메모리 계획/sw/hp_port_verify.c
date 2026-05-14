/**
 * hp_port_verify.c
 * 3권 Ch05 — HP Port 배분 및 DDR 버퍼 유효성 검증
 *
 * 동작:
 *   1. 각 DMA 버퍼에 테스트 패턴을 쓰고 읽어 메모리 접근 가능 여부 확인
 *   2. Cache Flush/Invalidate를 적용한 올바른 DMA 버퍼 관리 데모
 *   3. UART로 결과 보고
 *
 * 빌드 환경: Xilinx Vitis 2022.1, Zybo Z7-20, Bare-metal BSP
 * 의존성: xil_cache.h, xil_io.h, xuartps.h, memory_map.h
 */

#include "memory_map.h"
#include "xil_cache.h"
#include "xil_io.h"
#include "xil_printf.h"
#include <string.h>

/* ============================================================
 * 테스트 결과 구조체
 * ============================================================ */
typedef struct {
    const char* name;
    uint32_t    base_addr;
    uint32_t    size;
    int         pass;
    uint32_t    error_addr;   /* 오류 발생 주소 (pass=0 시) */
} BufferTestResult;

/* ============================================================
 * 내부 함수 선언
 * ============================================================ */
static int  test_buffer_rw(uint32_t base, uint32_t size, const char* name);
static int  test_cache_coherency(void);
static void print_memory_map(void);
static void print_test_results(BufferTestResult* results, int count);

/* ============================================================
 * 메인 함수
 * ============================================================ */
int main(void) {
    xil_printf("\r\n");
    xil_printf("========================================\r\n");
    xil_printf("  3권 Ch05 — HP Port & DDR Buffer 검증\r\n");
    xil_printf("========================================\r\n");

    /* 메모리 맵 출력 */
    print_memory_map();

    /* 버퍼 읽기/쓰기 테스트 */
    xil_printf("\r\n[1] DDR 버퍼 Read/Write 테스트\r\n");
    xil_printf("----------------------------------------\r\n");

    BufferTestResult results[] = {
        { "VDMA Frame0",    VDMA_FRAME0_BASE,  0x1000, 0, 0 },
        { "VDMA Frame1",    VDMA_FRAME1_BASE,  0x1000, 0, 0 },
        { "VDMA Frame2",    VDMA_FRAME2_BASE,  0x1000, 0, 0 },
        { "CNN Input",      CNN_INPUT_BASE,    CNN_INPUT_SIZE, 0, 0 },
        { "CNN Weight",     CNN_WEIGHT_BASE,   0x1000, 0, 0 },
        { "CNN Output",     CNN_OUTPUT_BASE,   0x1000, 0, 0 },
        { "Overlay Buffer", OVERLAY_BASE,      0x1000, 0, 0 },
    };
    int n = sizeof(results) / sizeof(results[0]);

    for (int i = 0; i < n; i++) {
        results[i].pass = test_buffer_rw(
            results[i].base_addr,
            results[i].size,
            results[i].name
        );
    }

    /* Cache 일관성 테스트 */
    xil_printf("\r\n[2] Cache 일관성 테스트 (CNN Input Buffer)\r\n");
    xil_printf("----------------------------------------\r\n");
    int cache_pass = test_cache_coherency();
    xil_printf("  Cache 일관성 테스트: %s\r\n",
               cache_pass ? "PASS" : "FAIL");

    /* 종합 결과 */
    print_test_results(results, n);

    xil_printf("\r\n[완료] HP Port 배분 검증 종료\r\n");
    return 0;
}

/* ============================================================
 * 버퍼 읽기/쓰기 테스트
 * 패턴: 주소 기반 체크섬 (addr XOR 0xA5A5A5A5)
 * ============================================================ */
static int test_buffer_rw(uint32_t base, uint32_t size, const char* name) {
    volatile uint32_t* ptr;
    uint32_t word_count = size / 4;
    uint32_t expected, actual;

    /* 쓰기 */
    ptr = (volatile uint32_t*)base;
    for (uint32_t i = 0; i < word_count; i++) {
        ptr[i] = (base + i * 4) ^ 0xA5A5A5A5UL;
    }

    /* Cache Flush: 캐시→DDR 동기화 */
    Xil_DCacheFlushRange(base, size);

    /* Cache Invalidate: DDR→캐시 재로드 강제 */
    Xil_DCacheInvalidateRange(base, size);

    /* 읽기 및 비교 */
    for (uint32_t i = 0; i < word_count; i++) {
        expected = (base + i * 4) ^ 0xA5A5A5A5UL;
        actual   = ptr[i];
        if (actual != expected) {
            xil_printf("  [FAIL] %s @ 0x%08X: expect=0x%08X got=0x%08X\r\n",
                       name, base + i * 4, expected, actual);
            return 0;
        }
    }

    xil_printf("  [PASS] %-20s base=0x%08X size=%u bytes\r\n",
               name, base, size);
    return 1;
}

/* ============================================================
 * Cache 일관성 테스트
 * 시나리오: PS가 버퍼에 값을 쓴 후 Flush 없이 읽으면
 *           캐시에서 읽히므로 DDR 값과 일치할 수 있다.
 *           Flush 후 Direct DDR 확인을 시뮬레이션한다.
 * ============================================================ */
static int test_cache_coherency(void) {
    volatile uint8_t* cnn_in = (volatile uint8_t*)CNN_INPUT_BASE;
    uint8_t test_val = 0x42;
    int pass = 1;

    /* 단계 1: PS가 CNN Input Buffer에 데이터 씀 */
    xil_printf("  단계1: CNN Input Buffer에 0x%02X 기록\r\n", test_val);
    for (int i = 0; i < 784; i++) {
        cnn_in[i] = test_val + (uint8_t)i;
    }

    /* 단계 2: Cache Flush (PS→DDR 동기화) */
    xil_printf("  단계2: Xil_DCacheFlushRange 호출 (784 bytes)\r\n");
    Xil_DCacheFlushRange(CNN_INPUT_BASE, CNN_INPUT_BYTES);

    /* 단계 3: Cache Invalidate (DDR→캐시 재로드) */
    xil_printf("  단계3: Xil_DCacheInvalidateRange 호출\r\n");
    Xil_DCacheInvalidateRange(CNN_INPUT_BASE, CNN_INPUT_BYTES);

    /* 단계 4: 읽기 검증 */
    xil_printf("  단계4: 읽기 검증\r\n");
    for (int i = 0; i < 784; i++) {
        uint8_t expected = test_val + (uint8_t)i;
        if (cnn_in[i] != expected) {
            xil_printf("  [FAIL] CNN_IN[%d]: expect=0x%02X got=0x%02X\r\n",
                       i, expected, cnn_in[i]);
            pass = 0;
            break;
        }
    }
    if (pass) {
        xil_printf("  [PASS] 784 bytes 데이터 일관성 확인\r\n");
    }
    return pass;
}

/* ============================================================
 * 메모리 맵 출력
 * ============================================================ */
static void print_memory_map(void) {
    xil_printf("\r\n[메모리 맵 요약]\r\n");
    xil_printf("----------------------------------------\r\n");
    xil_printf("  %-24s 0x%08X ~ 0x%08X (%u KB)\r\n",
               "VDMA Frame Buffer",
               VDMA_FRAME_BASE,
               (uint32_t)(VDMA_FRAME_BASE + VDMA_FRAME_SIZE - 1),
               (uint32_t)(VDMA_FRAME_SIZE / 1024));
    xil_printf("    Frame0: 0x%08X\r\n", VDMA_FRAME0_BASE);
    xil_printf("    Frame1: 0x%08X\r\n", VDMA_FRAME1_BASE);
    xil_printf("    Frame2: 0x%08X\r\n", VDMA_FRAME2_BASE);

    xil_printf("  %-24s 0x%08X (%u bytes)\r\n",
               "CNN Input Buffer", CNN_INPUT_BASE, CNN_INPUT_BYTES);
    xil_printf("  %-24s 0x%08X ~ 0x%08X (%u KB)\r\n",
               "CNN Weight Buffer",
               CNN_WEIGHT_BASE,
               (uint32_t)(CNN_WEIGHT_BASE + CNN_WEIGHT_SIZE - 1),
               (uint32_t)(CNN_WEIGHT_SIZE / 1024));
    xil_printf("  %-24s 0x%08X (%u bytes)\r\n",
               "CNN Output Buffer", CNN_OUTPUT_BASE, CONV_OUT_BYTES);
    xil_printf("  %-24s 0x%08X ~ 0x%08X (%u KB)\r\n",
               "Overlay Buffer",
               OVERLAY_BASE,
               (uint32_t)(OVERLAY_BASE + OVERLAY_SIZE - 1),
               (uint32_t)(OVERLAY_SIZE / 1024));
    xil_printf("----------------------------------------\r\n");
}

/* ============================================================
 * 테스트 결과 요약 출력
 * ============================================================ */
static void print_test_results(BufferTestResult* results, int count) {
    int total_pass = 0;
    xil_printf("\r\n[검증 결과 요약]\r\n");
    xil_printf("----------------------------------------\r\n");
    for (int i = 0; i < count; i++) {
        xil_printf("  %-20s %s\r\n",
                   results[i].name,
                   results[i].pass ? "PASS" : "FAIL");
        if (results[i].pass) total_pass++;
    }
    xil_printf("----------------------------------------\r\n");
    xil_printf("  합계: %d / %d PASS\r\n", total_pass, count);
    if (total_pass == count) {
        xil_printf("  *** HP Port 배분 및 DDR 구획 검증 성공 ***\r\n");
    } else {
        xil_printf("  *** 일부 버퍼 접근 실패 — 주소 설정 확인 필요 ***\r\n");
    }
    xil_printf("----------------------------------------\r\n");
}
