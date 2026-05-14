/**
 * fc_softmax_argmax.c
 * Chapter 34 — FC Layer + Softmax + Argmax PS 구현
 *
 * MNIST 분류를 위한 FC Layer, Softmax, Argmax 완전 구현.
 * PL Conv 가속기 출력(1352 INT8)을 받아 최종 클래스(0~9)를 반환.
 *
 * 빌드: Vitis/SDK 또는 arm-none-eabi-gcc
 * 의존성: math.h (expf 사용)
 */

#include <stdint.h>
#include <string.h>
#include <math.h>
#include "xil_printf.h"

/* MNIST 모델 파라미터 */
#define IN_FEATURES   1352  /* MaxPool 출력: 13×13×8 */
#define NUM_CLASSES   10    /* MNIST 10 클래스 */

/* =========================================================
 * FC Layer — INT8 행렬-벡터 곱
 * y[i] = sum_j(W[i][j] * x[j]) + b[i]
 * ========================================================= */
void fc_forward_int8(const int8_t  *W,       /* [NUM_CLASSES][IN_FEATURES] */
                     const int8_t  *x,       /* [IN_FEATURES] */
                     const int32_t *b,       /* [NUM_CLASSES] */
                     int32_t       *y,       /* [NUM_CLASSES] 출력 */
                     uint32_t       in_feat,
                     uint32_t       out_feat)
{
    for (uint32_t i = 0; i < out_feat; i++) {
        int32_t acc = b[i];  /* 편향 초기값 */
        const int8_t *row = &W[i * in_feat];
        for (uint32_t j = 0; j < in_feat; j++) {
            /* INT8 × INT8 → INT32 누산 (오버플로 방지) */
            acc += (int32_t)row[j] * (int32_t)x[j];
        }
        y[i] = acc;
    }
}

/* =========================================================
 * Softmax — max subtraction trick 적용
 * ========================================================= */
void softmax_float(const int32_t *logits,  /* INT32 logit */
                   float         *probs,   /* 출력 확률 */
                   uint32_t       num_cls)
{
    /* 1단계: 최댓값 (exp 오버플로 방지용) */
    int32_t max_val = logits[0];
    for (uint32_t i = 1; i < num_cls; i++) {
        if (logits[i] > max_val) max_val = logits[i];
    }
    /* 2단계: exp(logit - max) 계산 */
    float exp_sum = 0.0f;
    for (uint32_t i = 0; i < num_cls; i++) {
        probs[i] = expf((float)(logits[i] - max_val));
        exp_sum += probs[i];
    }
    /* 3단계: 정규화 */
    for (uint32_t i = 0; i < num_cls; i++) {
        probs[i] /= exp_sum;
    }
}

/* =========================================================
 * Argmax — 최대 확률 클래스 인덱스 반환
 * ========================================================= */
uint32_t argmax_float(const float *probs, uint32_t num_cls) {
    uint32_t max_idx = 0;
    float    max_val = probs[0];
    for (uint32_t i = 1; i < num_cls; i++) {
        if (probs[i] > max_val) {
            max_val = probs[i];
            max_idx = i;
        }
    }
    return max_idx;
}

/* =========================================================
 * 통합 추론 함수: MaxPool 출력 → 예측 클래스
 * ========================================================= */
/**
 * mnist_classify() — MNIST 분류 완전 파이프라인
 * @pool_out: MaxPool 출력 (INT8, 크기=IN_FEATURES)
 * @W_fc:     FC 가중치 (INT8, [NUM_CLASSES][IN_FEATURES])
 * @b_fc:     FC 편향 (INT32, [NUM_CLASSES])
 * @probs:    출력 확률 버퍼 (float, [NUM_CLASSES]) — NULL 허용
 * 반환: 예측 클래스 (0~9)
 */
uint32_t mnist_classify(const int8_t  *pool_out,
                        const int8_t  *W_fc,
                        const int32_t *b_fc,
                        float         *probs)
{
    int32_t logits[NUM_CLASSES];
    float   probs_local[NUM_CLASSES];
    float   *p = (probs != NULL) ? probs : probs_local;

    /* Step 1: FC Layer (INT8 MVM) */
    fc_forward_int8(W_fc, pool_out, b_fc, logits, IN_FEATURES, NUM_CLASSES);

    /* Step 2: Softmax */
    softmax_float(logits, p, NUM_CLASSES);

    /* Step 3: Argmax */
    uint32_t pred = argmax_float(p, NUM_CLASSES);

    /* 디버그 출력 */
    xil_printf("[FC] Logits: ");
    for (uint32_t i = 0; i < NUM_CLASSES; i++) {
        xil_printf("%d ", (int)logits[i]);
    }
    xil_printf("\r\n");
    xil_printf("[FC] Prediction: %u (confidence: %.2f%%)\r\n",
               pred, (double)(p[pred] * 100.0f));

    return pred;
}

/* =========================================================
 * 검증용: dummy Weight/Bias로 동작 확인
 * ========================================================= */
void test_fc_pipeline(void) {
    /* 간단한 테스트: 클래스 3이 가장 높게 나오도록 설정 */
    static int8_t  test_input[IN_FEATURES];
    static int8_t  test_W[NUM_CLASSES][IN_FEATURES];
    static int32_t test_b[NUM_CLASSES] = {0};
    float probs[NUM_CLASSES];

    /* 입력 초기화 (모두 1) */
    for (uint32_t i = 0; i < IN_FEATURES; i++) test_input[i] = 1;

    /* 가중치: 클래스 3만 양수, 나머지 음수 */
    for (uint32_t c = 0; c < NUM_CLASSES; c++) {
        for (uint32_t j = 0; j < IN_FEATURES; j++) {
            test_W[c][j] = (c == 3) ? 1 : -1;
        }
    }

    uint32_t pred = mnist_classify(test_input,
                                   (const int8_t *)test_W,
                                   test_b, probs);
    xil_printf("[TEST] Expected class: 3, Predicted: %u → %s\r\n",
               pred, (pred == 3) ? "PASS" : "FAIL");
}
