# Ch15. Pcam to HDMI Reference Design 실행 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/vdma_ctrl.h` | AXI VDMA 드라이버 헤더 (하드웨어 파라미터, 함수 선언) |
| `sw/vdma_ctrl.c` | AXI VDMA S2MM/MM2S 초기화 및 상태 출력 |
| `sw/pcam_hdmi_main.c` | Reference Design 통합 초기화 + 메인 루프 |
| `python/ref_design_analyzer.py` | 프레임 버퍼 레이아웃, VDMA 대역폭, AXI 버스 경합 분석 |

## 빌드 방법

### sw/ (Vitis Bare-metal)

Vitis 프로젝트에 다음 파일들을 모두 추가:
- `vdma_ctrl.h`, `vdma_ctrl.c` (이 챕터)
- `ov5640_drv.c` (Ch13)

BSP 의존성:
- `xaxivdma.h` (AXI VDMA 드라이버)
- `xgpiops.h` (PS GPIO 드라이버)
- `xiicps.h` (PS I2C 드라이버)

빌드 후 JTAG 다운로드 (UART 115200 baud, HDMI 모니터 연결 필요)

### python/ref_design_analyzer.py

```powershell
cd python
python ref_design_analyzer.py
```

## 예상 UART 출력 (pcam_hdmi_main.c)

```
[INFO] === Pcam to HDMI Reference Design ===
[INFO] Zybo Z7-20 | Vitis 2022.2 | Bare-metal

[INFO] OV5640 I2C 초기화...
[OV5640] I2C 초기화 완료 (클록 100000 Hz)
[OV5640] Chip ID: 0x5640 (정상)
[OV5640] 720p 60fps 초기화 시작...
[OV5640] 초기화 완료 (19개 레지스터 설정)
[INFO] VDMA 초기화...
[INFO] VDMA S2MM buf[0] = 0x1A000000
[INFO] VDMA S2MM buf[1] = 0x1A2A3000
[INFO] VDMA S2MM buf[2] = 0x1A546000
[INFO] VDMA S2MM init done  (1280x720, stride=3840, 3 bufs)
[INFO] VDMA MM2S init done  (FrameDelay=1)
[INFO] 영상 시스템 동작 중 — BTN0: VDMA 상태 덤프
```

## 시스템 데이터 흐름

```
Pcam 5C (OV5640)
    | MIPI CSI-2 (2-lane)
    v
MIPI D-PHY RX
    | AXI4-Stream Video
    v
AXI VDMA S2MM ---> DDR Frame Buffer (Triple: 3 x 2.64 MB = 7.91 MB)
                        ^
AXI VDMA MM2S <---------
    | AXI4-Stream Video
    v
rgb2dvi / TMDS Encoder
    | HDMI
    v
HDMI Monitor
```

## 프레임 버퍼 메모리 배치 (720p RGB888)

```
0x1A000000 ~ 0x1A2A2FFF  Frame Buffer 0  (2.64 MB)
0x1A2A3000 ~ 0x1A545FFF  Frame Buffer 1  (2.64 MB)
0x1A546000 ~ 0x1A7E8FFF  Frame Buffer 2  (2.64 MB)
```

## 관련 챕터

- Chapter 15: Pcam to HDMI Reference Design 실행
- Chapter 13: Pcam 5C와 MIPI CSI-2 구조 (ov5640_drv.c)
- Chapter 14: HDMI 출력과 TMDS 구조 (tpg_hdmi_ctrl.c)
- Chapter 26: DDR Frame Buffer 구조 (심화)
- Chapter 27: AXI VDMA 구조 (심화)
