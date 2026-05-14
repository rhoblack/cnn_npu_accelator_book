# Ch14. HDMI 출력과 TMDS 구조 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/tpg_hdmi_ctrl.c` | Xilinx TPG 제어 + HDMI 출력 테스트 (패턴 순환, 타이밍 출력) |
| `python/hdmi_timing_calc.py` | HDMI 타이밍 계산기 + TMDS 8b/10b 인코딩 시뮬레이터 |

## 빌드 방법

### sw/tpg_hdmi_ctrl.c (Vitis Bare-metal)

1. Vivado Block Design에 다음 IP 포함 여부 확인:
   - Xilinx Video TPG (v8.0, PG103)
   - rgb2dvi (또는 Digilent HDMI TX IP)
   - MMCM: CLK0=74.25 MHz (PixelClk), CLK1=371.25 MHz (SerialClk)
   - AXI GPIO (버튼 4개 입력)

2. `TPG_BASE` (0x43C00000)를 Vivado Address Editor에서 확인한 실제 값으로 수정

3. Vitis -> Build -> Run (UART 터미널 115200 baud, HDMI 모니터 연결)

### python/hdmi_timing_calc.py

```powershell
cd python
python hdmi_timing_calc.py
```

## 예상 UART 출력 (tpg_hdmi_ctrl.c)

```
=== TPG + HDMI 출력 테스트 ===
[HDMI 타이밍] 1280 x 720 @ 60 fps
  H_total = 1650  V_total = 750
  Pixel Clock = 74250000 Hz (74.25 MHz)
  TMDS bit rate (채널당) = 742 Mbps
[TPG] 초기화 완료 (1280 x 720, 패턴=0x08)
[INFO] HDMI 모니터에 Color Bars 패턴이 표시되어야 합니다.
[TPG] 패턴 변경 -> H_RAMP (0x01)
[TPG] 패턴 변경 -> COLOR_BARS (0x08)
```

## TPG 패턴 코드 목록

| 매크로 | 값 | 설명 |
|--------|-----|------|
| `TPG_PAT_COLOR_BARS` | 0x08 | 컬러 바 |
| `TPG_PAT_H_RAMP` | 0x01 | 수평 그라데이션 |
| `TPG_PAT_V_RAMP` | 0x02 | 수직 그라데이션 |
| `TPG_PAT_CHECKER` | 0x0A | 체커보드 |
| `TPG_PAT_SOLID_RED/GREEN/BLUE` | 0x04/0x05/0x06 | 단색 |

## TMDS 클록 관계

```
PixelClk (74.25 MHz) x 10 = 742.5 Mbps TMDS bit rate/채널
PixelClk (74.25 MHz) x 5  = 371.25 MHz SerialClk (rgb2dvi)
```

## 관련 챕터

- Chapter 14: HDMI 출력과 TMDS 구조
- Chapter 13: Pcam 5C와 MIPI CSI-2 구조 (카메라 입력)
- Chapter 15: Pcam to HDMI Reference Design (Pcam + HDMI 통합)
