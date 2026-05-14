/**
 * register_map.h
 * 3권 Ch09 — 통합 시스템 AXI4-Lite Register Map
 *
 * 모든 PL IP의 레지스터 오프셋과 비트 마스크를 정의한다.
 * 베이스 주소는 xparameters.h (Vivado 생성)에서 가져온다.
 * 코드에서 직접 주소를 쓰는 것을 금지한다 — 이 파일의 매크로만 사용.
 *
 * 빌드 환경: Xilinx Vitis 2022.1, Zybo Z7-20, Bare-metal BSP
 */

#ifndef REGISTER_MAP_H
#define REGISTER_MAP_H

#include <stdint.h>
#include "xparameters.h"
#include "xil_io.h"

/* ============================================================
 * 섹션 1. 영상 필터 IP (1권 설계 결과)
 * 베이스: XPAR_VIDEO_FILTER_0_BASEADDR
 * ============================================================ */
#ifndef XPAR_VIDEO_FILTER_0_BASEADDR
#define XPAR_VIDEO_FILTER_0_BASEADDR  0x43C00000UL
#endif
#define VF_BASE               XPAR_VIDEO_FILTER_0_BASEADDR

/* 레지스터 오프셋 */
#define VF_CTRL_OFS           0x00  /* [1:0] 필터 모드 */
#define VF_THRESHOLD_OFS      0x04  /* [7:0] Threshold 값 */
#define VF_BRIGHTNESS_OFS     0x08  /* [7:0] 밝기 오프셋 (signed) */
#define VF_KERNEL0_OFS        0x0C  /* [31:0] 커널 계수 0~3 */
#define VF_KERNEL1_OFS        0x10  /* [31:0] 커널 계수 4~7 */
#define VF_KERNEL2_OFS        0x14  /* [7:0] 커널 계수 8 */
#define VF_STATUS_OFS         0x18  /* [0] 처리 중 = 1 */

/* VF_CTRL 비트값 */
#define VF_MODE_BYPASS        0x00u
#define VF_MODE_GRAYSCALE     0x01u
#define VF_MODE_THRESHOLD     0x02u
#define VF_MODE_EDGE          0x03u

/* 접근 매크로 */
#define VF_WRITE(ofs, val)    Xil_Out32(VF_BASE + (ofs), (val))
#define VF_READ(ofs)          Xil_In32(VF_BASE + (ofs))

/* ============================================================
 * 섹션 2. CNN Accelerator (2권 설계 결과)
 * 베이스: XPAR_CNN_ACCEL_0_BASEADDR
 * ============================================================ */
#ifndef XPAR_CNN_ACCEL_0_BASEADDR
#define XPAR_CNN_ACCEL_0_BASEADDR  0x43C10000UL
#endif
#define CNN_ACCEL_BASE        XPAR_CNN_ACCEL_0_BASEADDR

/* 레지스터 오프셋 */
#define CNN_REG_CTRL          0x00  /* W: [0]=start, [1]=reset */
#define CNN_REG_STATUS        0x04  /* R: [0]=busy, [1]=done, [2]=error */
#define CNN_REG_INPUT_ADDR    0x08  /* R/W: 입력 DDR 주소 */
#define CNN_REG_WEIGHT_ADDR   0x0C  /* R/W: 가중치 DDR 주소 */
#define CNN_REG_OUTPUT_ADDR   0x10  /* R/W: 출력 DDR 주소 */
#define CNN_REG_IMG_SIZE      0x14  /* R/W: [15:8]=H, [7:0]=W */
#define CNN_REG_CONFIG        0x18  /* R/W: [15:8]=out_ch, [7:0]=in_ch */
#define CNN_REG_LATENCY       0x1C  /* R: 클록 사이클 수 */
#define CNN_REG_VERSION       0x20  /* R: IP 버전 */
#define CNN_REG_DBG_STATE     0x24  /* R: FSM 상태 */
#define CNN_REG_DBG_LINE      0x28  /* R: 현재 처리 라인 */

/* CTRL 비트 마스크 */
#define CNN_CTRL_START        (1u << 0)
#define CNN_CTRL_RESET        (1u << 1)

/* STATUS 비트 마스크 */
#define CNN_STATUS_BUSY       (1u << 0)
#define CNN_STATUS_DONE       (1u << 1)
#define CNN_STATUS_ERROR      (1u << 2)

/* CONFIG 필드 조합 */
#define CNN_CONFIG(out_ch, in_ch) \
    (((uint32_t)(out_ch) << 8) | (uint32_t)(in_ch))

/* IMG_SIZE 필드 조합 */
#define CNN_IMG_SIZE(h, w) \
    (((uint32_t)(h) << 8) | (uint32_t)(w))

/* CNN 타임아웃 (~100ms @ 100MHz) */
#define CNN_TIMEOUT           10000000u

/* 접근 매크로 */
#define CNN_WRITE(ofs, val)   Xil_Out32(CNN_ACCEL_BASE + (ofs), (val))
#define CNN_READ(ofs)         Xil_In32(CNN_ACCEL_BASE + (ofs))

/* ============================================================
 * 섹션 3. MIPI CSI-2 Receiver IP (Xilinx IP, Digilent BSP)
 * ============================================================ */
#ifndef XPAR_MIPI_CSI2_RX_SUBSYSTEM_0_BASEADDR
#define XPAR_MIPI_CSI2_RX_SUBSYSTEM_0_BASEADDR  0x43C20000UL
#endif
#define MIPI_RX_BASE          XPAR_MIPI_CSI2_RX_SUBSYSTEM_0_BASEADDR

/* 주요 레지스터 (Xilinx PG232 참조) */
#define MIPI_RX_CCR_OFS       0x00  /* Core Configuration Register */
#define MIPI_RX_ISR_OFS       0x20  /* Interrupt Status Register */
#define MIPI_RX_GCR_OFS       0x30  /* Generic Configuration Register */

/* ============================================================
 * 섹션 4. HDMI TX Subsystem IP (Xilinx IP)
 * ============================================================ */
#ifndef XPAR_XV_HDMITX_0_BASEADDR
#define XPAR_XV_HDMITX_0_BASEADDR  0x80000000UL
#endif
#define HDMI_TX_BASE          XPAR_XV_HDMITX_0_BASEADDR

/* ============================================================
 * 섹션 5. 오류 상태 구조체
 * ============================================================ */
typedef struct {
    uint8_t  pcam_err;      /* Pcam I2C 초기화 실패 횟수 */
    uint8_t  vdma_err;      /* VDMA 오류 횟수 */
    uint8_t  dma_mm2s_err;  /* DMA MM2S 오류 횟수 */
    uint8_t  dma_s2mm_err;  /* DMA S2MM 오류 횟수 */
    uint8_t  cnn_timeout;   /* CNN 타임아웃 횟수 */
    uint8_t  cnn_error;     /* CNN 하드웨어 오류 횟수 */
    uint8_t  frame_err_cnt; /* 연속 오류 프레임 수 */
    uint32_t total_frames;  /* 총 처리 프레임 수 */
    uint32_t error_frames;  /* 오류 발생 프레임 수 */
} SystemErrorStatus;

/* 전역 오류 상태 (플랫폼 코드에서 정의) */
extern SystemErrorStatus g_sys_err;

/* ============================================================
 * 섹션 6. 인라인 레지스터 접근 함수
 * ============================================================ */

/* CNN Accelerator — 소프트 리셋 */
static inline void cnn_soft_reset(void) {
    CNN_WRITE(CNN_REG_CTRL, CNN_CTRL_RESET);
    for (volatile int i = 0; i < 1000; i++);
    CNN_WRITE(CNN_REG_CTRL, 0x00u);
}

/* CNN Accelerator — 주소 설정 */
static inline void cnn_set_addresses(uint32_t in, uint32_t wt, uint32_t out) {
    CNN_WRITE(CNN_REG_INPUT_ADDR,  in);
    CNN_WRITE(CNN_REG_WEIGHT_ADDR, wt);
    CNN_WRITE(CNN_REG_OUTPUT_ADDR, out);
}

/* CNN Accelerator — 이미지 설정 */
static inline void cnn_set_image_config(uint32_t h, uint32_t w,
                                         uint32_t in_ch, uint32_t out_ch) {
    CNN_WRITE(CNN_REG_IMG_SIZE, CNN_IMG_SIZE(h, w));
    CNN_WRITE(CNN_REG_CONFIG,   CNN_CONFIG(out_ch, in_ch));
}

/* CNN Accelerator — 실행 및 Done 폴링 */
static inline int cnn_start_and_wait(void) {
    uint32_t status;
    uint32_t timeout = CNN_TIMEOUT;

    CNN_WRITE(CNN_REG_CTRL, CNN_CTRL_START);
    CNN_WRITE(CNN_REG_CTRL, 0x00u);  /* Start 펄스 */

    do {
        status = CNN_READ(CNN_REG_STATUS);
        if (status & CNN_STATUS_ERROR) return -1;
        if (--timeout == 0) return -2;
    } while (!(status & CNN_STATUS_DONE));

    return 0;
}

/* CNN Accelerator — 레지스터 덤프 (UART 출력) */
void cnn_reg_dump(void);

/* Register Map 검증 (주소 일치 + R/W 테스트) */
int register_map_verify_all(void);

/* 영상 필터 제어 */
static inline void vfilter_set_mode(uint8_t mode) {
    VF_WRITE(VF_CTRL_OFS, mode);
}
static inline void vfilter_set_threshold(uint8_t thr) {
    VF_WRITE(VF_THRESHOLD_OFS, thr);
}

#endif /* REGISTER_MAP_H */
