/**
 * system_overview_check.c
 * -----------------------
 * 3권 Chapter 1 — 통합 시스템 인터페이스 확인 및 초기화 순서 데모
 *
 * 이 코드는 실제 하드웨어 동작을 수행하지 않습니다.
 * AXI4-Lite 레지스터 주소 맵과 PS 제어 구조를 이해하기 위한
 * 참조 코드입니다.
 *
 * 사용 환경: Xilinx Vitis Bare-metal (Zynq-7020)
 * 빌드: Vitis IDE에서 BSP와 함께 컴파일
 */

#include <stdio.h>
#include <stdint.h>
#include "xparameters.h"   /* Vivado 생성 주소 맵 */
#include "xil_io.h"         /* Xil_Out32 / Xil_In32 */
#include "xil_cache.h"      /* Xil_DCacheFlushRange / InvalidateRange */
#include "sleep.h"          /* usleep */

/* ============================================================
 * 1. 주소 맵 정의
 * 실제 값은 Vivado Block Design에서 자동 생성된
 * xparameters.h를 참조해야 합니다.
 * 아래는 예시 값입니다.
 * ============================================================ */

/* CNN Accelerator AXI4-Lite 베이스 주소 */
#ifndef XPAR_CNN_ACCELERATOR_0_S_AXI_LITE_BASEADDR
#define CNN_ACCEL_BASEADDR   0x43C00000UL
#else
#define CNN_ACCEL_BASEADDR   XPAR_CNN_ACCELERATOR_0_S_AXI_LITE_BASEADDR
#endif

/* CNN Accelerator 레지스터 오프셋 */
#define CNN_REG_CTRL         0x00   /* [0]=START, [1]=DONE, [2]=BUSY */
#define CNN_REG_INPUT_ADDR   0x04   /* CNN 입력 버퍼 DDR 주소 */
#define CNN_REG_WEIGHT_ADDR  0x08   /* 가중치 버퍼 주소 (ROM 고정이면 미사용) */
#define CNN_REG_OUTPUT_ADDR  0x0C   /* CNN 출력 버퍼 DDR 주소 */
#define CNN_REG_IMG_WIDTH    0x10   /* 입력 이미지 너비 */
#define CNN_REG_IMG_HEIGHT   0x14   /* 입력 이미지 높이 */
#define CNN_REG_CONFIG       0x18   /* 채널, 커널 크기 등 */
#define CNN_REG_STATUS       0x1C   /* 오류 코드, 상태 플래그 */

/* 제어 비트 마스크 */
#define CNN_CTRL_START       0x01
#define CNN_CTRL_DONE        0x02
#define CNN_CTRL_BUSY        0x04

/* DDR 메모리 맵 — Ch.05에서 확정, 여기서는 예시 */
#define VDMA_FRAME_BUF_BASE  0x10000000UL  /* 1280×720×3 × 3 = ~8.2MB */
#define CNN_INPUT_BUF_BASE   0x20000000UL  /* 28×28×1 = 784 bytes */
#define CNN_WEIGHT_BUF_BASE  0x21000000UL  /* 가중치 크기에 따라 조정 */
#define CNN_OUTPUT_BUF_BASE  0x22000000UL  /* 26×26×8 = 5408 bytes */

/* MNIST 모델 파라미터 */
#define MNIST_IMG_WIDTH      28
#define MNIST_IMG_HEIGHT     28
#define MNIST_INPUT_SIZE     (MNIST_IMG_WIDTH * MNIST_IMG_HEIGHT)  /* 784 */
#define CNN_OUTPUT_SIZE      (26 * 26 * 8)  /* 5408, Conv 출력 */
#define NUM_CLASSES          10


/* ============================================================
 * 2. 레지스터 접근 헬퍼 함수
 * ============================================================ */

/**
 * cnn_reg_write - CNN Accelerator 레지스터 쓰기
 * @offset: 레지스터 오프셋
 * @value:  쓸 값
 */
static inline void cnn_reg_write(uint32_t offset, uint32_t value)
{
    Xil_Out32(CNN_ACCEL_BASEADDR + offset, value);
}

/**
 * cnn_reg_read - CNN Accelerator 레지스터 읽기
 * @offset: 레지스터 오프셋
 * 반환: 레지스터 현재 값
 */
static inline uint32_t cnn_reg_read(uint32_t offset)
{
    return Xil_In32(CNN_ACCEL_BASEADDR + offset);
}


/* ============================================================
 * 3. CNN Accelerator 초기화
 * ============================================================ */

/**
 * cnn_accel_init - CNN Accelerator 초기화
 *
 * DDR 버퍼 주소와 이미지 크기를 레지스터에 설정합니다.
 * 반환: 0=성공, -1=실패
 */
int cnn_accel_init(void)
{
    uint32_t status;

    printf("[CNN] Accelerator 초기화 시작\r\n");

    /* BUSY 상태 확인 — 이전 연산이 완료되었는지 확인 */
    status = cnn_reg_read(CNN_REG_CTRL);
    if (status & CNN_CTRL_BUSY) {
        printf("[CNN] 경고: BUSY 상태에서 초기화 시도\r\n");
        /* 필요 시 리셋 처리 추가 */
    }

    /* 입력 버퍼 주소 설정 */
    cnn_reg_write(CNN_REG_INPUT_ADDR, CNN_INPUT_BUF_BASE);
    printf("[CNN] 입력 버퍼 주소: 0x%08lX\r\n", (unsigned long)CNN_INPUT_BUF_BASE);

    /* 가중치 버퍼 주소 설정 (ROM 기반이면 고정) */
    cnn_reg_write(CNN_REG_WEIGHT_ADDR, CNN_WEIGHT_BUF_BASE);

    /* 출력 버퍼 주소 설정 */
    cnn_reg_write(CNN_REG_OUTPUT_ADDR, CNN_OUTPUT_BUF_BASE);
    printf("[CNN] 출력 버퍼 주소: 0x%08lX\r\n", (unsigned long)CNN_OUTPUT_BUF_BASE);

    /* 이미지 크기 설정 */
    cnn_reg_write(CNN_REG_IMG_WIDTH,  MNIST_IMG_WIDTH);
    cnn_reg_write(CNN_REG_IMG_HEIGHT, MNIST_IMG_HEIGHT);
    printf("[CNN] 이미지 크기: %d×%d\r\n", MNIST_IMG_WIDTH, MNIST_IMG_HEIGHT);

    /* CONFIG 설정 — 채널 수, 커널 크기 인코딩
     * [7:0]=입력 채널, [15:8]=출력 채널, [23:16]=커널 크기 */
    uint32_t config = (3 << 16) | (8 << 8) | (1 << 0);
    cnn_reg_write(CNN_REG_CONFIG, config);

    /* 상태 확인 */
    status = cnn_reg_read(CNN_REG_STATUS);
    printf("[CNN] 초기화 완료, STATUS=0x%08X\r\n", (unsigned int)status);

    return 0;
}


/* ============================================================
 * 4. CNN Accelerator 실행 및 결과 읽기
 * ============================================================ */

/**
 * cnn_accel_run - CNN 추론 실행 및 완료 대기
 * @timeout_us: 완료 대기 최대 시간 (마이크로초)
 *
 * 반환: 0=성공, -1=타임아웃
 */
int cnn_accel_run(uint32_t timeout_us)
{
    uint32_t ctrl;
    uint32_t elapsed = 0;

    /* START 비트 설정 */
    cnn_reg_write(CNN_REG_CTRL, CNN_CTRL_START);

    /* DONE 폴링 */
    while (elapsed < timeout_us) {
        ctrl = cnn_reg_read(CNN_REG_CTRL);

        if (ctrl & CNN_CTRL_DONE) {
            /* DONE 확인 — START 클리어 */
            cnn_reg_write(CNN_REG_CTRL, 0x00);
            printf("[CNN] 추론 완료 (경과 %u us)\r\n", elapsed);
            return 0;
        }

        usleep(1);  /* 1us 대기 */
        elapsed++;
    }

    printf("[CNN] 오류: 타임아웃 (%u us)\r\n", timeout_us);
    return -1;
}

/**
 * cnn_read_output - CNN 출력 버퍼 읽기 및 Argmax 계산
 * @class_scores: 출력 저장 배열 (NUM_CLASSES 크기)
 *
 * 반환: 가장 높은 Score의 클래스 인덱스 (0~9)
 *
 * 주의: 이 함수는 단순화된 버전입니다.
 * 실제로는 GlobalAvgPooling + Dense 레이어 계산도 포함해야 합니다.
 * 본 교재 모델에서 CNN Accelerator는 Conv Layer까지만 처리하고,
 * GAP + Dense는 PS 소프트웨어로 수행합니다.
 */
int cnn_read_output(int8_t *class_scores)
{
    volatile int8_t *output_buf = (volatile int8_t *)CNN_OUTPUT_BUF_BASE;
    int max_idx = 0;
    int8_t max_val = output_buf[0];

    /* Cache Invalidate — DMA가 쓴 최신 데이터를 읽기 위해 필수 */
    Xil_DCacheInvalidateRange(CNN_OUTPUT_BUF_BASE, CNN_OUTPUT_SIZE);

    /* 간단한 채널별 합산 (GlobalAvgPooling 근사)
     * 실제 구현은 Ch.18에서 상세히 다룸 */
    for (int c = 0; c < NUM_CLASSES; c++) {
        int32_t sum = 0;
        /* 각 채널의 Feature Map 평균 계산 (26×26 개) */
        for (int i = c; i < CNN_OUTPUT_SIZE; i += NUM_CLASSES) {
            sum += (int32_t)output_buf[i];
        }
        class_scores[c] = (int8_t)(sum / (26 * 26));

        if (class_scores[c] > max_val) {
            max_val = class_scores[c];
            max_idx = c;
        }
    }

    return max_idx;
}


/* ============================================================
 * 5. 시스템 초기화 순서 데모
 * ============================================================ */

/**
 * system_init_sequence - 3권 통합 시스템 초기화 순서 데모
 *
 * 실제 하드웨어가 없어도 초기화 흐름을 이해하기 위한 참조 코드
 * 각 단계에서 실제 IP 초기화 함수를 호출해야 합니다.
 */
void system_init_sequence(void)
{
    printf("============================================\r\n");
    printf("  3권 통합 시스템 초기화 순서\r\n");
    printf("============================================\r\n");

    /* Step 1: DDR 버퍼 영역 초기화 */
    printf("[INIT] Step 1: DDR 버퍼 초기화\r\n");
    /* memset((void*)VDMA_FRAME_BUF_BASE, 0, FRAME_BUF_SIZE); */
    /* memset((void*)CNN_INPUT_BUF_BASE,  0, MNIST_INPUT_SIZE); */
    /* memset((void*)CNN_OUTPUT_BUF_BASE, 0, CNN_OUTPUT_SIZE); */
    printf("       VDMA Frame Buffer : 0x%08lX\r\n", (unsigned long)VDMA_FRAME_BUF_BASE);
    printf("       CNN Input Buffer  : 0x%08lX\r\n", (unsigned long)CNN_INPUT_BUF_BASE);
    printf("       CNN Output Buffer : 0x%08lX\r\n", (unsigned long)CNN_OUTPUT_BUF_BASE);

    /* Step 2: HDMI TX 초기화 */
    printf("[INIT] Step 2: HDMI TX 초기화\r\n");
    /* XVtc_Reset(&vtc_inst); */
    /* configure_hdmi_timing(); */

    /* Step 3: VDMA 초기화 */
    printf("[INIT] Step 3: AXI VDMA 초기화\r\n");
    /* XAxiVdma_Reset(&vdma_inst); */
    /* setup_vdma_frame_buffers(); */

    /* Step 4: Pcam / MIPI CSI-2 초기화 */
    printf("[INIT] Step 4: Pcam 5C 초기화 (I2C)\r\n");
    /* OV5640_Init(&i2c_inst); */
    /* configure_mipi_csi2(); */

    /* Step 5: CNN Accelerator 초기화 */
    printf("[INIT] Step 5: CNN Accelerator 초기화\r\n");
    cnn_accel_init();

    /* Step 6: AXI DMA 초기화 */
    printf("[INIT] Step 6: AXI DMA 초기화\r\n");
    /* XAxiDma_Reset(&dma_inst); */
    /* poll until XAxiDma_ResetIsDone() */

    /* Step 7: HDMI Overlay 버퍼 초기화 */
    printf("[INIT] Step 7: HDMI Overlay 초기화\r\n");
    /* clear_overlay_buffer(); */

    printf("[INIT] 모든 초기화 완료\r\n");
    printf("============================================\r\n");
}


/* ============================================================
 * 6. 메인 함수
 * ============================================================ */
int main(void)
{
    printf("\r\n=== 3권 Chapter 1: 통합 시스템 개요 참조 코드 ===\r\n");

    /* 시스템 초기화 */
    system_init_sequence();

    /* 인터페이스 주소 맵 출력 */
    printf("\r\n--- CNN Accelerator 레지스터 맵 ---\r\n");
    printf("베이스 주소  : 0x%08lX\r\n", (unsigned long)CNN_ACCEL_BASEADDR);
    printf("CTRL         : +0x%02X = 0x%08lX\r\n", CNN_REG_CTRL,
           (unsigned long)(CNN_ACCEL_BASEADDR + CNN_REG_CTRL));
    printf("INPUT_ADDR   : +0x%02X = 0x%08lX\r\n", CNN_REG_INPUT_ADDR,
           (unsigned long)(CNN_ACCEL_BASEADDR + CNN_REG_INPUT_ADDR));
    printf("OUTPUT_ADDR  : +0x%02X = 0x%08lX\r\n", CNN_REG_OUTPUT_ADDR,
           (unsigned long)(CNN_ACCEL_BASEADDR + CNN_REG_OUTPUT_ADDR));
    printf("IMG_WIDTH    : +0x%02X\r\n", CNN_REG_IMG_WIDTH);
    printf("IMG_HEIGHT   : +0x%02X\r\n", CNN_REG_IMG_HEIGHT);

    printf("\r\n--- DDR 메모리 맵 (예시) ---\r\n");
    printf("VDMA Frame Buffer: 0x%08lX\r\n", (unsigned long)VDMA_FRAME_BUF_BASE);
    printf("CNN Input Buffer : 0x%08lX (크기: %d bytes)\r\n",
           (unsigned long)CNN_INPUT_BUF_BASE, MNIST_INPUT_SIZE);
    printf("CNN Weight Buffer: 0x%08lX\r\n", (unsigned long)CNN_WEIGHT_BUF_BASE);
    printf("CNN Output Buffer: 0x%08lX (크기: %d bytes)\r\n",
           (unsigned long)CNN_OUTPUT_BUF_BASE, CNN_OUTPUT_SIZE);

    printf("\r\n[INFO] 실제 추론 실행은 Ch.17 이후에 구현합니다.\r\n");

    return 0;
}
