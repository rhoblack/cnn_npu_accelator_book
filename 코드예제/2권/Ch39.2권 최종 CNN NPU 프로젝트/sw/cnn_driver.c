// =============================================================================
// cnn_driver.c
// Level 2/3: AXI4-Lite 기반 CNN Accelerator Bare-metal 드라이버 구현
// =============================================================================

#include "cnn_driver.h"

// =============================================================================
// cnn_init: 드라이버 초기화 및 연결 확인
// =============================================================================
CnnStatus cnn_init(CnnConfig *cfg) {
    u32 status;

    if (cfg == NULL) return CNN_ERROR;

    // 기본값 설정
    if (cfg->base_addr == 0) cfg->base_addr = CNN_ACCEL_BASEADDR;
    if (cfg->img_h     == 0) cfg->img_h     = CNN_IMG_H;
    if (cfg->img_w     == 0) cfg->img_w     = CNN_IMG_W;
    if (cfg->num_channels == 0) cfg->num_channels = CNN_NUM_CHANNELS;
    if (cfg->num_filters  == 0) cfg->num_filters  = CNN_NUM_FILTERS;

    // 상태 레지스터 읽어서 하드웨어 연결 확인
    status = cnn_reg_read(cfg->base_addr, CNN_REG_STATUS);

    // BUSY가 초기에 1이면 이전 세션의 상태 → 에러 처리
    if (status & CNN_STATUS_BUSY) {
        xil_printf("[CNN] WARNING: Accelerator BUSY at init. status=0x%08X\r\n", status);
        // 강제 리셋은 HW 리셋 신호로만 가능. 여기서는 경고만 출력.
    }

    xil_printf("[CNN] Init OK. base=0x%08X, status=0x%08X\r\n",
               cfg->base_addr, status);
    return CNN_OK;
}

// =============================================================================
// cnn_configure: 주소/크기/필터 수 레지스터 설정
// =============================================================================
CnnStatus cnn_configure(const CnnConfig *cfg) {
    u32 size_cfg;
    u32 filter_cfg;

    if (cfg == NULL) return CNN_ERROR;

    // 주소 레지스터 설정
    cnn_reg_write(cfg->base_addr, CNN_REG_INPUT_ADDR,  cfg->input_addr);
    cnn_reg_write(cfg->base_addr, CNN_REG_WEIGHT_ADDR, cfg->weight_addr);
    cnn_reg_write(cfg->base_addr, CNN_REG_OUTPUT_ADDR, cfg->output_addr);

    // 크기 레지스터: [15:8]=H, [7:0]=W
    size_cfg = ((u32)cfg->img_h << 8) | (u32)cfg->img_w;
    cnn_reg_write(cfg->base_addr, CNN_REG_SIZE_CFG, size_cfg);

    // 필터/채널 레지스터: [15:8]=CH, [7:0]=FILTERS
    filter_cfg = ((u32)cfg->num_channels << 8) | (u32)cfg->num_filters;
    cnn_reg_write(cfg->base_addr, CNN_REG_FILTER_CFG, filter_cfg);

    xil_printf("[CNN] Config: INPUT=0x%08X WEIGHT=0x%08X OUTPUT=0x%08X\r\n",
               cfg->input_addr, cfg->weight_addr, cfg->output_addr);
    xil_printf("[CNN] Config: SIZE=0x%04X (H=%d W=%d) FILTER=0x%04X (CH=%d F=%d)\r\n",
               size_cfg, cfg->img_h, cfg->img_w,
               filter_cfg, cfg->num_channels, cfg->num_filters);

    return CNN_OK;
}

// =============================================================================
// cnn_start: CNN 추론 시작 (논블로킹)
// DMA 전송과 동시에 시작할 경우 사용
// =============================================================================
CnnStatus cnn_start(const CnnConfig *cfg) {
    if (cfg == NULL) return CNN_ERROR;

    // BUSY 상태 확인
    if (cnn_reg_read(cfg->base_addr, CNN_REG_STATUS) & CNN_STATUS_BUSY) {
        xil_printf("[CNN] ERROR: Already BUSY. Cannot start.\r\n");
        return CNN_BUSY;
    }

    // START bit 설정
    cnn_reg_write(cfg->base_addr, CNN_REG_CTRL, CNN_CTRL_START);
    xil_printf("[CNN] START issued.\r\n");

    return CNN_OK;
}

// =============================================================================
// cnn_wait_done: DONE 신호 폴링 대기
// =============================================================================
CnnStatus cnn_wait_done(const CnnConfig *cfg) {
    u32 status;
    int timeout = CNN_POLL_TIMEOUT;

    if (cfg == NULL) return CNN_ERROR;

    do {
        status = cnn_reg_read(cfg->base_addr, CNN_REG_STATUS);

        // ERROR 상태 확인
        if (status & CNN_STATUS_ERROR) {
            xil_printf("[CNN] ERROR: Accelerator reported error. status=0x%08X\r\n", status);
            return CNN_ERROR;
        }

        // DONE 확인
        if (status & CNN_STATUS_DONE) {
            xil_printf("[CNN] DONE. status=0x%08X\r\n", status);
            return CNN_OK;
        }

        timeout--;
    } while (timeout > 0);

    xil_printf("[CNN] TIMEOUT: status=0x%08X\r\n", status);
    return CNN_TIMEOUT;
}

// =============================================================================
// cnn_start_blocking: 시작 + 완료 대기 (블로킹)
// =============================================================================
CnnStatus cnn_start_blocking(const CnnConfig *cfg) {
    CnnStatus ret;

    ret = cnn_start(cfg);
    if (ret != CNN_OK) return ret;

    return cnn_wait_done(cfg);
}

// =============================================================================
// cnn_get_status: 상태 레지스터 읽기
// =============================================================================
u32 cnn_get_status(const CnnConfig *cfg) {
    return cnn_reg_read(cfg->base_addr, CNN_REG_STATUS);
}

// =============================================================================
// cnn_get_debug_cnt: 디버그 카운터 읽기
// =============================================================================
u32 cnn_get_debug_cnt(const CnnConfig *cfg) {
    return cnn_reg_read(cfg->base_addr, CNN_REG_DEBUG_CNT);
}

// =============================================================================
// cnn_print_regs: 모든 레지스터 UART 출력 (디버깅용)
// =============================================================================
void cnn_print_regs(const CnnConfig *cfg) {
    xil_printf("\r\n=== CNN Accelerator Register Dump ===\r\n");
    xil_printf("  [0x00] CTRL        = 0x%08X\r\n",
               cnn_reg_read(cfg->base_addr, CNN_REG_CTRL));
    xil_printf("  [0x04] STATUS      = 0x%08X  (BUSY=%d DONE=%d ERR=%d)\r\n",
               cnn_reg_read(cfg->base_addr, CNN_REG_STATUS),
               (cnn_reg_read(cfg->base_addr, CNN_REG_STATUS) >> 0) & 1,
               (cnn_reg_read(cfg->base_addr, CNN_REG_STATUS) >> 1) & 1,
               (cnn_reg_read(cfg->base_addr, CNN_REG_STATUS) >> 2) & 1);
    xil_printf("  [0x08] INPUT_ADDR  = 0x%08X\r\n",
               cnn_reg_read(cfg->base_addr, CNN_REG_INPUT_ADDR));
    xil_printf("  [0x0C] WEIGHT_ADDR = 0x%08X\r\n",
               cnn_reg_read(cfg->base_addr, CNN_REG_WEIGHT_ADDR));
    xil_printf("  [0x10] OUTPUT_ADDR = 0x%08X\r\n",
               cnn_reg_read(cfg->base_addr, CNN_REG_OUTPUT_ADDR));
    xil_printf("  [0x14] SIZE_CFG    = 0x%08X  (H=%d W=%d)\r\n",
               cnn_reg_read(cfg->base_addr, CNN_REG_SIZE_CFG),
               (cnn_reg_read(cfg->base_addr, CNN_REG_SIZE_CFG) >> 8) & 0xFF,
               (cnn_reg_read(cfg->base_addr, CNN_REG_SIZE_CFG) >> 0) & 0xFF);
    xil_printf("  [0x18] FILTER_CFG  = 0x%08X  (CH=%d FILT=%d)\r\n",
               cnn_reg_read(cfg->base_addr, CNN_REG_FILTER_CFG),
               (cnn_reg_read(cfg->base_addr, CNN_REG_FILTER_CFG) >> 8) & 0xFF,
               (cnn_reg_read(cfg->base_addr, CNN_REG_FILTER_CFG) >> 0) & 0xFF);
    xil_printf("  [0x1C] DEBUG_CNT   = 0x%08X\r\n",
               cnn_reg_read(cfg->base_addr, CNN_REG_DEBUG_CNT));
    xil_printf("=====================================\r\n\r\n");
}
