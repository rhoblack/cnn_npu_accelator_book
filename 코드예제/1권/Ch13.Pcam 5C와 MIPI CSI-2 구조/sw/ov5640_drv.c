/*
 * ov5640_drv.c
 * OV5640 이미지 센서 I2C 드라이버 (Zynq PS I2C 기반)
 * 1권 Chapter 13 — Pcam 5C와 MIPI CSI-2 구조
 *
 * 기능:
 *   - 소프트 리셋 + 파워다운 시퀀스
 *   - Chip ID 읽기 검증 (0x5640 이어야 함)
 *   - 레지스터 테이블 기반 초기화 (720p 60fps YUV422)
 *   - 단일 레지스터 읽기/쓰기
 *
 * 하드웨어: Zybo Z7-20, Pcam 5C (OV5640), I2C0 (PS I2C, 0xE0004000)
 * 빌드: Vitis 2022.2, Standalone BSP
 * 주의: 전체 초기화 테이블은 Digilent Reference Design의 OV5640.c 참조.
 *       이 파일의 ov5640_720p_60fps[]는 핵심 레지스터만 발췌한 교육용 예제임.
 */

#include "xiicps.h"        /* Zynq IIC PS 드라이버 */
#include "xil_printf.h"
#include "sleep.h"
#include "xparameters.h"
#include <stdint.h>

/* -- 상수 정의 ---------------------------------------------------------------*/
#define IIC_DEVICE_ID       XPAR_XIICPS_0_DEVICE_ID  /* I2C0 */
#define IIC_SCLK_RATE       100000                    /* 100 kHz (Standard Mode) */
#define OV5640_ADDR         0x3C                      /* 7-bit I2C 슬레이브 주소 */

/* OV5640 중요 레지스터 주소 */
#define OV5640_REG_CHIPID_H  0x300A   /* Chip ID 상위 바이트 (기대: 0x56) */
#define OV5640_REG_CHIPID_L  0x300B   /* Chip ID 하위 바이트 (기대: 0x40) */
#define OV5640_REG_SYS_CTRL0 0x3008   /* 시스템 컨트롤: 리셋/파워다운 */

/* SYS_CTRL0 비트 값 */
#define SYSCTL_SOFT_RESET    0x82     /* 비트7=RESET, 비트6=POWER_DOWN */
#define SYSCTL_POWER_DOWN    0x42     /* 비트6=POWER_DOWN */
#define SYSCTL_NORMAL_OP     0x02     /* 정상 동작 모드 */

/* -- 레지스터 테이블 구조체 --------------------------------------------------*/
typedef struct {
    uint16_t addr;
    uint8_t  val;
} OV5640_RegEntry;

/* -- 720p 60fps 초기화 테이블 (핵심 레지스터만 발췌) ------------------------
 * 실제 테이블은 수백 개의 항목으로 구성됨.
 * Digilent Reference Design의 OV5640.c에서 전체 테이블 확인.
 * {0x0000, 0x00}이 종료 마커.
 * ------------------------------------------------------------------------ */
static const OV5640_RegEntry ov5640_720p_60fps[] = {
    /* 시스템 클록 소스 선택 */
    {0x3103, 0x11},  /* SC_CTRL0: SCCB 클록 소스 선택 */
    {0x3008, 0x82},  /* 소프트 리셋 */

    /* PLL 설정 */
    {0x3035, 0x21},  /* PLL 분주비 */
    {0x3036, 0x69},  /* PLL 배수 */
    {0x3C07, 0x08},  /* 50Hz/60Hz 감지 설정 */

    /* 해상도 및 타이밍 설정: 1280x720 */
    {0x3800, 0x00},  /* X start MSB */
    {0x3801, 0x00},  /* X start LSB */
    {0x3802, 0x00},  /* Y start MSB */
    {0x3803, 0xFA},  /* Y start LSB */
    {0x3804, 0x0A},  /* X end MSB */
    {0x3805, 0x3F},  /* X end LSB */
    {0x3806, 0x06},  /* Y end MSB */
    {0x3807, 0xA9},  /* Y end LSB */
    {0x3808, 0x05},  /* 출력 X Width MSB: 0x0500 = 1280 */
    {0x3809, 0x00},  /* 출력 X Width LSB */
    {0x380A, 0x02},  /* 출력 Y Height MSB: 0x02D0 = 720 */
    {0x380B, 0xD0},  /* 출력 Y Height LSB */

    /* CSI-2 출력 포맷 설정 */
    {0x4300, 0x61},  /* 포맷 제어: YUV422 YUYV */
    {0x501F, 0x01},  /* ISP 포맷: YUV */

    /* 마지막: 정상 동작 모드 진입 */
    {0x3008, 0x02},  /* 노말 동작 모드 */

    /* 종료 마커 */
    {0x0000, 0x00}
};

/* -- 전역 인스턴스 -----------------------------------------------------------*/
static XIicPs iic_inst;

/* -- 내부 함수 ---------------------------------------------------------------*/

/*
 * ov5640_write()
 * 단일 레지스터 쓰기: 버스에 [ADDR_H][ADDR_L][DATA] 3바이트 전송
 */
static int ov5640_write(uint16_t reg, uint8_t val)
{
    uint8_t buf[3] = {
        (uint8_t)(reg >> 8),    /* 레지스터 주소 상위 바이트 */
        (uint8_t)(reg & 0xFF),  /* 레지스터 주소 하위 바이트 */
        val                     /* 기록할 데이터 */
    };
    int status = XIicPs_MasterSendPolled(&iic_inst, buf, 3, OV5640_ADDR);
    if (status != XST_SUCCESS) {
        xil_printf("[OV5640] Write 실패: reg=0x%04X val=0x%02X\r\n", reg, val);
        return -1;
    }
    /* I2C 버스 busy 해제 대기 */
    while (XIicPs_BusIsBusy(&iic_inst)) {}
    return 0;
}

/*
 * ov5640_read()
 * 단일 레지스터 읽기:
 *   1) [ADDR_H][ADDR_L] 2바이트 Write (레지스터 주소 설정)
 *   2) 1바이트 Read (데이터 수신)
 */
static int ov5640_read(uint16_t reg, uint8_t *val)
{
    uint8_t addr_buf[2] = {
        (uint8_t)(reg >> 8),
        (uint8_t)(reg & 0xFF)
    };

    /* 레지스터 주소 전송 */
    int status = XIicPs_MasterSendPolled(&iic_inst, addr_buf, 2, OV5640_ADDR);
    if (status != XST_SUCCESS) {
        xil_printf("[OV5640] Read 주소 전송 실패: reg=0x%04X\r\n", reg);
        return -1;
    }
    while (XIicPs_BusIsBusy(&iic_inst)) {}

    /* 데이터 수신 */
    status = XIicPs_MasterRecvPolled(&iic_inst, val, 1, OV5640_ADDR);
    if (status != XST_SUCCESS) {
        xil_printf("[OV5640] Read 데이터 수신 실패: reg=0x%04X\r\n", reg);
        return -1;
    }
    while (XIicPs_BusIsBusy(&iic_inst)) {}
    return 0;
}

/* -- 공개 API ----------------------------------------------------------------*/

/*
 * ov5640_i2c_init()
 * XIicPs 드라이버로 I2C 컨트롤러를 초기화한다.
 * SCLK를 100kHz(Standard Mode)로 설정.
 */
int ov5640_i2c_init(void)
{
    XIicPs_Config *cfg = XIicPs_LookupConfig(IIC_DEVICE_ID);
    if (!cfg) {
        xil_printf("[OV5640] I2C 설정 로드 실패 (IIC_DEVICE_ID=%d)\r\n",
                   IIC_DEVICE_ID);
        return -1;
    }
    if (XIicPs_CfgInitialize(&iic_inst, cfg, cfg->BaseAddress) != XST_SUCCESS) {
        xil_printf("[OV5640] XIicPs_CfgInitialize 실패\r\n");
        return -2;
    }
    XIicPs_SetSClk(&iic_inst, IIC_SCLK_RATE);
    xil_printf("[OV5640] I2C 초기화 완료 (클록 %u Hz)\r\n", IIC_SCLK_RATE);
    return 0;
}

/*
 * ov5640_verify_chip_id()
 * Chip ID 레지스터(0x300A/300B)를 읽어 0x5640인지 검증한다.
 * 카메라가 올바르게 연결되고 전원이 공급됐는지 확인하는 첫 번째 단계.
 */
int ov5640_verify_chip_id(void)
{
    uint8_t id_h, id_l;
    if (ov5640_read(OV5640_REG_CHIPID_H, &id_h) != 0) return -1;
    if (ov5640_read(OV5640_REG_CHIPID_L, &id_l) != 0) return -1;

    uint16_t chip_id = ((uint16_t)id_h << 8) | id_l;
    xil_printf("[OV5640] Chip ID: 0x%04X ", chip_id);

    if (chip_id == 0x5640) {
        xil_printf("(정상)\r\n");
        return 0;
    } else {
        xil_printf("(비정상! 예상: 0x5640)\r\n");
        xil_printf("[HINT] I2C 주소(0x3C), FPC 커넥터 방향, 카메라 전원 확인\r\n");
        return -2;
    }
}

/*
 * ov5640_init_720p_60fps()
 * 레지스터 테이블을 순차로 쓰며 OV5640을 1280x720 60fps YUV422 모드로 초기화.
 */
int ov5640_init_720p_60fps(void)
{
    xil_printf("[OV5640] 720p 60fps 초기화 시작...\r\n");

    /* 소프트 리셋 시퀀스 */
    ov5640_write(OV5640_REG_SYS_CTRL0, SYSCTL_SOFT_RESET);
    usleep(10000);   /* 10 ms: 리셋 안정화 */
    ov5640_write(OV5640_REG_SYS_CTRL0, SYSCTL_POWER_DOWN);
    usleep(5000);    /* 5 ms */

    /* 레지스터 테이블 순차 쓰기 */
    int count = 0;
    for (int i = 0; ov5640_720p_60fps[i].addr != 0x0000; i++) {
        if (ov5640_write(ov5640_720p_60fps[i].addr,
                         ov5640_720p_60fps[i].val) != 0) {
            xil_printf("[OV5640] 초기화 실패: index=%d "
                       "addr=0x%04X val=0x%02X\r\n",
                       i,
                       ov5640_720p_60fps[i].addr,
                       ov5640_720p_60fps[i].val);
            return -1;
        }
        usleep(500);  /* 레지스터 간 0.5 ms 대기 */
        count++;
    }

    xil_printf("[OV5640] 초기화 완료 (%d개 레지스터 설정)\r\n", count);
    return 0;
}

/* -- main -------------------------------------------------------------------*/
int main(void)
{
    xil_printf("=== OV5640 Pcam 5C 초기화 테스트 ===\r\n");

    /* I2C 컨트롤러 초기화 */
    if (ov5640_i2c_init() != 0) {
        xil_printf("[FATAL] I2C 초기화 실패\r\n");
        while (1);
    }

    /* Chip ID 검증 — 카메라 연결 여부 확인 */
    if (ov5640_verify_chip_id() != 0) {
        xil_printf("[FATAL] OV5640 미연결 또는 I2C 오류\r\n");
        xil_printf("[HINT] Pcam 5C FPC 커넥터 방향 및 잠금 상태 확인\r\n");
        while (1);
    }

    /* 720p 60fps 초기화 */
    if (ov5640_init_720p_60fps() != 0) {
        xil_printf("[FATAL] 720p 초기화 실패\r\n");
        while (1);
    }

    xil_printf("=== 초기화 성공! MIPI CSI-2 스트림 시작됨 ===\r\n");
    while (1) {}
    return 0;
}
