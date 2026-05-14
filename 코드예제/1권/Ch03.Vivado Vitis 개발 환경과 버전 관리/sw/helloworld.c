/* helloworld.c
 * 1권 Chapter 3 — 첫 번째 Hello World 프로그램
 * Vivado 2022.2 + Vitis 2022.2 + Zybo Z7-20 기준
 * 빌드 구성: Standalone BSP, ARM Cortex-A9 Release 모드
 *
 * 빌드 방법:
 *   1. Vivado에서 PS-only 프로젝트 생성 후 XSA export
 *   2. Vitis에서 Application Project 생성 (Standalone BSP)
 *   3. 이 파일로 자동 생성된 helloworld.c 교체
 *   4. Build → Run (보드 연결 필요)
 *
 * UART 출력 확인:
 *   Tera Term 또는 PuTTY: COM포트, 115200 bps, 8-N-1
 */

#include "xil_printf.h"   /* Xilinx 경량 printf — 부동소수점 미지원 */
#include "sleep.h"        /* usleep, sleep 함수 */
#include "xil_types.h"    /* u8, u16, u32, u64 타입 정의 */
#include "xparameters.h"  /* PS 주소/파라미터 자동 생성 헤더 */

int main(void)
{
    /* ---------------------------------------------------------
     * 부팅 배너 출력
     * xil_printf는 표준 printf보다 가볍지만 %f, %e 미지원.
     * 정수를 출력할 때는 %d, %u, %x 사용.
     * --------------------------------------------------------- */
    xil_printf("===================================\r\n");
    xil_printf("  Hello, Zybo Z7-20!\r\n");
    xil_printf("  Chapter 3 환경 검증 프로그램\r\n");
    xil_printf("===================================\r\n");

    /* ---------------------------------------------------------
     * 빌드 타임스탬프 출력 (컴파일러 매크로 활용)
     * __DATE__, __TIME__ 은 컴파일 시점의 날짜/시간으로 대체됨.
     * --------------------------------------------------------- */
    xil_printf("Build: %s %s\r\n", __DATE__, __TIME__);

    /* ---------------------------------------------------------
     * PS 동작 주파수 확인
     * XPAR_CPU_CORE_CLOCK_FREQ_HZ 는 BSP가 xparameters.h에
     * 자동으로 정의하는 매크로. 단위: Hz.
     * --------------------------------------------------------- */
    xil_printf("CPU Clock: %u Hz\r\n",
               (unsigned int)XPAR_CPU_CORE_CLOCK_FREQ_HZ);

    /* ---------------------------------------------------------
     * 1초 간격으로 카운터 출력 — UART 통신 안정성 확인용
     * --------------------------------------------------------- */
    xil_printf("카운터 루프 시작 (Ctrl+C 로 강제 종료):\r\n");
    u32 count = 0;
    while (1) {
        xil_printf("count = %u\r\n", count);
        count++;
        sleep(1);           /* 1초 대기 (PS Timer 사용) */
    }

    /* 여기는 도달하지 않음 */
    return 0;
}
