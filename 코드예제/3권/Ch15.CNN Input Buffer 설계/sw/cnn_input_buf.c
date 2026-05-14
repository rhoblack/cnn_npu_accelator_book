/**
 * @file    cnn_input_buf.c
 * @brief   CNN Input Buffer 관리 구현
 * @book    3권 임베디드 비전 CNN NPU 통합 프로젝트
 * @chapter Ch15. CNN Input Buffer 설계
 *
 * 컴파일:
 *   Vitis BSP + xil_cache.h, xil_printf.h 포함 환경
 *   arm-none-eabi-gcc -O2 -c cnn_input_buf.c
 */

#include "cnn_input_buf.h"

/* ============================================================
 *  내부 상태
 * ============================================================ */
static cnn_input_buf_t g_buf[2];
static uint8_t         g_write_idx = 0;  /* PS 쓰기 버퍼 인덱스 */
static uint8_t         g_read_idx  = 1;  /* CNN 읽기 버퍼 인덱스 */
static int             g_initialized = 0;

/* ============================================================
 *  API 구현
 * ============================================================ */

void cnn_input_buf_init(void)
{
    g_buf[0].base_addr = CNN_INPUT_BUF_A;
    g_buf[0].size      = 0;
    g_buf[0].state     = BUF_IDLE;
    g_buf[0].frame_id  = 0;

    g_buf[1].base_addr = CNN_INPUT_BUF_B;
    g_buf[1].size      = 0;
    g_buf[1].state     = BUF_IDLE;
    g_buf[1].frame_id  = 0;

    g_write_idx  = 0;
    g_read_idx   = 1;
    g_initialized = 1;

    xil_printf("[CNN_BUF] init OK. BufA=0x%08X BufB=0x%08X\r\n",
               CNN_INPUT_BUF_A, CNN_INPUT_BUF_B);
}

int cnn_input_buf_selftest(void)
{
    if (!g_initialized) {
        xil_printf("[CNN_BUF] selftest: not initialized\r\n");
        return -1;
    }

    int8_t  test_pattern[CNN_INPUT_BYTES];
    uint32_t addr = CNN_INPUT_BUF_A;
    int i;

    /* 패턴 생성: 인덱스 값 mod 127 */
    for (i = 0; i < (int)CNN_INPUT_BYTES; i++) {
        test_pattern[i] = (int8_t)(i % 127);
    }

    /* Buffer A에 쓰기 */
    memcpy((void*)addr, test_pattern, CNN_INPUT_BYTES);
    /* 패딩 영역 클리어 */
    memset((void*)(addr + CNN_INPUT_BYTES), 0, CNN_INPUT_PADDING);

    /* Cache Flush → DDR에 반영 */
    Xil_DCacheFlushRange((UINTPTR)addr, CNN_INPUT_ALIGNED);
    /* Cache Invalidate → 재읽기 강제 */
    Xil_DCacheInvalidateRange((UINTPTR)addr, CNN_INPUT_ALIGNED);

    /* Readback 비교 */
    const int8_t* rb = (const int8_t*)addr;
    for (i = 0; i < (int)CNN_INPUT_BYTES; i++) {
        if (rb[i] != test_pattern[i]) {
            xil_printf("[CNN_BUF] selftest FAIL idx=%d exp=%d got=%d\r\n",
                       i, test_pattern[i], rb[i]);
            return -1;
        }
    }

    xil_printf("[CNN_BUF] selftest PASS BufA OK\r\n");
    return 0;
}

int cnn_input_buf_write(const int8_t *qdata, uint32_t frame_id)
{
    if (!g_initialized) {
        return -1;
    }
    if (g_buf[g_write_idx].state != BUF_IDLE) {
        xil_printf("[CNN_BUF] write: buf[%d] not idle (state=%d)\r\n",
                   g_write_idx, g_buf[g_write_idx].state);
        return -1;   /* 이전 처리 진행 중 */
    }

    int8_t* dst = (int8_t*)g_buf[g_write_idx].base_addr;

    /* 1. 유효 데이터 784B 복사 */
    memcpy(dst, qdata, CNN_INPUT_BYTES);

    /* 2. 패딩 48B를 0으로 초기화 */
    memset(dst + CNN_INPUT_BYTES, 0, CNN_INPUT_PADDING);

    /* 3. 메타 정보 갱신 */
    g_buf[g_write_idx].size     = CNN_INPUT_BYTES;
    g_buf[g_write_idx].frame_id = frame_id;
    g_buf[g_write_idx].state    = BUF_READY;

    /* 4. Cache Flush — DMA 읽기 전 DDR에 반영 */
    Xil_DCacheFlushRange(
        (UINTPTR)g_buf[g_write_idx].base_addr,
        CNN_INPUT_ALIGNED);

    return 0;
}

void cnn_input_buf_swap(void)
{
    uint8_t tmp   = g_write_idx;
    g_write_idx   = g_read_idx;
    g_read_idx    = tmp;

    g_buf[g_write_idx].state = BUF_IDLE;
    g_buf[g_read_idx].state  = BUF_IN_USE;
}

uint32_t cnn_input_buf_get_write_addr(void)
{
    return g_buf[g_write_idx].base_addr;
}

uint32_t cnn_input_buf_get_read_addr(void)
{
    return g_buf[g_read_idx].base_addr;
}

int cnn_input_addr_valid(uint32_t addr)
{
    return (addr >= DDR_CNN_INPUT_BASE) &&
           (addr < DDR_CNN_INPUT_BASE + CNN_INPUT_BUF_SIZE * 2U);
}

int32_t cnn_input_buf_checksum(uint32_t buf_addr)
{
    const int8_t* p = (const int8_t*)buf_addr;
    int32_t sum = 0;
    int i;
    for (i = 0; i < (int)CNN_INPUT_BYTES; i++) {
        sum += p[i];
    }
    return sum;
}

void cnn_input_buf_dump_uart(uint32_t buf_addr)
{
    const int8_t* p = (const int8_t*)buf_addr;
    int row, col;

    xil_printf("[CNN_INPUT_DUMP] addr=0x%08X\r\n", buf_addr);
    for (row = 0; row < 28; row++) {
        xil_printf("  R%02d:", row);
        for (col = 0; col < 28; col++) {
            /* 양수/음수 모두 4자리 출력 */
            int8_t v = p[row * 28 + col];
            if (v >= 0) {
                xil_printf(" %3d", (int)v);
            } else {
                xil_printf("%4d", (int)v);
            }
        }
        xil_printf("\r\n");
    }
    xil_printf("[CHECKSUM] %d\r\n", cnn_input_buf_checksum(buf_addr));
}
