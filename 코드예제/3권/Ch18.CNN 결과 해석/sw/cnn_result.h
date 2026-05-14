/**
 * @file    cnn_result.h
 * @brief   CNN Accelerator 출력 해석 — Argmax, Confidence, UART/LED 출력
 * @book    3권 임베디드 비전 CNN NPU 통합 프로젝트
 * @chapter Ch18. CNN 결과 해석
 */

#ifndef CNN_RESULT_H
#define CNN_RESULT_H

#include <stdint.h>
#include "xil_cache.h"
#include "xil_printf.h"

/* ============================================================
 *  상수
 * ============================================================ */
#define NUM_CLASSES          10U
#define CNN_OUTPUT_BUF_SIZE  64U
#ifndef DDR_CNN_OUTPUT_BASE
#define DDR_CNN_OUTPUT_BASE  0x22000000U
#endif

/* LED 주소 */
#define GPIO_LED_BASE        0x41200000U

/* 출력 간격 */
#define PRINT_INTERVAL       10U

/* ============================================================
 *  통계 구조체
 * ============================================================ */
typedef struct {
    uint32_t total;
    uint32_t correct;
    uint32_t wrong;
    uint64_t conf_sum;
} cnn_stats_t;

/* ============================================================
 *  공개 API
 * ============================================================ */

/** Output Buffer에서 Score 읽기 */
void cnn_read_scores(int32_t *scores, uint32_t num_cls);

/** Argmax — 최고 Score 인덱스 반환 */
int cnn_argmax(const int32_t *scores, uint32_t num_cls);

/** Confidence 근사 (비율, 0~100) */
uint8_t cnn_confidence_approx(const int32_t *scores,
                               uint32_t num_cls, int best_idx);

/** Confidence (Max-vs-2nd margin, 0~100) */
uint8_t cnn_confidence_margin(const int32_t *scores,
                               uint32_t num_cls, int best_idx);

/** UART 전체 결과 출력 */
void cnn_print_result(uint32_t frame_id, int label,
                      uint8_t confidence, const int32_t *scores);

/** UART 결과 출력 (간격 제어) */
void cnn_print_result_throttled(uint32_t frame_id,
                                int label, uint8_t confidence);

/** LED 초기화 */
void led_init(void);

/** LED에 클래스 번호 표시 (2진수) */
void led_show_class(int label);

/** LED에 Confidence 포함 표시 */
void led_show_confidence(int label, uint8_t confidence);

/** 통계 업데이트 */
void cnn_update_stats(int predicted, int ground_truth, uint8_t conf);

/** 통계 출력 */
void cnn_print_stats(void);

/** 통계 초기화 */
void cnn_reset_stats(void);

/** Score 배열 UART 출력 */
void cnn_print_scores(const int32_t *scores, uint32_t num_cls);

#endif /* CNN_RESULT_H */
