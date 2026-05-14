/**
 * main_loop.c
 * 3권 Ch07 — Bare-metal Main Loop 구현
 *
 * 처리 흐름:
 *   1. Frame 확인 (VDMA Park 레지스터 폴링)
 *   2. ROI 추출 + Resize(200→28) + Grayscale
 *   3. INT8 Quantization → CNN Input Buffer
 *   4. Cache Flush + DMA MM2S
 *   5. CNN Accelerator 실행 + Done 폴링
 *   6. DMA S2MM + Cache Invalidate
 *   7. Argmax → 분류 결과
 *   8. HDMI Overlay 업데이트
 *   9. FPS/상태 UART 출력
 *
 * 빌드 환경: Xilinx Vitis 2022.1, Zybo Z7-20, Bare-metal
 * 의존성: memory_map.h, platform_init.h
 */

#include "memory_map.h"
#include "platform_init.h"
#include <string.h>
#include <stdint.h>

/* ============================================================
 * 전역 설정
 * ============================================================ */
#define ROI_SIZE        200    /* ROI 크기: 200×200 픽셀 */
#define CNN_IN_SIZE     28     /* CNN 입력: 28×28 */
#define NUM_CLASSES     10     /* MNIST: 0~9 */
#define LOG_INTERVAL    10     /* 10프레임마다 UART 출력 */
#define FPS_WINDOW      16     /* FPS 이동 평균 창 크기 */

/* ROI 좌상단 좌표 (화면 중앙) */
#define ROI_X0   ((FRAME_WIDTH  - ROI_SIZE) / 2)   /* 540 */
#define ROI_Y0   ((FRAME_HEIGHT - ROI_SIZE) / 2)   /* 260 */

/* ============================================================
 * Global Timer 읽기 (ARM Cortex-A9 내장, 333MHz)
 * ============================================================ */
#define GLOBAL_TIMER_BASE    0xF8F00200UL
#define GT_LOWER             0x00
#define GT_UPPER             0x04

static inline uint64_t gt_read(void) {
    uint32_t lo, hi, hi2;
    do {
        hi  = Xil_In32(GLOBAL_TIMER_BASE + GT_UPPER);
        lo  = Xil_In32(GLOBAL_TIMER_BASE + GT_LOWER);
        hi2 = Xil_In32(GLOBAL_TIMER_BASE + GT_UPPER);
    } while (hi != hi2);
    return ((uint64_t)hi << 32) | lo;
}

/* 마이크로초 경과 시간 (333MHz 기준) */
static inline uint32_t us_since(uint64_t start) {
    return (uint32_t)((gt_read() - start) / 333u);
}

/* ============================================================
 * FPS 이동 평균 계산
 * ============================================================ */
static uint32_t s_frame_times[FPS_WINDOW];
static int      s_ft_idx = 0;

static void fps_update(uint32_t frame_us) {
    s_frame_times[s_ft_idx % FPS_WINDOW] = frame_us;
    s_ft_idx++;
}

static float fps_get(void) {
    int n = (s_ft_idx < FPS_WINDOW) ? s_ft_idx : FPS_WINDOW;
    if (n == 0) return 0.0f;
    uint64_t sum = 0;
    for (int i = 0; i < n; i++) sum += s_frame_times[i];
    return 1000000.0f / ((float)sum / n);
}

/* ============================================================
 * VDMA 새 Frame 확인 (Park 레지스터 폴링)
 * ============================================================ */
#ifndef XPAR_AXI_VDMA_0_BASEADDR
#define XPAR_AXI_VDMA_0_BASEADDR  0x43000000UL
#endif

/* VDMA S2MM Park Pointer Register (오프셋: 0x2C 내 WrFrmPtrRef 필드) */
#define VDMA_S2MM_PARK_PTR_REG    (XPAR_AXI_VDMA_0_BASEADDR + 0x2C)

static int s_prev_frame_idx = -1;

static int wait_for_new_frame(void) {
    uint32_t reg;
    int wr_idx;
    int timeout = 5000000;   /* ~5초 타임아웃 (33MHz 기준 반복) */

    do {
        reg    = Xil_In32(VDMA_S2MM_PARK_PTR_REG);
        wr_idx = (int)(reg & 0x1F);  /* WrFrmPtrRef [4:0] */
        if (wr_idx != s_prev_frame_idx) {
            s_prev_frame_idx = wr_idx;
            return wr_idx;
        }
    } while (--timeout > 0);

    LOG_ERR("VDMA 새 Frame 타임아웃");
    return -1;
}

/* ============================================================
 * ROI 추출 + Resize(200→28) + Grayscale
 * 결과: 28×28 uint8 배열 (0~255)
 * ============================================================ */
static void extract_roi_grayscale(int vdma_frame_idx,
                                   uint8_t *out_28x28) {
    /* 처리할 Frame Buffer 베이스 주소 선택 */
    static const uint32_t frame_bases[3] = {
        VDMA_FRAME0_BASE,
        VDMA_FRAME1_BASE,
        VDMA_FRAME2_BASE,
    };
    uint32_t fb_base = frame_bases[vdma_frame_idx % 3];

    /* Cache Invalidate: VDMA가 쓴 DDR 데이터 캐시 무효화 */
    Xil_DCacheInvalidateRange(
        fb_base + ROI_Y0 * FRAME_STRIDE + ROI_X0 * 3,
        ROI_SIZE * FRAME_STRIDE
    );

    /* Nearest-neighbor Resize (200→28) + Grayscale */
    int scale_x = ROI_SIZE;   /* 소스 폭 */
    int scale_y = ROI_SIZE;   /* 소스 높이 */

    for (int dy = 0; dy < CNN_IN_SIZE; dy++) {
        for (int dx = 0; dx < CNN_IN_SIZE; dx++) {
            /* Nearest neighbor 소스 좌표 */
            int sy = ROI_Y0 + (dy * scale_y / CNN_IN_SIZE);
            int sx = ROI_X0 + (dx * scale_x / CNN_IN_SIZE);

            /* RGB888 픽셀 읽기 */
            const volatile uint8_t *px =
                (volatile uint8_t*)(fb_base + sy * FRAME_STRIDE + sx * 3);
            uint8_t R = px[0], G = px[1], B = px[2];

            /* BT.601 Grayscale: Y = 0.299R + 0.587G + 0.114B */
            /* 정수 근사: Y = (77R + 150G + 29B) >> 8 */
            uint16_t Y = (77u * R + 150u * G + 29u * B) >> 8;
            out_28x28[dy * CNN_IN_SIZE + dx] = (uint8_t)Y;
        }
    }
}

/* ============================================================
 * INT8 Quantization (uint8 → int8)
 * q = clip(pixel - 128, -128, 127)
 * ============================================================ */
static void quantize_to_cnn_input(const uint8_t *gray_28x28,
                                   int8_t *cnn_input_784) {
    for (int i = 0; i < CNN_IN_SIZE * CNN_IN_SIZE; i++) {
        int val = (int)gray_28x28[i] - 128;
        /* clip to [-128, 127] */
        if (val < -128) val = -128;
        if (val >  127) val =  127;
        cnn_input_784[i] = (int8_t)val;
    }
}

/* ============================================================
 * CNN 결과 Argmax
 * ============================================================ */
static int argmax_fc_out(void) {
    volatile int32_t *scores = (volatile int32_t*)FC_OUT_BASE;
    int max_idx = 0;
    int32_t max_val = scores[0];
    for (int i = 1; i < NUM_CLASSES; i++) {
        if (scores[i] > max_val) {
            max_val = scores[i];
            max_idx = i;
        }
    }
    return max_idx;
}

/* Confidence 근사 (최대 스코어 / 양수 스코어 합계, %) */
static uint8_t confidence_percent(int cls_idx) {
    volatile int32_t *scores = (volatile int32_t*)FC_OUT_BASE;
    int64_t total = 0;
    for (int i = 0; i < NUM_CLASSES; i++) {
        if (scores[i] > 0) total += scores[i];
    }
    if (total == 0) return 0;
    int64_t val = scores[cls_idx];
    if (val <= 0) return 0;
    return (uint8_t)(val * 100 / total);
}

/* ============================================================
 * HDMI Overlay 업데이트
 * ============================================================ */
extern void overlay_draw_rect(int x0, int y0, int w, int h,
                               uint8_t r, uint8_t g, uint8_t b);

static void update_overlay(int cls_result, uint8_t conf,
                            float fps, uint32_t cnn_us) {
    /* ROI 박스 색상: Confidence에 따라 녹색~적색 */
    uint8_t r = (conf < 70) ? 255 : 0;
    uint8_t g = (conf >= 70) ? 255 : 0;
    uint8_t b = 0;

    /* ROI 사각형 그리기 */
    overlay_draw_rect(ROI_X0, ROI_Y0, ROI_SIZE, ROI_SIZE, r, g, b);

    /* FPS 표시 (우상단, 비트맵 폰트 없이 간단 구현) */
    /* 실제 비트맵 폰트는 Ch21에서 구현 */
    (void)fps;      /* 사용됨 */
    (void)cnn_us;   /* 사용됨 */
    (void)cls_result;

    /* Overlay DDR 동기화 */
    Xil_DCacheFlushRange(OVERLAY_BASE, OVERLAY_SIZE);
}

/* ============================================================
 * 오류 복구 — CNN 소프트 리셋
 * ============================================================ */
static int safe_cnn_run(void) {
    static int retry = 0;
    int ret = cnn_run_and_wait();

    if (ret != XST_SUCCESS) {
        retry++;
        LOG_ERR("CNN 실행 실패 (%d/3)", retry);
        /* 소프트 리셋 */
        cnn_write_reg(CNN_REG_CTRL, CNN_CTRL_RESET);
        for (volatile int i = 0; i < 10000; i++);
        cnn_write_reg(CNN_REG_CTRL, 0x00);
        if (retry >= 3) {
            LOG_ERR("CNN 3회 연속 실패 — 시스템 정지");
            while (1);
        }
        return XST_FAILURE;
    }
    retry = 0;
    return XST_SUCCESS;
}

/* ============================================================
 * Bare-metal Main Loop
 * ============================================================ */
static uint8_t  s_gray[CNN_IN_SIZE * CNN_IN_SIZE];     /* 28×28 uint8 */
static int8_t   s_cnn_in[CNN_IN_SIZE * CNN_IN_SIZE];   /* 28×28 int8 (quantized) */

int main_loop_run(void) {
    int frame_cnt  = 0;
    int cls_result = 0;
    uint8_t conf   = 0;

    LOG_INFO("Main Loop 시작 (ROI=%d×%d, CNN=%d×%d)",
             ROI_SIZE, ROI_SIZE, CNN_IN_SIZE, CNN_IN_SIZE);

    while (1) {
        uint64_t t_frame_start = gt_read();

        /* -----------------------------------------------
         * 단계 1: 새 Frame 도착 대기
         * ----------------------------------------------- */
        int frame_idx = wait_for_new_frame();
        if (frame_idx < 0) {
            LOG_ERR("Frame 타임아웃 — VDMA 점검 필요");
            continue;
        }
        uint64_t t_roi_start = gt_read();

        /* -----------------------------------------------
         * 단계 2~3: ROI 추출 + Resize + Grayscale
         * ----------------------------------------------- */
        extract_roi_grayscale(frame_idx, s_gray);
        uint32_t roi_us = us_since(t_roi_start);

        /* -----------------------------------------------
         * 단계 4: INT8 Quantization → CNN Input Buffer
         * ----------------------------------------------- */
        quantize_to_cnn_input(s_gray,
                               (int8_t*)CNN_INPUT_BASE);

        /* Cache Flush: PS 쓰기 데이터를 DDR에 반영 */
        Xil_DCacheFlushRange(CNN_INPUT_BASE, CNN_INPUT_BYTES);

        uint64_t t_cnn_start = gt_read();

        /* -----------------------------------------------
         * 단계 5: DMA MM2S + CNN 실행 + DMA S2MM
         * ----------------------------------------------- */
        if (dma_send_to_cnn(CNN_INPUT_BASE, CNN_INPUT_BYTES) != XST_SUCCESS) {
            LOG_ERR("DMA MM2S 실패 — 프레임 %d 스킵", frame_cnt);
            continue;
        }

        if (safe_cnn_run() != XST_SUCCESS) {
            continue;   /* 재시도 또는 정지 처리됨 */
        }

        if (dma_recv_from_cnn(CNN_OUTPUT_BASE, CONV_OUT_BYTES) != XST_SUCCESS) {
            LOG_ERR("DMA S2MM 실패 — 프레임 %d 스킵", frame_cnt);
            continue;
        }

        uint32_t cnn_us = us_since(t_cnn_start);

        /* Cache Invalidate: DMA 결과 캐시 무효화 */
        Xil_DCacheInvalidateRange(CNN_OUTPUT_BASE, CONV_OUT_BYTES);
        Xil_DCacheInvalidateRange(FC_OUT_BASE, FC_OUT_BYTES);

        /* -----------------------------------------------
         * 단계 6: Argmax → 분류 결과
         * ----------------------------------------------- */
        cls_result = argmax_fc_out();
        conf = confidence_percent(cls_result);

        /* -----------------------------------------------
         * 단계 7: HDMI Overlay 업데이트
         * ----------------------------------------------- */
        uint64_t t_overlay_start = gt_read();
        float fps = fps_get();
        update_overlay(cls_result, conf, fps, cnn_us);
        uint32_t overlay_us = us_since(t_overlay_start);

        /* -----------------------------------------------
         * 단계 8: FPS 갱신
         * ----------------------------------------------- */
        uint32_t frame_us = us_since(t_frame_start);
        fps_update(frame_us);
        frame_cnt++;

        /* -----------------------------------------------
         * 단계 9: UART 출력 (LOG_INTERVAL 프레임마다)
         * ----------------------------------------------- */
        if (frame_cnt % LOG_INTERVAL == 0) {
            xil_printf(
                "프레임%5d: ROI=%4uus CNN=%5uus Ovl=%4uus "
                "FPS=%3d.%d 결과=Class:%d Conf:%d%%\r\n",
                frame_cnt,
                roi_us, cnn_us, overlay_us,
                (int)fps_get(), (int)(fps_get() * 10) % 10,
                cls_result, conf
            );
        }
    }
    /* 도달 불가 */
    return 0;
}
