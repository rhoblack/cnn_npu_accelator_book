/**
 * platform_init.c
 * 3권 Ch06 — PS 통합 제어 구조 구현
 *
 * 초기화 순서 (안전한 출력→입력 역순):
 *   1. HDMI Overlay Buffer 클리어
 *   2. AXI DMA Simple Mode 초기화
 *   3. CNN Accelerator 레지스터 설정
 *   4. 영상 필터 Bypass 설정
 *   5. VDMA Frame Buffer 설정 및 시작
 *   6. Pcam I2C 초기화 및 스트리밍 시작
 *
 * 빌드 환경: Xilinx Vitis 2022.1, Zybo Z7-20, Bare-metal BSP
 */

#include "platform_init.h"
#include "xaxidma.h"
#include "xaxivdma.h"
#include "xiic.h"
#include <string.h>

/* ============================================================
 * 전역 드라이버 인스턴스
 * ============================================================ */
static XAxiDma  g_axi_dma;
static XAxiVdma g_vdma;
static XIic     g_iic;

/* Pcam I2C 레지스터 배열 (720P 30fps, 간략화) */
/* 실제 구현에서는 Digilent OV5640 드라이버 파일 사용 권장 */
typedef struct {
    uint16_t addr;
    uint8_t  val;
} OV5640Reg;

static const OV5640Reg ov5640_720p_regs[] = {
    { 0x3103, 0x11 },  /* PLL 클록 선택 */
    { 0x3008, 0x82 },  /* 소프트 리셋 */
    { 0x3008, 0x42 },  /* 전원 절약 모드 해제 */
    { 0x3103, 0x03 },  /* PLL 입력 클록 */
    /* ... (실제: 약 200개 이상의 레지스터 설정 필요) ... */
    /* Digilent BSP의 OV5640_reg_720p_30fps 배열을 사용할 것 */
    { 0x0100, 0x01 },  /* 스트리밍 시작 */
    { 0xFFFF, 0xFF },  /* 끝 마커 */
};

/* ============================================================
 * 1. 전체 플랫폼 초기화
 * ============================================================ */
int platform_init_all(void) {
    int ret;

    xil_printf("\r\n");
    xil_printf("====================================\r\n");
    xil_printf("  3권 통합 시스템 초기화 시작\r\n");
    xil_printf("====================================\r\n");

    /* 역순 초기화: 출력부터 입력 방향으로 */
    if ((ret = init_hdmi_overlay())     != XST_SUCCESS) return ret;
    if ((ret = init_axi_dma())          != XST_SUCCESS) return ret;
    if ((ret = init_cnn_accelerator())  != XST_SUCCESS) return ret;
    if ((ret = init_video_filter())     != XST_SUCCESS) return ret;
    if ((ret = init_vdma())             != XST_SUCCESS) return ret;
    if ((ret = init_pcam())             != XST_SUCCESS) return ret;

    LOG_OK("모든 하드웨어 초기화 완료 — Main Loop 시작 준비");
    xil_printf("====================================\r\n");
    return XST_SUCCESS;
}

/* ============================================================
 * 2. HDMI Overlay 초기화
 * ============================================================ */
int init_hdmi_overlay(void) {
    LOG_INFO("HDMI Overlay Buffer 초기화...");

    /* Overlay Buffer 전체를 투명(ARGB = 0x00000000)으로 클리어 */
    memset((void*)OVERLAY_BASE, 0x00, OVERLAY_SIZE);

    /* Cache Flush: DDR에 실제로 기록 */
    Xil_DCacheFlushRange(OVERLAY_BASE, OVERLAY_SIZE);

    LOG_OK("HDMI Overlay Buffer 클리어 완료 (0x%08X, %u KB)",
           OVERLAY_BASE, (uint32_t)(OVERLAY_SIZE / 1024));
    return XST_SUCCESS;
}

/* ============================================================
 * 3. AXI DMA 초기화 (Simple Mode)
 * ============================================================ */
int init_axi_dma(void) {
    XAxiDma_Config *cfg;
    int ret;

    LOG_INFO("AXI DMA 초기화...");

    /* IP 설정 조회 */
    cfg = XAxiDma_LookupConfig(XPAR_AXI_DMA_0_DEVICE_ID);
    if (!cfg) {
        LOG_ERR("AXI DMA 설정 조회 실패 (DeviceId=%d)",
                XPAR_AXI_DMA_0_DEVICE_ID);
        return XST_FAILURE;
    }

    /* 드라이버 초기화 */
    ret = XAxiDma_CfgInitialize(&g_axi_dma, cfg);
    if (ret != XST_SUCCESS) {
        LOG_ERR("AXI DMA 초기화 실패 (ret=%d)", ret);
        return XST_FAILURE;
    }

    /* Simple Mode 확인 (Scatter-Gather 모드이면 안 됨) */
    if (XAxiDma_HasSg(&g_axi_dma)) {
        LOG_ERR("AXI DMA가 SG 모드입니다. Block Design에서 SG 비활성화 필요");
        return XST_FAILURE;
    }

    /* 인터럽트 비활성화 (Polling 방식 사용) */
    XAxiDma_IntrDisable(&g_axi_dma, XAXIDMA_IRQ_ALL_MASK, XAXIDMA_DEVICE_TO_DMA);
    XAxiDma_IntrDisable(&g_axi_dma, XAXIDMA_IRQ_ALL_MASK, XAXIDMA_DMA_TO_DEVICE);

    LOG_OK("AXI DMA 초기화 완료 (BaseAddr=0x%08X, Simple Mode)",
           (uint32_t)cfg->BaseAddr);
    return XST_SUCCESS;
}

/* ============================================================
 * 4. CNN Accelerator 초기화
 * ============================================================ */
int init_cnn_accelerator(void) {
    uint32_t status;

    LOG_INFO("CNN Accelerator 초기화...");

    /* 소프트 리셋 */
    cnn_write_reg(CNN_REG_CTRL, CNN_CTRL_RESET);
    /* 짧은 딜레이 (리셋 안정화) */
    for (volatile int i = 0; i < 1000; i++);
    cnn_write_reg(CNN_REG_CTRL, 0x00);  /* 리셋 해제 */

    /* STATUS 확인: BUSY=0, DONE=0 이어야 함 */
    status = cnn_read_reg(CNN_REG_STATUS);
    if (status & CNN_STATUS_BUSY) {
        LOG_ERR("CNN Accel 리셋 후 BUSY 상태 — 하드웨어 점검 필요 (STATUS=0x%08X)",
                status);
        return XST_FAILURE;
    }

    /* 버퍼 주소 설정 */
    cnn_write_reg(CNN_REG_INPUT_ADDR,  CNN_INPUT_BASE);
    cnn_write_reg(CNN_REG_WEIGHT_ADDR, CNN_WEIGHT_BASE);
    cnn_write_reg(CNN_REG_OUTPUT_ADDR, CNN_OUTPUT_BASE);

    /* 이미지 크기 설정: 28(H) × 28(W) → 0x1C1C */
    cnn_write_reg(CNN_REG_IMG_SIZE,
                  ((CNN_INPUT_HEIGHT & 0xFF) << 8) |
                  (CNN_INPUT_WIDTH & 0xFF));

    /* 채널 설정: 입력 1ch, 출력 8ch */
    cnn_write_reg(CNN_REG_CONFIG,
                  ((CONV_OUT_CHANNELS & 0xFF) << 8) |
                  (CNN_INPUT_CHANNELS & 0xFF));

    /* 설정 확인 읽기 */
    LOG_DBG("CNN Input=0x%08X Weight=0x%08X Output=0x%08X",
            cnn_read_reg(CNN_REG_INPUT_ADDR),
            cnn_read_reg(CNN_REG_WEIGHT_ADDR),
            cnn_read_reg(CNN_REG_OUTPUT_ADDR));
    LOG_DBG("CNN IMG_SIZE=0x%04X CONFIG=0x%04X",
            cnn_read_reg(CNN_REG_IMG_SIZE),
            cnn_read_reg(CNN_REG_CONFIG));

    LOG_OK("CNN Accelerator 초기화 완료 (Base=0x%08X)", CNN_ACCEL_BASE);
    return XST_SUCCESS;
}

/* ============================================================
 * 5. 영상 필터 초기화 (Bypass 모드)
 * ============================================================ */
int init_video_filter(void) {
    LOG_INFO("영상 필터 초기화 (Bypass 모드)...");

    /* Bypass 모드 설정 (0 = bypass) */
    vfilter_set_mode(0x00);

    /* Threshold 기본값 128 */
    Xil_Out32(VIDEO_FILTER_BASE + VF_REG_THRESHOLD, 128);

    /* 밝기 오프셋 0 */
    Xil_Out32(VIDEO_FILTER_BASE + VF_REG_BRIGHTNESS, 0);

    LOG_OK("영상 필터 초기화 완료 (Bypass)");
    return XST_SUCCESS;
}

/* ============================================================
 * 6. VDMA 초기화
 * ============================================================ */
int init_vdma(void) {
    XAxiVdma_Config *vdma_cfg;
    XAxiVdma_FrameCounter frame_cnt;
    XAxiVdma_DmaSetup s2mm_setup, mm2s_setup;
    int ret;

    LOG_INFO("VDMA 초기화...");

    /* 설정 조회 */
    vdma_cfg = XAxiVdma_LookupConfig(XPAR_AXI_VDMA_0_DEVICE_ID);
    if (!vdma_cfg) {
        LOG_ERR("VDMA 설정 조회 실패");
        return XST_FAILURE;
    }

    /* 초기화 */
    ret = XAxiVdma_CfgInitialize(&g_vdma, vdma_cfg, vdma_cfg->BaseAddress);
    if (ret != XST_SUCCESS) {
        LOG_ERR("VDMA 초기화 실패 (ret=%d)", ret);
        return XST_FAILURE;
    }

    /* S2MM (카메라 → DDR) 설정 */
    s2mm_setup.VertSizeInput     = FRAME_HEIGHT;     /* 720 */
    s2mm_setup.HoriSizeInput     = FRAME_STRIDE;     /* 3840 bytes */
    s2mm_setup.Stride            = FRAME_STRIDE;
    s2mm_setup.FrameDelay        = 0;
    s2mm_setup.EnableCircularBuf = 1;   /* 트리플 버퍼 순환 */
    s2mm_setup.EnableSync        = 0;
    s2mm_setup.PointNum          = 0;
    s2mm_setup.EnableFrameCounter = 0;
    s2mm_setup.FixedFrameStoreAddr = 0;

    /* Frame Buffer 주소 설정 */
    s2mm_setup.FrameStoreStartAddr[0] = VDMA_FRAME0_BASE;
    s2mm_setup.FrameStoreStartAddr[1] = VDMA_FRAME1_BASE;
    s2mm_setup.FrameStoreStartAddr[2] = VDMA_FRAME2_BASE;

    ret = XAxiVdma_DmaConfig(&g_vdma, XAXIVDMA_WRITE, &s2mm_setup);
    if (ret != XST_SUCCESS) {
        LOG_ERR("VDMA S2MM 설정 실패 (ret=%d)", ret);
        return XST_FAILURE;
    }

    ret = XAxiVdma_DmaSetBufferAddr(&g_vdma, XAXIVDMA_WRITE, s2mm_setup.FrameStoreStartAddr);
    if (ret != XST_SUCCESS) {
        LOG_ERR("VDMA S2MM 버퍼 주소 설정 실패 (ret=%d)", ret);
        return XST_FAILURE;
    }

    /* MM2S (DDR → HDMI) — S2MM와 동일 설정 */
    mm2s_setup = s2mm_setup;

    ret = XAxiVdma_DmaConfig(&g_vdma, XAXIVDMA_READ, &mm2s_setup);
    if (ret != XST_SUCCESS) {
        LOG_ERR("VDMA MM2S 설정 실패 (ret=%d)", ret);
        return XST_FAILURE;
    }

    ret = XAxiVdma_DmaSetBufferAddr(&g_vdma, XAXIVDMA_READ, mm2s_setup.FrameStoreStartAddr);
    if (ret != XST_SUCCESS) {
        LOG_ERR("VDMA MM2S 버퍼 주소 설정 실패 (ret=%d)", ret);
        return XST_FAILURE;
    }

    /* 스트리밍 시작 */
    ret = XAxiVdma_DmaStart(&g_vdma, XAXIVDMA_WRITE);
    if (ret != XST_SUCCESS) {
        LOG_ERR("VDMA S2MM 시작 실패 (ret=%d)", ret);
        return XST_FAILURE;
    }

    ret = XAxiVdma_DmaStart(&g_vdma, XAXIVDMA_READ);
    if (ret != XST_SUCCESS) {
        LOG_ERR("VDMA MM2S 시작 실패 (ret=%d)", ret);
        return XST_FAILURE;
    }

    LOG_OK("VDMA 초기화 완료 (S2MM+MM2S, %d frames, stride=%d)",
           3, FRAME_STRIDE);
    return XST_SUCCESS;
}

/* ============================================================
 * 7. Pcam 초기화 (OV5640 SCCB/I2C 설정)
 *
 * Zybo Z7의 Pcam SCL/SDA는 PS MIO가 아니라 FPGA fabric에 직접 연결된다.
 * 따라서 Block Design에서 AXI IIC IP를 Pcam SCL/SDA 핀에 연결한 구성을
 * 기준으로 한다. PS I2C(XIicPs)를 사용하려면 PS I2C EMIO를 PL 핀으로
 * 라우팅하고 XDC를 별도로 맞춰야 한다.
 * ============================================================ */
int init_pcam(void) {
    XIic_Config *iic_cfg;
    int ret;

    LOG_INFO("Pcam 5C (OV5640) 초기화...");

    /* AXI IIC 컨트롤러 초기화 */
    iic_cfg = XIic_LookupConfig(XPAR_AXI_IIC_0_DEVICE_ID);
    if (!iic_cfg) {
        LOG_ERR("AXI IIC 컨트롤러 설정 조회 실패");
        return XST_FAILURE;
    }

    ret = XIic_CfgInitialize(&g_iic, iic_cfg, iic_cfg->BaseAddress);
    if (ret != XST_SUCCESS) {
        LOG_ERR("AXI IIC 초기화 실패 (ret=%d)", ret);
        return XST_FAILURE;
    }

    XIic_SetAddress(&g_iic, XII_ADDR_TO_SEND_TYPE, 0x3C);
    XIic_Start(&g_iic);

    /* OV5640 레지스터 배열 전송 */
    int reg_count = 0;
    for (int i = 0; ov5640_720p_regs[i].addr != 0xFFFF; i++) {
        uint8_t buf[3];
        buf[0] = (ov5640_720p_regs[i].addr >> 8) & 0xFF;  /* 주소 상위 */
        buf[1] = ov5640_720p_regs[i].addr & 0xFF;          /* 주소 하위 */
        buf[2] = ov5640_720p_regs[i].val;                  /* 데이터 */

        ret = XIic_Send(g_iic.BaseAddress, 0x3C, buf, 3, XIIC_STOP);
        if (ret != 3) {
            LOG_ERR("OV5640 레지스터 쓰기 실패 (addr=0x%04X)",
                    ov5640_720p_regs[i].addr);
            XIic_Stop(&g_iic);
            return XST_FAILURE;
        }
        /* I2C 안정화 대기 */
        while (XIic_IsIicBusy(&g_iic));
        reg_count++;
    }

    XIic_Stop(&g_iic);
    LOG_OK("Pcam 초기화 완료 (%d 레지스터 설정)", reg_count);
    return XST_SUCCESS;
}

/* ============================================================
 * CNN Accelerator 실행 및 결과 대기 (Ch07 Main Loop에서 호출)
 * ============================================================ */
int cnn_run_and_wait(void) {
    uint32_t status;
    uint32_t timeout = CNN_TIMEOUT_CYCLES;

    /* START 신호 발행 */
    cnn_write_reg(CNN_REG_CTRL, CNN_CTRL_START);
    cnn_write_reg(CNN_REG_CTRL, 0x00);  /* Start 펄스 (1사이클만 HIGH) */

    /* DONE 대기 (Polling) */
    do {
        status = cnn_read_reg(CNN_REG_STATUS);
        if (status & CNN_STATUS_ERROR) {
            LOG_ERR("CNN Accel 오류 (STATUS=0x%08X)", status);
            return XST_FAILURE;
        }
        if (--timeout == 0) {
            LOG_ERR("CNN Accel 타임아웃 (STATUS=0x%08X)", status);
            return XST_FAILURE;
        }
    } while (!(status & CNN_STATUS_DONE));

    LOG_DBG("CNN Done (LATENCY=%u cycles)",
            cnn_read_reg(CNN_REG_LATENCY));
    return XST_SUCCESS;
}

/* ============================================================
 * DMA MM2S 전송 (DDR → CNN Accelerator)
 * ============================================================ */
int dma_send_to_cnn(uint32_t src_addr, uint32_t length) {
    int ret;

    /* Cache Flush: PS가 쓴 데이터가 DDR에 반영되도록 */
    Xil_DCacheFlushRange(src_addr, length);

    /* MM2S 시작 */
    ret = XAxiDma_SimpleTransfer(&g_axi_dma,
                                  src_addr,
                                  length,
                                  XAXIDMA_DMA_TO_DEVICE);
    if (ret != XST_SUCCESS) {
        LOG_ERR("DMA MM2S 전송 시작 실패 (ret=%d)", ret);
        return XST_FAILURE;
    }

    /* 완료 대기 */
    while (XAxiDma_Busy(&g_axi_dma, XAXIDMA_DMA_TO_DEVICE));

    LOG_DBG("DMA MM2S 완료 (src=0x%08X, len=%u)", src_addr, length);
    return XST_SUCCESS;
}

/* ============================================================
 * DMA S2MM 전송 (CNN Accelerator → DDR)
 * ============================================================ */
int dma_recv_from_cnn(uint32_t dst_addr, uint32_t length) {
    int ret;

    /* Cache Invalidate: DMA 결과를 캐시 무효화 후 읽기 */
    Xil_DCacheInvalidateRange(dst_addr, length);

    /* S2MM 시작 */
    ret = XAxiDma_SimpleTransfer(&g_axi_dma,
                                  dst_addr,
                                  length,
                                  XAXIDMA_DEVICE_TO_DMA);
    if (ret != XST_SUCCESS) {
        LOG_ERR("DMA S2MM 전송 시작 실패 (ret=%d)", ret);
        return XST_FAILURE;
    }

    /* 완료 대기 */
    while (XAxiDma_Busy(&g_axi_dma, XAXIDMA_DEVICE_TO_DMA));

    LOG_DBG("DMA S2MM 완료 (dst=0x%08X, len=%u)", dst_addr, length);
    return XST_SUCCESS;
}
