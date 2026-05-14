/*
 * video_info.c
 * 영상 파라미터 정보를 UART로 출력하는 유틸리티 함수
 * 1권 Chapter 17 -- 영상 데이터 흐름
 *
 * 빌드: Vitis 2022.2, Standalone BSP
 * 의존성: video_config.h, xil_printf.h
 */

#include "xil_printf.h"
#include "video_config.h"

/*
 * print_video_info()
 * 현재 선택된 해상도의 파라미터를 UART로 출력한다.
 */
void print_video_info(void)
{
    xil_printf("=== Video System Info ===\r\n");
    xil_printf("Resolution : %d x %d\r\n",
               (int)VID_H_ACTIVE, (int)VID_V_ACTIVE);
    xil_printf("Frame size : %u bytes (%u KB)\r\n",
               (unsigned)VID_FRAME_BYTES,
               (unsigned)(VID_FRAME_BYTES / 1024));
    xil_printf("Bandwidth  : %llu bytes/sec  (%llu MB/s)\r\n",
               (unsigned long long)VID_BANDWIDTH_BPS,
               (unsigned long long)(VID_BANDWIDTH_BPS / (1024ULL * 1024ULL)));
    xil_printf("FrameBuf0  : 0x%08X\r\n", (unsigned)FRAME_BUF_BASE_0);
    xil_printf("FrameBuf1  : 0x%08X\r\n", (unsigned)FRAME_BUF_BASE_1);
    xil_printf("PixelClock : %lu Hz\r\n",  (unsigned long)VID_PIXEL_CLK);
}

/*
 * main() 사용 예시 (단독 테스트 시)
 */
int main(void)
{
    print_video_info();
    return 0;
}
