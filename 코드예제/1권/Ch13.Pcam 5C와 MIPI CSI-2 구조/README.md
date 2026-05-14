# Ch13. Pcam 5C와 MIPI CSI-2 구조 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/ov5640_drv.c` | OV5640 이미지 센서 I2C 드라이버 (소프트 리셋, Chip ID, 720p 초기화) |
| `python/mipi_bandwidth_calc.py` | MIPI CSI-2 대역폭 계산기 (해상도/포맷/Lane별 D-PHY 요구량 분석) |

## 빌드 방법

### sw/ov5640_drv.c (Vitis Bare-metal)

1. Vitis -> New Application Project (Standalone BSP)
2. `ov5640_drv.c`를 프로젝트에 추가
3. BSP 의존성: `xiicps.h` (Standalone BSP에 포함)
4. Block Design에 PS I2C0가 활성화되어 있어야 함 (Zybo Z7-20 보드 프리셋 적용 시 자동)
5. Build -> Run (Pcam 5C 연결, UART 터미널 115200 baud)

### python/mipi_bandwidth_calc.py

```powershell
cd python
python mipi_bandwidth_calc.py
```

## 예상 UART 출력 (ov5640_drv.c)

```
=== OV5640 Pcam 5C 초기화 테스트 ===
[OV5640] I2C 초기화 완료 (클록 100000 Hz)
[OV5640] Chip ID: 0x5640 (정상)
[OV5640] 720p 60fps 초기화 시작...
[OV5640] 초기화 완료 (19개 레지스터 설정)
=== 초기화 성공! MIPI CSI-2 스트림 시작됨 ===
```

## 예상 Python 출력 (mipi_bandwidth_calc.py, 일부)

```
해상도           FPS 포맷     Lane    픽셀BW    Lane BW   DPHY CLK  가능여부
640x480           60 YUV422      1   221Mbps   265Mbps    133MHz       OK
1280x720          60 YUV422      2   884Mbps   530Mbps    265MHz       OK
1920x1080         60 YUV422      2  1990Mbps  1194Mbps    597MHz     OVER

[상세 분석: 1280x720 60fps YUV422 2-lane]
  픽셀 데이터 대역폭   : 884.7 Mbps
  Lane당 비트레이트    : 530.8 Mbps
  D-PHY 클록 주파수    : 265.4 MHz (DDR)
  Zynq-7000 한계 1Gbps/Lane: 충분
```

## OV5640 I2C 통신 구조

```
PS I2C0 (100kHz)
  |
  +-- Write: [ADDR_H][ADDR_L][DATA]  <- 레지스터 쓰기
  +-- Read:  [ADDR_H][ADDR_L] STOP [DATA]  <- 레지스터 읽기
  
OV5640 I2C 슬레이브 주소: 0x3C (7-bit)
Chip ID: 레지스터 0x300A(0x56) + 0x300B(0x40) = 0x5640
```

## 관련 챕터

- Chapter 13: Pcam 5C와 MIPI CSI-2 구조
- Chapter 14: HDMI 출력과 TMDS 구조 (영상 출력 경로)
- Chapter 15: Pcam to HDMI Reference Design (전체 시스템 통합)
- Digilent Reference Design: 전체 OV5640 초기화 테이블 (ov5640_regs 배열)
