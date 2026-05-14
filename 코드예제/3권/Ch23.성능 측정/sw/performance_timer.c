/**
 * performance_timer.c
 * Ch23. 성능 측정 — Zynq-7020 Global Timer 기반 성능 측정 구현
 *
 * 빌드 요구사항:
 *   - Xilinx Standalone BSP (xtime_l, xil_printf, xil_cache)
 *   - Vivado/Vitis 2020.2 이상
 *   - Zybo Z7-20 (Zynq-7020)
 */

#include "performance_timer.h"
#include "xaxidma.h"      /* axi_dma_mm2s_blocking 가정 */

/* ─── 전역 성능 데이터 인스턴스 ─────────────────────────────── */
PerfData g_perf;

/* ─── 채널 이름 (출력용) ────────────────────────────────────── */
static const char* ch_names[PERF_NUM_CHANNELS] = {
    "Frame Total",
    "ROI+Preprocess",
    "DMA Input(MM2S)",
    "CNN Core",
    "DMA Output(S2MM)",
    "Overlay",
    "VDMA Frame"
};

/* ─── 초기화 ────────────────────────────────────────────────── */
void perf_timer_init(void) {
    perf_reset_all();
    xil_printf("[PERF] Performance timer initialized.\r\n");
    xil_printf("[PERF] COUNTS_PER_SECOND = %llu\r\n",
               (unsigned long long)COUNTS_PER_SECOND);
    xil_printf("[PERF] Timer resolution  = %.2f ns\r\n",
               1e9 / (double)COUNTS_PER_SECOND);
}

void perf_reset_channel(int ch) {
    if (ch < 0 || ch >= PERF_NUM_CHANNELS) return;
    g_perf.ch[ch].sum_us = 0.0;
    g_perf.ch[ch].min_us = 1e12;   /* 매우 큰 값으로 초기화 */
    g_perf.ch[ch].max_us = 0.0;
    g_perf.ch[ch].count  = 0;
    g_perf.ch[ch].t_start = 0;
}

void perf_reset_all(void) {
    for (int i = 0; i < PERF_NUM_CHANNELS; i++) {
        perf_reset_channel(i);
    }
    g_perf.processed_frames = 0;
    g_perf.skipped_frames   = 0;
    g_perf.actual_fps       = 0.0;
}

/* ─── 통계 접근자 ───────────────────────────────────────────── */
double perf_get_avg_us(int ch) {
    if (g_perf.ch[ch].count == 0) return 0.0;
    return g_perf.ch[ch].sum_us / (double)g_perf.ch[ch].count;
}

/* ─── 채널별 출력 ───────────────────────────────────────────── */
void perf_print_channel(int ch, const char* name) {
    if (g_perf.ch[ch].count == 0) {
        xil_printf("  %-18s: no data\r\n", name);
        return;
    }
    double avg = perf_get_avg_us(ch);
    xil_printf("  %-18s: avg=%7.1f us, min=%7.1f us, max=%7.1f us  (N=%u)\r\n",
               name, avg,
               g_perf.ch[ch].min_us,
               g_perf.ch[ch].max_us,
               g_perf.ch[ch].count);
}

/* ─── 전체 성능 보고서 ──────────────────────────────────────── */
void perf_print_report(void) {
    double avg_frame_us = perf_get_avg_us(PERF_CH_FRAME_TOTAL);
    double fps_theory = (avg_frame_us > 0.0) ? (1e6 / avg_frame_us) : 0.0;

    xil_printf("\r\n");
    xil_printf("============================================\r\n");
    xil_printf("  CNN Accelerator Performance Report\r\n");
    xil_printf("  Model : MNIST 28x28, Conv1 (3x3 x8)\r\n");
    xil_printf("  Board : Zybo Z7-20\r\n");
    xil_printf("============================================\r\n");
    xil_printf("[Latency Breakdown]\r\n");

    for (int i = 0; i < PERF_NUM_CHANNELS; i++) {
        perf_print_channel(i, ch_names[i]);
    }

    xil_printf("\r\n[FPS]\r\n");
    xil_printf("  Theoretical FPS : %.2f fps  (1/avg_frame_lat)\r\n",
               fps_theory);
    xil_printf("  Actual FPS      : %.2f fps\r\n", g_perf.actual_fps);
    xil_printf("\r\n[Frames]\r\n");
    xil_printf("  Processed       : %u\r\n", g_perf.processed_frames);
    xil_printf("  Skipped         : %u\r\n", g_perf.skipped_frames);

    /* CNN Throughput 계산 (MNIST 28x28, Conv1 3x3 x8) */
    if (g_perf.actual_fps > 0.0) {
        double total_macs = 28.0 * 28.0 * 1.0 * 3.0 * 3.0 * 8.0; /* 56448 */
        double throughput = total_macs * g_perf.actual_fps / 1e6;
        xil_printf("\r\n[Throughput]\r\n");
        xil_printf("  CNN Core        : %.3f MMAC/s\r\n", throughput);
        xil_printf("  Pixel/s         : %.1f kpix/s\r\n",
                   784.0 * g_perf.actual_fps / 1e3);
    }

    xil_printf("============================================\r\n\r\n");
}

/* ─── DMA 대역폭 벤치마크 ───────────────────────────────────── */
/**
 * perf_measure_dma_bandwidth
 *   AXI DMA MM2S 방향의 대역폭을 여러 크기에 대해 측정한다.
 *   base_addr : 측정에 사용할 DDR 주소 (캐시 플러시 필요)
 *   max_size  : 최대 전송 크기 (bytes)
 */
void perf_measure_dma_bandwidth(u32 base_addr, u32 max_size) {
    /* 측정할 크기 목록 */
    const u32 sizes[] = {256, 784, 1024, 4096, 16384, 65536};
    const int n = sizeof(sizes) / sizeof(sizes[0]);
    double cps_us = (double)COUNTS_PER_SECOND / 1e6;

    xil_printf("\r\n=== DMA Bandwidth Benchmark ===\r\n");
    xil_printf("%-12s  %-12s  %-14s\r\n",
               "Size(B)", "Time(us)", "BW(MB/s)");
    xil_printf("--------------------------------------------\r\n");

    for (int i = 0; i < n; i++) {
        u32 sz = sizes[i];
        if (sz > max_size) break;

        /* 캐시 플러시: DMA가 DDR에서 직접 읽도록 보장 */
        Xil_DCacheFlushRange(base_addr, sz);

        XTime t0, t1;
        XTime_GetTime(&t0);

        /*
         * 실제 구현에서는 axi_dma_mm2s_blocking(base_addr, sz)를 호출.
         * 여기서는 더미 루프로 대체 (실제 환경에서 교체 필요).
         * volatile을 사용하여 컴파일러 최적화 방지.
         */
        volatile u8* src = (volatile u8*)base_addr;
        volatile u32 dummy = 0;
        for (u32 j = 0; j < sz; j += 4) {
            dummy += *(volatile u32*)(src + j);
        }
        (void)dummy;

        XTime_GetTime(&t1);

        double elapsed_us = (double)(t1 - t0) / cps_us;
        double bw_mbps = (elapsed_us > 0) ? ((double)sz / elapsed_us) : 0.0;

        xil_printf("%-12u  %-12.2f  %-14.2f\r\n", sz, elapsed_us, bw_mbps);
    }
    xil_printf("=======================================\r\n\r\n");
}

/* ─── FPS 측정 루프 (10초 기준) ─────────────────────────────── */
/**
 * perf_run_fps_benchmark
 *   duration_sec 동안 실제 프레임을 처리하며 FPS를 측정한다.
 *   process_frame_cb: 한 프레임 처리 콜백 함수 포인터
 *   wait_frame_cb  : 새 프레임 대기 콜백 함수 포인터
 */
void perf_run_fps_benchmark(
    int duration_sec,
    void (*process_frame_cb)(void),
    void (*wait_frame_cb)(void))
{
    if (!process_frame_cb || !wait_frame_cb) return;

    XTime t_start, t_now;
    u32 frame_count = 0;
    double cps = (double)COUNTS_PER_SECOND;

    /* Warm-up: 처음 10 프레임은 버림 */
    xil_printf("[PERF] Warming up (%d frames)...\r\n", 10);
    for (int i = 0; i < 10; i++) {
        wait_frame_cb();
        process_frame_cb();
    }

    /* 실제 측정 시작 */
    xil_printf("[PERF] Measuring FPS for %d seconds...\r\n", duration_sec);
    perf_reset_all();
    XTime_GetTime(&t_start);

    double elapsed = 0.0;
    do {
        wait_frame_cb();

        PERF_START(PERF_CH_FRAME_TOTAL);
        process_frame_cb();
        PERF_STOP(PERF_CH_FRAME_TOTAL);

        frame_count++;
        g_perf.processed_frames++;

        XTime_GetTime(&t_now);
        elapsed = (double)(t_now - t_start) / cps;
    } while (elapsed < (double)duration_sec);

    g_perf.actual_fps = (double)frame_count / elapsed;
    xil_printf("[PERF] FPS measurement done: %.2f fps\r\n", g_perf.actual_fps);
}
