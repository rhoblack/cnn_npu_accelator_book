/**
 * @file    cnn_result.c
 * @brief   CNN 결과 해석 구현
 * @book    3권 임베디드 비전 CNN NPU 통합 프로젝트
 * @chapter Ch18. CNN 결과 해석
 */

#include "cnn_result.h"
#include <limits.h>   /* INT32_MIN */

/* ============================================================
 *  LED 레지스터 접근
 * ============================================================ */
#define GPIO_LED_DATA (*((volatile uint32_t*)(GPIO_LED_BASE + 0x00U)))
#define GPIO_LED_TRI  (*((volatile uint32_t*)(GPIO_LED_BASE + 0x04U)))

/* ============================================================
 *  내부 상태
 * ============================================================ */
static int       g_last_label  = -1;
static uint32_t  g_print_count = 0U;
static cnn_stats_t g_stats     = {0U, 0U, 0U, 0ULL};

/* ============================================================
 *  Score 읽기
 * ============================================================ */

void cnn_read_scores(int32_t *scores, uint32_t num_cls)
{
    /* 추가 Cache Invalidate (보험) */
    Xil_DCacheInvalidateRange((UINTPTR)DDR_CNN_OUTPUT_BASE,
                              CNN_OUTPUT_BUF_SIZE);

    const volatile int32_t *src =
        (const volatile int32_t*)DDR_CNN_OUTPUT_BASE;

    for (uint32_t i = 0U; i < num_cls; i++) {
        scores[i] = src[i];
    }
}

void cnn_print_scores(const int32_t *scores, uint32_t num_cls)
{
    xil_printf("[SCORES]");
    for (uint32_t i = 0U; i < num_cls; i++) {
        xil_printf(" C%u:%d", (unsigned)i, (int)scores[i]);
    }
    xil_printf("\r\n");
}

/* ============================================================
 *  Argmax
 * ============================================================ */

int cnn_argmax(const int32_t *scores, uint32_t num_cls)
{
    int     best_idx   = 0;
    int32_t best_score = scores[0];

    for (uint32_t i = 1U; i < num_cls; i++) {
        if (scores[i] > best_score) {
            best_score = scores[i];
            best_idx   = (int)i;
        }
    }
    return best_idx;
}

/* ============================================================
 *  Confidence
 * ============================================================ */

uint8_t cnn_confidence_approx(const int32_t *scores,
                               uint32_t num_cls,
                               int best_idx)
{
    int32_t best  = scores[best_idx];
    int64_t total = 0LL;

    for (uint32_t i = 0U; i < num_cls; i++) {
        if (scores[i] > 0) {
            total += (int64_t)scores[i];
        }
    }

    if (total <= 0LL || best <= 0) {
        return 0U;
    }

    uint8_t conf = (uint8_t)(((int64_t)best * 100LL) / total);
    return (conf > 100U) ? 100U : conf;
}

uint8_t cnn_confidence_margin(const int32_t *scores,
                               uint32_t num_cls,
                               int best_idx)
{
    int32_t best   = scores[best_idx];
    int32_t second = INT32_MIN;

    for (uint32_t i = 0U; i < num_cls; i++) {
        if ((int)i != best_idx && scores[i] > second) {
            second = scores[i];
        }
    }

    if (best <= second || second < 0 || best <= 0) {
        return 0U;
    }

    int32_t margin = best - second;
    uint8_t conf   = (uint8_t)(((int64_t)margin * 100LL) / (int64_t)best);
    return (conf > 100U) ? 100U : conf;
}

/* ============================================================
 *  UART 출력
 * ============================================================ */

void cnn_print_result(uint32_t frame_id, int label,
                      uint8_t confidence, const int32_t *scores)
{
    xil_printf("[CNN] frame=%u class=%d conf=%u%%\r\n",
               frame_id, label, (unsigned)confidence);
    cnn_print_scores(scores, NUM_CLASSES);
}

void cnn_print_result_throttled(uint32_t frame_id,
                                int label, uint8_t confidence)
{
    int class_changed = (label != g_last_label);
    int interval_hit  = ((g_print_count % PRINT_INTERVAL) == 0U);

    if (class_changed || interval_hit) {
        xil_printf("[CNN] frame=%u class=%d conf=%u%% %s\r\n",
                   frame_id, label, (unsigned)confidence,
                   class_changed ? "NEW" : "");
        g_last_label = label;
    }
    g_print_count++;
}

/* ============================================================
 *  LED
 * ============================================================ */

void led_init(void)
{
    GPIO_LED_TRI  = 0x00U;
    GPIO_LED_DATA = 0x00U;
}

void led_show_class(int label)
{
    GPIO_LED_DATA = (uint32_t)(label & 0x0FU);
}

void led_show_confidence(int label, uint8_t confidence)
{
    if (confidence >= 80U) {
        led_show_class(label);
    } else if (confidence >= 50U) {
        GPIO_LED_DATA = (uint32_t)(label & 0x07U);
    } else {
        static uint8_t blink = 0U;
        blink ^= 0x0FU;
        GPIO_LED_DATA = blink;
    }
}

/* ============================================================
 *  통계
 * ============================================================ */

void cnn_update_stats(int predicted, int ground_truth, uint8_t conf)
{
    g_stats.total++;
    g_stats.conf_sum += (uint64_t)conf;

    if (predicted == ground_truth) {
        g_stats.correct++;
    } else {
        g_stats.wrong++;
        xil_printf("[WRONG] pred=%d gt=%d\r\n", predicted, ground_truth);
    }
}

void cnn_print_stats(void)
{
    if (g_stats.total == 0U) {
        xil_printf("[STATS] no data\r\n");
        return;
    }
    uint32_t acc      = (g_stats.correct * 100U) / g_stats.total;
    uint32_t avg_conf = (uint32_t)(g_stats.conf_sum / g_stats.total);
    xil_printf("[STATS] total=%u correct=%u acc=%u%% avg_conf=%u%%\r\n",
               g_stats.total, g_stats.correct, acc, avg_conf);
}

void cnn_reset_stats(void)
{
    g_stats.total    = 0U;
    g_stats.correct  = 0U;
    g_stats.wrong    = 0U;
    g_stats.conf_sum = 0ULL;
}
