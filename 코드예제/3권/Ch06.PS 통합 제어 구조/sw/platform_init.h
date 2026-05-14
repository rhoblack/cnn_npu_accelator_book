/**
 * platform_init.h
 * 3권 Ch06 — PS 통합 제어 구조 헤더
 *
 * 모든 하드웨어 초기화 함수 선언 및 레지스터 주소 상수 정의
 * 빌드 환경: Xilinx Vitis 2022.1, Zybo Z7-20, Bare-metal
 */

#ifndef PLATFORM_INIT_H
#define PLATFORM_INIT_H

#include <stdint.h>
#include "xparameters.h"
#include "xil_printf.h"
#include "xil_cache.h"
#include "xil_io.h"
#include "xstatus.h"
#include "memory_map.h"   /* Ch05에서 정의한 메모리 맵 */

/* ============================================================
 * 디버그 출력 매크로
 * DEBUG_LEVEL: 0=없음, 1=오류, 2=정보, 3=상세
 * ============================================================ */
#ifndef DEBUG_LEVEL
#define DEBUG_LEVEL 2
#endif

#define LOG_ERR(fmt, ...)  do { if (DEBUG_LEVEL >= 1) \
    xil_printf("[ERR]  " fmt "\r\n", ##__VA_ARGS__); } while(0)
#define LOG_INFO(fmt, ...) do { if (DEBUG_LEVEL >= 2) \
    xil_printf("[INFO] " fmt "\r\n", ##__VA_ARGS__); } while(0)
#define LOG_DBG(fmt, ...)  do { if (DEBUG_LEVEL >= 3) \
    xil_printf("[DBG]  " fmt "\r\n", ##__VA_ARGS__); } while(0)
#define LOG_OK(fmt, ...)   do { if (DEBUG_LEVEL >= 2) \
    xil_printf("[OK]   " fmt "\r\n", ##__VA_ARGS__); } while(0)

/* ============================================================
 * CNN Accelerator 레지스터 맵
 * 베이스 주소: xparameters.h에서 XPAR_CNN_ACCEL_0_BASEADDR
 * ============================================================ */
#ifndef XPAR_CNN_ACCEL_0_BASEADDR
#define XPAR_CNN_ACCEL_0_BASEADDR  0x43C10000  /* 기본값 (실제 값으로 교체 필요) */
#endif

#define CNN_ACCEL_BASE         XPAR_CNN_ACCEL_0_BASEADDR

/* 레지스터 오프셋 */
#define CNN_REG_CTRL           0x00  /* bit[0]=start, bit[1]=reset */
#define CNN_REG_STATUS         0x04  /* bit[0]=busy, bit[1]=done, bit[2]=error */
#define CNN_REG_INPUT_ADDR     0x08  /* CNN 입력 버퍼 주소 */
#define CNN_REG_WEIGHT_ADDR    0x0C  /* CNN 가중치 버퍼 주소 */
#define CNN_REG_OUTPUT_ADDR    0x10  /* CNN 출력 버퍼 주소 */
#define CNN_REG_IMG_SIZE       0x14  /* [15:8]=H, [7:0]=W */
#define CNN_REG_CONFIG         0x18  /* [7:0]=in_channels, [15:8]=out_channels */
#define CNN_REG_LATENCY        0x1C  /* 클록 사이클 카운터 (읽기 전용) */

/* CTRL 비트 정의 */
#define CNN_CTRL_START         (1u << 0)
#define CNN_CTRL_RESET         (1u << 1)

/* STATUS 비트 정의 */
#define CNN_STATUS_BUSY        (1u << 0)
#define CNN_STATUS_DONE        (1u << 1)
#define CNN_STATUS_ERROR       (1u << 2)

/* CNN 실행 타임아웃 (클록 사이클 기준 ~100ms @ 100MHz) */
#define CNN_TIMEOUT_CYCLES     10000000u

/* ============================================================
 * 영상 필터 레지스터 맵
 * ============================================================ */
#ifndef XPAR_VIDEO_FILTER_0_BASEADDR
#define XPAR_VIDEO_FILTER_0_BASEADDR  0x43C00000
#endif

#define VIDEO_FILTER_BASE      XPAR_VIDEO_FILTER_0_BASEADDR
#define VF_REG_CTRL            0x00   /* 0=bypass, 1=grayscale, 2=threshold */
#define VF_REG_THRESHOLD       0x04   /* Threshold 값 0~255 */
#define VF_REG_BRIGHTNESS      0x08   /* 밝기 오프셋 (signed 8-bit) */

/* ============================================================
 * 함수 선언
 * ============================================================ */

/* 전체 플랫폼 초기화 (main에서 호출) */
int platform_init_all(void);

/* 개별 하드웨어 초기화 */
int init_pcam(void);
int init_vdma(void);
int init_video_filter(void);
int init_cnn_accelerator(void);
int init_axi_dma(void);
int init_hdmi_overlay(void);

/* CNN Accelerator 레지스터 접근 헬퍼 */
static inline void cnn_write_reg(uint32_t offset, uint32_t val) {
    Xil_Out32(CNN_ACCEL_BASE + offset, val);
}
static inline uint32_t cnn_read_reg(uint32_t offset) {
    return Xil_In32(CNN_ACCEL_BASE + offset);
}

/* 영상 필터 제어 헬퍼 */
static inline void vfilter_set_mode(uint32_t mode) {
    Xil_Out32(VIDEO_FILTER_BASE + VF_REG_CTRL, mode);
}

#endif /* PLATFORM_INIT_H */
