/**
 * cnn_driver_skeleton.c
 * =====================
 * 2권 Chapter 3 - PS Bare-metal CNN Driver 스켈레톤
 *
 * 용도:
 *   CNN Accelerator 추론 실행 시퀀스의 전체 구조를 C 의사코드(pseudo code)로 보여준다.
 *   실제 레지스터 주소, DMA API 등의 세부 구현은 Part 7 (Ch32~Ch37)에서 완성한다.
 *
 * 컴파일:
 *   Xilinx Vitis (SDK) Bare-metal 프로젝트에서 사용
 *   BSP 라이브러리: xil_cache.h, xil_io.h, xaxidma.h
 *
 * 실행 흐름:
 *   main() → cnn_accel_init() → cnn_accel_load_weight()
 *          → cnn_accel_run() → cnn_accel_get_result()
 *          → fc_softmax_argmax() → UART 출력
 */

#include <stdint.h>
#include <string.h>
#include <stdio.h>

/* Xilinx BSP 헤더 (실제 Vitis 프로젝트에서 uncomment) */
// #include "xil_cache.h"
// #include "xil_io.h"
// #include "xaxidma.h"
// #include "xparameters.h"

/* ──────────────────────────────────────────────
 * 주소 상수 (Vivado Address Editor에서 확인)
 * ──────────────────────────────────────────────*/

/* CNN Accelerator AXI4-Lite Slave 기주소 */
#define CNN_ACCEL_BASEADDR      0x43C00000UL

/* AXI DMA 기주소 */
#define AXI_DMA_BASEADDR        0x40400000UL

/* DDR 버퍼 주소 (비캐시 영역 또는 캐시 처리 필수) */
#define DDR_INPUT_BASEADDR      0x10000000UL    /* 784 bytes */
#define DDR_WEIGHT_BASEADDR     0x10001000UL    /* 72 bytes */
#define DDR_OUTPUT_BASEADDR     0x10002000UL    /* 1352 bytes */

/* ──────────────────────────────────────────────
 * AXI4-Lite 레지스터 오프셋
 * ──────────────────────────────────────────────*/

#define REG_CTRL                0x00    /* [0]:Start, [1]:SoftReset */
#define REG_STATUS              0x04    /* [0]:Busy, [1]:Done, [2]:Error */
#define REG_INPUT_ADDR          0x08
#define REG_WEIGHT_ADDR         0x0C
#define REG_OUTPUT_ADDR         0x10
#define REG_INPUT_SIZE          0x14    /* [15:8]:H, [7:0]:W */
#define REG_FILTER_CFG          0x18    /* [7:0]:필터수, [15:8]:입력채널수 */
#define REG_SCALE_OUT           0x1C

/* ──────────────────────────────────────────────
 * CNN 가속기 구조체
 * ──────────────────────────────────────────────*/

typedef struct {
    uint32_t  base_addr;        /* AXI4-Lite Slave 기주소 */
    uint32_t  dma_base_addr;    /* AXI DMA 기주소 */
    int8_t   *input_buf;        /* DDR 입력 버퍼 포인터 */
    int8_t   *weight_buf;       /* DDR Weight 버퍼 포인터 */
    int8_t   *output_buf;       /* DDR 출력 버퍼 포인터 */
    uint32_t  input_size;       /* 입력 크기 (bytes) */
    uint32_t  output_size;      /* 출력 크기 (bytes) */
    int       timeout_cycles;   /* 완료 대기 최대 폴링 횟수 */
} CnnAccelDev;

/* ──────────────────────────────────────────────
 * 레지스터 읽기/쓰기 매크로
 * ──────────────────────────────────────────────*/

/* 실제 구현: Xil_Out32 / Xil_In32 사용 */
#define CNN_REG_WRITE(dev, offset, val)   \
    /* Xil_Out32((dev)->base_addr + (offset), (val)) */ \
    (void)0

#define CNN_REG_READ(dev, offset)         \
    /* Xil_In32((dev)->base_addr + (offset)) */ \
    0U

/* ──────────────────────────────────────────────
 * Step 1: 초기화
 * ──────────────────────────────────────────────*/

/**
 * cnn_accel_init() - CNN 가속기 및 AXI DMA 초기화
 *
 * @dev: CNN 가속기 디바이스 구조체 포인터
 * @return: 0 성공, -1 실패
 */
int cnn_accel_init(CnnAccelDev *dev) {
    if (!dev) return -1;

    /* 기주소 설정 */
    dev->base_addr      = CNN_ACCEL_BASEADDR;
    dev->dma_base_addr  = AXI_DMA_BASEADDR;
    dev->input_buf      = (int8_t *)DDR_INPUT_BASEADDR;
    dev->weight_buf     = (int8_t *)DDR_WEIGHT_BASEADDR;
    dev->output_buf     = (int8_t *)DDR_OUTPUT_BASEADDR;
    dev->input_size     = 784;      /* 28*28*1 bytes */
    dev->output_size    = 1352;     /* 13*13*8 bytes */
    dev->timeout_cycles = 100000;   /* 100K 폴링 = 약 1ms @ 100MHz */

    /* Soft Reset */
    CNN_REG_WRITE(dev, REG_CTRL, 0x2);  /* SoftReset = 1 */
    /* 실제 구현: 몇 클럭 후 리셋 해제 */
    CNN_REG_WRITE(dev, REG_CTRL, 0x0);

    /* AXI DMA 초기화 (상세 구현: Part 7 Ch36) */
    /* XAxiDma_Config *dma_cfg = XAxiDma_LookupConfig(XPAR_AXI_DMA_0_DEVICE_ID); */
    /* XAxiDma_CfgInitialize(&axidma, dma_cfg); */

    printf("[CNN Driver] 초기화 완료\n");
    return 0;
}

/* ──────────────────────────────────────────────
 * Step 2: Weight 로드
 * ──────────────────────────────────────────────*/

/**
 * cnn_accel_load_weight() - Weight를 DDR에 저장하고 BRAM에 로드
 *
 * @dev: CNN 가속기 디바이스 구조체 포인터
 * @weight: INT8 Weight 배열 포인터 (cnn_weights.h의 conv_weight)
 * @size: Weight 크기 (bytes): 8*1*3*3 = 72 bytes
 * @return: 0 성공, -1 실패
 */
int cnn_accel_load_weight(CnnAccelDev *dev, const int8_t *weight, uint32_t size) {
    /* DDR의 Weight 버퍼에 복사 */
    memcpy(dev->weight_buf, weight, size);

    /*
     * 방법 1: AXI4-Lite 직접 쓰기 (소용량에 적합)
     * for (int i = 0; i < size; i++) {
     *     Xil_Out8(WEIGHT_BRAM_BASEADDR + i, weight[i]);
     * }
     *
     * 방법 2: AXI DMA로 BRAM에 전송 (교육용으로 방법 1 사용)
     * (상세 구현: Part 7 Ch36)
     */

    /* AXI4-Lite로 Weight BRAM 기주소 설정 */
    CNN_REG_WRITE(dev, REG_WEIGHT_ADDR, DDR_WEIGHT_BASEADDR);

    printf("[CNN Driver] Weight %u bytes 로드 완료\n", size);
    return 0;
}

/* ──────────────────────────────────────────────
 * Step 3~9: CNN 추론 실행
 * ──────────────────────────────────────────────*/

/**
 * cnn_accel_run() - CNN Conv Layer 추론 실행 (Steps 3~9)
 *
 * @dev: CNN 가속기 디바이스 구조체 포인터
 * @input: INT8 입력 이미지 (784 bytes, 28x28 Grayscale)
 * @return: 0 성공, -1 실패, -2 타임아웃
 */
int cnn_accel_run(CnnAccelDev *dev, const int8_t *input) {

    /* ── Step 3: 입력 이미지 DDR 배치 ── */
    memcpy(dev->input_buf, input, dev->input_size);

    /* ── Step 4: Cache Flush (DMA 전송 전 필수) ── */
    /*
     * ARM 캐시에 있는 input_buf 데이터를 DDR에 기록
     * Xil_DCacheFlushRange((INTPTR)dev->input_buf, dev->input_size);
     */
    printf("[CNN Driver] Cache Flush (input: %u bytes)\n", dev->input_size);

    /* ── Step 5: AXI DMA MM2S 시작 ── */
    CNN_REG_WRITE(dev, REG_INPUT_ADDR,  DDR_INPUT_BASEADDR);
    CNN_REG_WRITE(dev, REG_OUTPUT_ADDR, DDR_OUTPUT_BASEADDR);
    CNN_REG_WRITE(dev, REG_INPUT_SIZE,  (28 << 8) | 28);   /* H=28, W=28 */
    CNN_REG_WRITE(dev, REG_FILTER_CFG,  (1  << 8) | 8);    /* CH=1, F=8 */

    /*
     * AXI DMA MM2S 트리거:
     * XAxiDma_SimpleTransfer(&axidma, DDR_INPUT_BASEADDR,
     *                        dev->input_size, XAXIDMA_DMA_TO_DEVICE);
     */
    printf("[CNN Driver] AXI DMA MM2S 시작 (%u bytes)\n", dev->input_size);

    /* ── Step 6: Layer Controller Start 트리거 ── */
    CNN_REG_WRITE(dev, REG_CTRL, 0x1);  /* Start = 1 */
    printf("[CNN Driver] CNN 가속기 Start\n");

    /* ── Step 7~8: Busy/Done Polling ── */
    int timeout = dev->timeout_cycles;
    uint32_t status;

    while (timeout-- > 0) {
        status = CNN_REG_READ(dev, REG_STATUS);

        if (status & 0x4) {
            /* Error 비트 확인 */
            printf("[CNN Driver] 오류 발생! STATUS = 0x%08X\n", status);
            return -1;
        }

        if (status & 0x2) {
            /* Done 비트 확인 */
            printf("[CNN Driver] 완료! STATUS = 0x%08X\n", status);
            break;
        }
    }

    if (timeout <= 0) {
        printf("[CNN Driver] 타임아웃!\n");
        return -2;
    }

    /* ── Step 9: Cache Invalidate (DMA 수신 후 필수) ── */
    /*
     * ARM 캐시를 무효화하여 다음 읽기 시 DDR에서 새 데이터를 가져오게 함
     * Xil_DCacheInvalidateRange((INTPTR)dev->output_buf, dev->output_size);
     */
    printf("[CNN Driver] Cache Invalidate (output: %u bytes)\n", dev->output_size);

    return 0;
}

/* ──────────────────────────────────────────────
 * Step 10: FC Layer + Softmax + Argmax (소프트웨어)
 * ──────────────────────────────────────────────*/

/**
 * fc_softmax_argmax() - FC Layer를 소프트웨어로 실행하고 분류 결과를 반환
 *
 * @conv_out:  Conv+ReLU+MaxPool 출력 (1352 bytes, INT8)
 * @fc_weight: FC Layer Weight (10 × 1352, INT8)
 * @fc_bias:   FC Layer Bias (10개, INT32)
 * @return:    분류 결과 (0~9)
 *
 * 상세 구현: Part 7 Ch34
 */
int fc_softmax_argmax(
    const int8_t *conv_out,
    const int8_t *fc_weight,
    const int32_t *fc_bias
) {
    int32_t fc_out[10] = {0};

    /* ── FC Layer: INT8 행렬-벡터 곱 ── */
    for (int i = 0; i < 10; i++) {
        int32_t sum = fc_bias[i];
        for (int j = 0; j < 1352; j++) {
            sum += (int32_t)fc_weight[i * 1352 + j] * (int32_t)conv_out[j];
        }
        fc_out[i] = sum;
    }

    /* ── Argmax (Softmax 생략 가능, 분류에는 Argmax만 필요) ── */
    int max_idx = 0;
    int32_t max_val = fc_out[0];
    for (int i = 1; i < 10; i++) {
        if (fc_out[i] > max_val) {
            max_val = fc_out[i];
            max_idx = i;
        }
    }

    return max_idx;
}

/* ──────────────────────────────────────────────
 * 메인 함수 (보드 실행 예)
 * ──────────────────────────────────────────────*/

/* 외부 Weight 파일 (cnn_weights.h에서 자동 생성) */
/* #include "cnn_weights.h" */

/* 임시 더미 Weight (컴파일 테스트용) */
static const int8_t dummy_weight[72] = {0};
static const int32_t dummy_bias[8]   = {0};

int main(void) {
    printf("=== 2권 CNN Accelerator Bare-metal Driver ===\n");

    /* 테스트용 더미 입력 이미지 (실제는 UART 또는 SD Card에서 로드) */
    int8_t test_image[784];
    memset(test_image, 0, sizeof(test_image));

    /* CNN 가속기 초기화 */
    CnnAccelDev dev;
    if (cnn_accel_init(&dev) != 0) {
        printf("초기화 실패\n");
        return -1;
    }

    /* Weight 로드 */
    if (cnn_accel_load_weight(&dev, dummy_weight, 72) != 0) {
        printf("Weight 로드 실패\n");
        return -1;
    }

    /* CNN 추론 실행 (PL 가속) */
    if (cnn_accel_run(&dev, test_image) != 0) {
        printf("추론 실패\n");
        return -1;
    }

    /* FC + Argmax (SW) */
    /* int result = fc_softmax_argmax(dev.output_buf, fc_weight, fc_bias); */
    /* printf("분류 결과: %d\n", result); */

    printf("=== 추론 완료 ===\n");
    return 0;
}
