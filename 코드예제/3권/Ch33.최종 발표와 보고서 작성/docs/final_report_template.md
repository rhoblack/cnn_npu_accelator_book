# Zybo Z7-20 기반 실시간 CNN 추론 시스템 — 최종 보고서

**이름:**
**날짜:**
**과목:**

---

## 1. 시스템 개요

### 1.1 목표
Zybo Z7-20 FPGA 보드에서 Pcam 5C OV5640 카메라로부터 720p30 영상을 입력받아 SystemVerilog CNN 가속기로 실시간 분류를 수행하고 HDMI 모니터에 결과를 표시하는 통합 시스템을 구현한다.

### 1.2 전체 시스템 Block Diagram
*(여기에 Block Diagram 삽입)*

---

## 2. 서브시스템 구성

| 서브시스템 | 구현 방법 | 역할 |
|-----------|-----------|------|
| 영상 입력 | MIPI CSI-2 RX IP | Pcam → AXI4-Stream |
| 영상 버퍼 | AXI VDMA IP | Triple Buffer DDR |
| 영상 필터 | 직접 설계 | Grayscale/Threshold |
| CNN 가속기 | SystemVerilog 직접 설계 | Conv+ReLU+Pool+FC |
| HDMI 출력 | Digilent HDMI IP | 720p60 TMDS |
| PS 제어 | ARM A9 Bare-metal | 통합 제어 |

---

## 3. Interface Specification

*(여기에 인터페이스 표 삽입 — AXI4-Lite, AXI4-Stream, I2C)*

---

## 4. Register Map

*(여기에 Register Map 표 삽입)*

---

## 5. Memory Map

```c
/* 주요 DDR 할당 */
#define FB_ADDR0    0x10000000  /* Frame Buffer 0 */
#define FB_ADDR1    0x102BC000  /* Frame Buffer 1 */
#define FB_ADDR2    0x10578000  /* Frame Buffer 2 */
#define CNN_IN      0x20000000  /* CNN Input */
#define CNN_WT      0x21000000  /* CNN Weights */
#define CNN_OUT     0x22000000  /* CNN Output */
```

---

## 6. Verification Report

### 6.1 Python Golden vs FPGA 비교

| 구분 | 결과 |
|------|------|
| 테스트 샘플 수 | 100장 |
| Python Golden 정확도 | ___% |
| FPGA 추론 정확도 | ___% |
| FPGA vs Golden 일치율 | ___% |

### 6.2 오분류 사례
*(오분류 사례 목록 작성)*

---

## 7. FPGA Implementation Report

### 7.1 Timing Summary

| 항목 | 값 |
|------|-----|
| WNS | ___ ns |
| WHS | ___ ns |
| Timing Status | Pass / Fail |

### 7.2 Resource Utilization

| 리소스 | 사용 | 가용 | % |
|--------|------|------|---|
| LUT | | 53,200 | |
| FF | | 106,400 | |
| BRAM | | 140 | |
| DSP | | 220 | |

---

## 8. Performance Report

### 8.1 Latency 분해

*(latency_breakdown.png 삽입)*

| 단계 | 평균 (ms) | 최대 (ms) |
|------|----------|----------|
| 전처리 | | |
| CNN 추론 | | |
| 전체 | | |

### 8.2 FPS

*(fps_timeline.png 삽입)*

평균 FPS: ___ | 최솟값: ___ | 30fps 달성률: ___%

---

## 9. 혼동 행렬

*(confusion_matrix.png 삽입)*

---

## 10. 개선 방향 및 향후 과제

1. **전처리 PL 가속**: CPU 전처리(~5ms)를 PL AXI4-Stream 파이프라인으로 대체하면 전체 Latency를 2~3ms로 단축 가능
2. **2-Layer CNN 확장**: 현재 1개 Conv Layer → 2개로 확장 시 정확도 97% → ~99% 예상
3. **INT16 Quantization**: INT8 대비 정밀도 향상, BRAM 2배 증가 허용 가능
4. **PYNQ / Vitis AI**: Python 기반 고수준 개발 환경으로 이전하여 더 복잡한 모델 지원

---

*보고서 작성 완료일:*
