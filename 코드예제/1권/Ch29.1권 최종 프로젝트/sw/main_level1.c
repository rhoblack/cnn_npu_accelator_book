/*
 * main_level1.c
 * 1권 최종 프로젝트 Level 1 -- Pcam to HDMI 기본 출력
 * 1권 Chapter 29 -- 1권 최종 프로젝트
 *
 * 빌드: Vitis 2022.1, Standalone BSP
 * 의존성: xiicps.h, xaxivdma.h, xuartps.h (BSP 자동 포함)
 *
 * 시스템 구성:
 *   Pcam 5C (OV5640) → MIPI CSI-2 RX → VDMA S2MM → DDR
 *                                  DDR → VDMA MM2S → HDMI TX → 모니터
 *
 * OV5640 전체 초기화 레지스터 배열은 Digilent PcamCtrl 라이브러리의
 * ov5640_init_720p[] 배열을 참조하여 추가할 것.
 * 아래는 핵심 레지스터 발췌 예시이다.
 *
 * UART 설정: 115200 baud, 8N1
 */

#include "xil_printf.h"
#include "xil_io.h"
#include "xstatus.h"
#include "sleep.h"
#include "xiicps.h"
#include "xaxivdma.h"
#include "xuartps.h"

/* ---------------------------------------------------------------
 * 하드웨어 상수 (Vivado Address Editor 값과 일치시킬 것)
 * BSP xparameters.h에서 자동 생성되는 경우 해당 값 사용
 * --------------------------------------------------------------- */
#define VDMA_DEV_ID         XPAR_AXI_VDMA_0_DEVICE_ID
#define IIC_DEV_ID          XPAR_XIICPS_0_DEVICE_ID
#define IIC_SCLK_RATE       100000   /* I2C 클록 100 kHz */
#define OV5640_I2C_ADDR     0x3C     /* OV5640 7비트 I2C 주소 */

/* ---------------------------------------------------------------
 * Frame Buffer 주소 및 크기
 * --------------------------------------------------------------- */
#define FRAME_BASE_ADDR     0x10000000UL
#define FRAME_WIDTH_PX      1280
#define FRAME_HEIGHT_PX     720
#define BYTES_PER_PIXEL     3                                          /* RGB888 */
#define FRAME_STRIDE        (FRAME_WIDTH_PX * BYTES_PER_PIXEL)        /* 3840 */
#define FRAME_SIZE          (FRAME_STRIDE * FRAME_HEIGHT_PX)          /* 2,764,800 */

/* ---------------------------------------------------------------
 * OV5640 레지스터 구조체
 * {reg_addr_16bit, value_8bit} 형식, 0xFFFF로 배열 종료
 * --------------------------------------------------------------- */
typedef struct {
    u16 reg;
    u8  val;
} OV5640_Reg;

/*
 * OV5640 1280x720 RGB888 초기화 시퀀스 (핵심 발췌)
 * 주의: 전체 배열은 Digilent PcamCtrl 라이브러리를 참조할 것
 *       아래는 교재 설명용 발췌 예시이다.
 */
static const OV5640_Reg ov5640_init[] = {
    {0x3103, 0x11},  /* PLL: 입력 클록 분주 */
    {0x3008, 0x82},  /* 소프트웨어 리셋 */
    /* ... Digilent ov5640_init_720p[] 전체 배열 삽입 위치 ... */
    {0x4300, 0x61},  /* Output format: RGB888 */
    {0x501F, 0x01},  /* ISP 출력 포맷 선택 */
    {0x3008, 0x02},  /* 정상 동작 모드 진입 */
    {0xFFFF, 0xFF}   /* 종료 마커 */
};

/* ---------------------------------------------------------------
 * 전역 드라이버 인스턴스
 * --------------------------------------------------------------- */
static XIicPs  g_iic;
static XAxiVdma g_vdma;

/* ---------------------------------------------------------------
 * 함수 선언
 * --------------------------------------------------------------- */
static int  iic_init(void);
static int  ov5640_write_reg(u16 reg, u8 val);
static int  ov5640_init_sequence(void);
static int  vdma_init_single(void);

/* ---------------------------------------------------------------
 * main()
 * --------------------------------------------------------------- */
int main(void)
{
    int status;

    xil_printf("\r\n");
    xil_printf("========================================\r\n");
    xil_printf("  1권 Level 1: Pcam to HDMI 출력 시작\r\n");
    xil_printf("========================================\r\n");

    /* ----- 1. I2C 초기화 ----- */
    xil_printf("[1/4] IIC 초기화 중...\r\n");
    status = iic_init();
    if (status != XST_SUCCESS) {
        xil_printf("오류: IIC 초기화 실패 (%d)\r\n", status);
        return XST_FAILURE;
    }
    xil_printf("      IIC 초기화 완료\r\n");

    /* ----- 2. OV5640 카메라 초기화 ----- */
    xil_printf("[2/4] OV5640 카메라 초기화 중...\r\n");
    usleep(10000);   /* 전원 안정화 대기 10ms */
    status = ov5640_init_sequence();
    if (status != XST_SUCCESS) {
        xil_printf("오류: OV5640 초기화 실패 (%d)\r\n", status);
        return XST_FAILURE;
    }
    xil_printf("      OV5640 초기화 완료 (1280x720 30fps)\r\n");

    /* ----- 3. VDMA 초기화 ----- */
    xil_printf("[3/4] VDMA 초기화 중...\r\n");
    status = vdma_init_single();
    if (status != XST_SUCCESS) {
        xil_printf("오류: VDMA 초기화 실패 (%d)\r\n", status);
        return XST_FAILURE;
    }
    xil_printf("      VDMA 초기화 완료\r\n");

    /* ----- 4. 무한 루프 ----- */
    xil_printf("[4/4] 시스템 동작 중. HDMI 모니터를 확인하세요.\r\n");
    xil_printf("      아무 키나 누르면 VDMA 상태를 출력합니다.\r\n\r\n");

    while (1) {
        if (XUartPs_IsReceiveData(STDIN_BASEADDRESS)) {
            char c = (char)XUartPs_RecvByte(STDIN_BASEADDRESS);
            xil_printf("키 입력: '%c'\r\n", c);
            xil_printf("  VDMA S2MM Status: 0x%08X\r\n",
                       (unsigned)XAxiVdma_GetStatus(&g_vdma, XAXIVDMA_WRITE));
            xil_printf("  VDMA MM2S Status: 0x%08X\r\n",
                       (unsigned)XAxiVdma_GetStatus(&g_vdma, XAXIVDMA_READ));
        }
    }

    return 0;
}

/* ---------------------------------------------------------------
 * I2C (IIC PS) 초기화
 * --------------------------------------------------------------- */
static int iic_init(void)
{
    XIicPs_Config *cfg;
    int status;

    cfg = XIicPs_LookupConfig(IIC_DEV_ID);
    if (cfg == NULL) return XST_FAILURE;

    status = XIicPs_CfgInitialize(&g_iic, cfg, cfg->BaseAddress);
    if (status != XST_SUCCESS) return status;

    status = XIicPs_SelfTest(&g_iic);
    if (status != XST_SUCCESS) return status;

    XIicPs_SetSClk(&g_iic, IIC_SCLK_RATE);
    return XST_SUCCESS;
}

/* ---------------------------------------------------------------
 * OV5640 단일 레지스터 쓰기 (16비트 주소, 8비트 값)
 * --------------------------------------------------------------- */
static int ov5640_write_reg(u16 reg, u8 val)
{
    u8 buf[3];
    int status;

    buf[0] = (u8)(reg >> 8);    /* 주소 상위 바이트 */
    buf[1] = (u8)(reg & 0xFF);  /* 주소 하위 바이트 */
    buf[2] = val;               /* 데이터 바이트 */

    status = XIicPs_MasterSendPolled(&g_iic, buf, 3, OV5640_I2C_ADDR);
    usleep(300);  /* 레지스터 쓰기 후 안정화 대기 */
    return status;
}

/* ---------------------------------------------------------------
 * OV5640 초기화 시퀀스 -- 배열 전체를 순서대로 전송
 * --------------------------------------------------------------- */
static int ov5640_init_sequence(void)
{
    int i;
    int status;

    for (i = 0; ov5640_init[i].reg != 0xFFFF; i++) {
        status = ov5640_write_reg(ov5640_init[i].reg, ov5640_init[i].val);
        if (status != XST_SUCCESS) {
            xil_printf("  레지스터 0x%04X 쓰기 실패\r\n", ov5640_init[i].reg);
            return XST_FAILURE;
        }
    }
    xil_printf("  총 %d개 레지스터 설정 완료\r\n", i);
    return XST_SUCCESS;
}

/* ---------------------------------------------------------------
 * VDMA 초기화 (Level 1: 단일 Frame Buffer)
 * XAxiVdma 드라이버 사용 (BSP 포함)
 * --------------------------------------------------------------- */
static int vdma_init_single(void)
{
    XAxiVdma_Config  *cfg;
    XAxiVdma_DmaSetup s2mm_cfg, mm2s_cfg;
    u32 frame_addrs[1];
    int status;

    /* VDMA 드라이버 초기화 */
    cfg = XAxiVdma_LookupConfig(VDMA_DEV_ID);
    if (cfg == NULL) return XST_FAILURE;

    status = XAxiVdma_CfgInitialize(&g_vdma, cfg, cfg->BaseAddress);
    if (status != XST_SUCCESS) return status;

    /* --- S2MM (카메라 -> DDR 쓰기) 채널 설정 --- */
    s2mm_cfg.VertSizeInput       = FRAME_HEIGHT_PX;
    s2mm_cfg.HoriSizeInput       = FRAME_STRIDE;   /* 바이트 단위 */
    s2mm_cfg.Stride              = FRAME_STRIDE;
    s2mm_cfg.FrameDelay          = 0;
    s2mm_cfg.EnableCircularBuf   = 1;
    s2mm_cfg.EnableSync          = 0;
    s2mm_cfg.PointNum            = 0;
    s2mm_cfg.EnableFrameCounter  = 0;
    s2mm_cfg.FixedFrameStoreAddr = 0;
    s2mm_cfg.FrameStoreStartAddr[0] = FRAME_BASE_ADDR;

    status = XAxiVdma_DmaConfig(&g_vdma, XAXIVDMA_WRITE, &s2mm_cfg);
    if (status != XST_SUCCESS) return status;

    frame_addrs[0] = FRAME_BASE_ADDR;
    status = XAxiVdma_DmaSetBufferAddr(&g_vdma, XAXIVDMA_WRITE, frame_addrs);
    if (status != XST_SUCCESS) return status;

    /* --- MM2S (DDR -> HDMI 읽기) 채널 설정 --- */
    mm2s_cfg.VertSizeInput       = FRAME_HEIGHT_PX;
    mm2s_cfg.HoriSizeInput       = FRAME_STRIDE;
    mm2s_cfg.Stride              = FRAME_STRIDE;
    mm2s_cfg.FrameDelay          = 0;
    mm2s_cfg.EnableCircularBuf   = 1;
    mm2s_cfg.EnableSync          = 0;
    mm2s_cfg.PointNum            = 0;
    mm2s_cfg.EnableFrameCounter  = 0;
    mm2s_cfg.FixedFrameStoreAddr = 0;
    mm2s_cfg.FrameStoreStartAddr[0] = FRAME_BASE_ADDR;

    status = XAxiVdma_DmaConfig(&g_vdma, XAXIVDMA_READ, &mm2s_cfg);
    if (status != XST_SUCCESS) return status;

    status = XAxiVdma_DmaSetBufferAddr(&g_vdma, XAXIVDMA_READ, frame_addrs);
    if (status != XST_SUCCESS) return status;

    /* --- VDMA 시작 (S2MM 먼저, MM2S 다음) --- */
    status = XAxiVdma_DmaStart(&g_vdma, XAXIVDMA_WRITE);
    if (status != XST_SUCCESS) return status;

    status = XAxiVdma_DmaStart(&g_vdma, XAXIVDMA_READ);
    if (status != XST_SUCCESS) return status;

    xil_printf("  S2MM 시작 완료 (카메라 -> DDR)\r\n");
    xil_printf("  MM2S 시작 완료 (DDR -> HDMI)\r\n");
    return XST_SUCCESS;
}
