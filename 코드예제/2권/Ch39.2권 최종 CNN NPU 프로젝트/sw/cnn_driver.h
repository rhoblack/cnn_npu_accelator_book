// =============================================================================
// cnn_driver.h
// Level 2/3: AXI4-Lite 기반 CNN Accelerator Bare-metal 드라이버 헤더
// 대상 보드: Zybo Z7-20 (Zynq-7020)
// 클럭: FCLK_CLK0 = 100MHz
// =============================================================================

#ifndef CNN_DRIVER_H
#define CNN_DRIVER_H

#include "xil_types.h"
#include "xil_io.h"
#include "xil_cache.h"
#include "xil_printf.h"

// =============================================================================
// AXI4-Lite 베이스 주소 (Vivado Address Editor에서 확인)
// =============================================================================
#define CNN_ACCEL_BASEADDR      0x43C00000UL

// =============================================================================
// 레지스터 오프셋 정의
// =============================================================================
#define CNN_REG_CTRL            0x00  // R/W: bit[0]=START, bit[1]=AUTO_RESTART
#define CNN_REG_STATUS          0x04  // R:   bit[0]=BUSY,  bit[1]=DONE, bit[2]=ERROR
#define CNN_REG_INPUT_ADDR      0x08  // R/W: DDR 입력 Feature Map 시작 주소
#define CNN_REG_WEIGHT_ADDR     0x0C  // R/W: DDR Weight 시작 주소
#define CNN_REG_OUTPUT_ADDR     0x10  // R/W: DDR 출력 Feature Map 시작 주소
#define CNN_REG_SIZE_CFG        0x14  // R/W: bit[15:8]=H, bit[7:0]=W
#define CNN_REG_FILTER_CFG      0x18  // R/W: bit[15:8]=CH, bit[7:0]=FILTERS
#define CNN_REG_DEBUG_CNT       0x1C  // R:   내부 클럭 카운터

// =============================================================================
// STATUS 비트 마스크
// =============================================================================
#define CNN_STATUS_BUSY         0x00000001
#define CNN_STATUS_DONE         0x00000002
#define CNN_STATUS_ERROR        0x00000004

// =============================================================================
// CTRL 비트 마스크
// =============================================================================
#define CNN_CTRL_START          0x00000001
#define CNN_CTRL_AUTO_RESTART   0x00000002

// =============================================================================
// 기본 설정값 (MNIST 예제 모델)
// =============================================================================
#define CNN_IMG_H               28
#define CNN_IMG_W               28
#define CNN_NUM_CHANNELS        1
#define CNN_NUM_FILTERS         8
#define CNN_INPUT_SIZE          (CNN_IMG_H * CNN_IMG_W * CNN_NUM_CHANNELS)   // 784 bytes
#define CNN_WEIGHT_SIZE         (CNN_NUM_FILTERS * CNN_NUM_CHANNELS * 3 * 3) // 72 bytes
#define CNN_BIAS_SIZE           (CNN_NUM_FILTERS * 4)                        // 32 bytes
#define CNN_OUTPUT_SIZE         (14 * 14 * CNN_NUM_FILTERS)                  // 1568 bytes (same pad)

// =============================================================================
// 폴링 타임아웃 (클럭 수 기준)
// =============================================================================
#define CNN_POLL_TIMEOUT        1000000  // 10ms @ 100MHz

// =============================================================================
// 드라이버 상태 코드
// =============================================================================
typedef enum {
    CNN_OK      = 0,
    CNN_ERROR   = 1,
    CNN_TIMEOUT = 2,
    CNN_BUSY    = 3
} CnnStatus;

// =============================================================================
// CNN 설정 구조체
// =============================================================================
typedef struct {
    u32 base_addr;      // AXI4-Lite 베이스 주소
    u32 input_addr;     // DDR 입력 버퍼 물리 주소
    u32 weight_addr;    // DDR 가중치 버퍼 물리 주소
    u32 output_addr;    // DDR 출력 버퍼 물리 주소
    u8  img_h;          // 입력 이미지 높이
    u8  img_w;          // 입력 이미지 너비
    u8  num_channels;   // 입력 채널 수
    u8  num_filters;    // 출력 필터 수
} CnnConfig;

// =============================================================================
// 함수 선언
// =============================================================================

// 레지스터 읽기/쓰기 (인라인)
static inline void cnn_reg_write(u32 base, u32 offset, u32 val) {
    Xil_Out32(base + offset, val);
}

static inline u32 cnn_reg_read(u32 base, u32 offset) {
    return Xil_In32(base + offset);
}

// 드라이버 초기화
CnnStatus cnn_init(CnnConfig *cfg);

// 설정 레지스터 구성
CnnStatus cnn_configure(const CnnConfig *cfg);

// CNN 추론 시작 (블로킹: done 또는 타임아웃까지 대기)
CnnStatus cnn_start_blocking(const CnnConfig *cfg);

// CNN 추론 시작 (논블로킹: start bit만 set)
CnnStatus cnn_start(const CnnConfig *cfg);

// 완료 대기 (폴링)
CnnStatus cnn_wait_done(const CnnConfig *cfg);

// 상태 읽기
u32 cnn_get_status(const CnnConfig *cfg);

// 디버그 카운터 읽기
u32 cnn_get_debug_cnt(const CnnConfig *cfg);

// 레지스터 상태 UART 출력
void cnn_print_regs(const CnnConfig *cfg);

#endif /* CNN_DRIVER_H */
