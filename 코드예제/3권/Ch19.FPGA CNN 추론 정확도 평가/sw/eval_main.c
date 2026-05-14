/**
 * @file    eval_main.c
 * @brief   Part 4 종합 평가 — 100장 배치 정확도 측정
 * @book    3권 임베디드 비전 CNN NPU 통합 프로젝트
 * @chapter Ch19. FPGA CNN 추론 정확도 평가
 *
 * 빌드:
 *   test_dataset.h가 같은 디렉토리에 있어야 함
 *   (python accuracy_eval.py --gen-dataset 으로 생성)
 */

#include "cnn_input_buf.h"
#include "axi_dma.h"
#include "cnn_ctrl.h"
#include "cnn_result.h"
#include "test_dataset.h"   /* test_images[TEST_N][784], ground_truth[TEST_N] */

/* 학습된 Weight (별도 헤더 또는 배열) */
/* extern const int8_t trained_weights_int8[]; */
/* extern const uint32_t WEIGHT_BYTES; */

/**
 * @brief Part 4 통합 평가 메인
 */
int eval_main(void)
{
    int32_t scores[10];
    int pred, ret;

    xil_printf("\r\n===== Part 4 CNN 추론 정확도 평가 =====\r\n");
    xil_printf("테스트 샘플: %d장\r\n", TEST_N);

    /* --- 초기화 --- */
    cnn_input_buf_init();
    if (cnn_input_buf_selftest() != 0) {
        xil_printf("[FAIL] buf selftest\r\n");
        return -1;
    }
    if (dma_init() != 0) {
        xil_printf("[FAIL] dma init\r\n");
        return -1;
    }
    /* cnn_load_weights(trained_weights_int8, WEIGHT_BYTES); */
    led_init();
    cnn_reset_stats();

    xil_printf("[INIT] 완료\r\n\r\n");

    /* --- 배치 추론 루프 --- */
    for (int i = 0; i < TEST_N; i++) {
        /* Buffer에 기록 */
        if (cnn_input_buf_write(test_images[i], (uint32_t)i) != 0) {
            xil_printf("[EVAL] buf write fail at i=%d\r\n", i);
            continue;
        }

        /* 추론 */
        ret = cnn_run_inference(
            cnn_input_buf_get_read_addr(),
            DDR_CNN_OUTPUT_BASE);

        if (ret != 0) {
            xil_printf("[EVAL] inference fail at i=%d: %d\r\n", i, ret);
            cnn_input_buf_swap();
            continue;
        }

        /* 결과 읽기 */
        cnn_read_scores(scores, 10);
        pred = cnn_argmax(scores, 10);
        uint8_t conf = cnn_confidence_approx(scores, 10, pred);

        /* Python 비교용 CSV 출력 */
        eval_print_csv((uint32_t)i, scores, ground_truth[i]);

        /* 통계 업데이트 */
        cnn_update_stats(pred, ground_truth[i], conf);

        /* LED: 현재 분류 결과 */
        led_show_class(pred);

        /* 진행 상황 */
        if (((i + 1) % 10) == 0) {
            cnn_print_stats();
        }

        cnn_input_buf_swap();
    }

    /* --- 최종 보고 --- */
    xil_printf("\r\n===== 최종 결과 =====\r\n");
    cnn_print_stats();
    xil_printf("=============================\r\n");

    return 0;
}

/**
 * @brief Score CSV 출력 (Python accuracy_eval.py와 연동)
 */
void eval_print_csv(uint32_t sample_id,
                    const int32_t *scores,
                    int label)
{
    xil_printf("EVAL,%u,%d", sample_id, label);
    for (uint32_t i = 0U; i < 10U; i++) {
        xil_printf(",%d", (int)scores[i]);
    }
    xil_printf("\r\n");
}
