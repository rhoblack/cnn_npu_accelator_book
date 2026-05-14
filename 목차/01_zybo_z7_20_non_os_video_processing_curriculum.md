# 1권. Zybo Z7-20 기반 Non-OS 영상처리 시스템 설계

## 부제
**PS 제어, Pcam 입력, HDMI 출력, AXI4-Stream Video, VDMA, Frame Buffer 실습**

---

## 교재 전체 공통 용어 정의

| 약어/용어 | 정식 표기 | 설명 |
|---------|---------|------|
| AXI4-Stream | AXI4-Stream | AMBA AXI4 스트림 인터페이스 (AXI-Stream로 쓰지 않음) |
| AXI4-Lite | AXI4-Lite | AMBA AXI4 경량 레지스터 인터페이스 (AXI-Lite로 쓰지 않음) |
| AXI4 | AXI4 | AMBA AXI4 메모리맵 인터페이스 |
| MM2S | MM2S | Memory-Mapped to Stream (DDR → 스트림 방향) |
| S2MM | S2MM | Stream to Memory-Mapped (스트림 → DDR 방향) |
| PS | PS | Processing System (ARM Cortex-A9) |
| PL | PL | Programmable Logic (FPGA 패브릭) |
| CNN 예제 모델 | MNIST LeNet-like | 본 교재 전권에서 사용하는 예제: MNIST 28×28 Grayscale, 단일 Conv Layer + ReLU + MaxPooling + FC |

---

## 1권 목표

학생이 Zybo Z7-20에서 **PS로 영상 시스템을 제어**하고, **PL에서 실시간 영상 필터를 설계**할 수 있게 한다.

---

## 1권 최종 시스템

```text
ARM Cortex-A9 PS
    ↓ Bare-metal C
Pcam / VDMA / Filter / HDMI 제어

Pcam 5C
    ↓
MIPI CSI-2 Receiver IP
    ↓
AXI4-Stream Video
    ↓
PL Video Filter
    ↓
AXI VDMA
    ↓
DDR Frame Buffer
    ↓
HDMI TX IP
    ↓
HDMI Monitor
```

---

## 1권에서 직접 설계하는 것

```text
AXI4-Stream Video Filter
RGB to Grayscale
Threshold / Invert / Brightness
3×3 영상 필터
Sobel Edge Detection
영상 필터 제어 Register
Bare-metal 제어 코드
VDMA / Frame Buffer 제어 실습
```

---

## 1권에서 IP 또는 Reference Design 기반으로 사용하는 것

```text
MIPI CSI-2 Receiver
Pcam 초기 설정
HDMI TMDS 출력
rgb2dvi / HDMI TX 관련 IP
AXI VDMA
Zynq Processing System
```

---

# Part 1. Zybo Z7-20 영상처리 시스템 준비
## 50시간

## Chapter 1. 우리가 만들 영상처리 시스템

1.1 1권의 최종 목표  
1.2 왜 영상처리를 FPGA에서 하는가  
1.3 Zybo Z7-20 기반 영상처리 시스템 개요  
1.4 Pcam 입력과 HDMI 출력의 전체 흐름  
1.5 PS와 PL의 역할 분리  
1.6 1권 결과물이 3권에서 사용되는 방식  
1.7 실습 프로젝트 전체 로드맵  

## Chapter 2. Zybo Z7-20 보드 구조와 실습 준비물

2.1 Zynq-7020 SoC 구조  
2.2 ARM Cortex-A9 PS  
2.3 Programmable Logic PL  
2.4 DDR3L 메모리  
2.5 Pcam 커넥터  
2.6 HDMI TX / HDMI RX  
2.7 UART / GPIO / Switch / Button  
2.8 Pmod 확장 포트  
2.9 5V 외부 전원 필요성  
2.10 USB 전원 사용 시 주의점  
2.11 방열판, 팬, 장시간 실습 시 발열 관리  
2.12 실습 준비물 체크리스트  

## Chapter 3. Vivado / Vitis 개발 환경과 버전 관리

3.1 Vivado 설치  
3.2 Vitis 설치  
3.3 Digilent Board File 설치  
3.4 Zybo Z7-20 보드 인식 확인  
3.5 JTAG / UART 연결 확인  
3.6 Digilent Reference Design 버전 의존성  
3.7 강의용 고정 Vivado/Vitis 버전 정책  
3.8 IP Upgrade 주의사항  
3.9 Git 저장소 구조  
3.10 프로젝트 백업 전략  

## Chapter 4. 직접 설계 영역과 IP 사용 영역 구분

4.1 학생이 직접 설계할 부분  
4.2 Reference Design을 활용할 부분  
4.3 MIPI CSI-2 Receiver는 IP 기반으로 사용  
4.4 HDMI TMDS 출력은 IP 기반으로 사용  
4.5 AXI VDMA는 Xilinx IP 기반으로 사용  
4.6 Video Filter는 SystemVerilog로 직접 설계  
4.7 PS Bare-metal 제어 코드는 직접 작성  
4.8 1권 실습 산출물 구조  

## Chapter 5. Vivado 프로젝트 빌드와 XDC 핀 제약 파일

5.1 Synthesis (합성) 단계  
5.2 Implementation (구현) 단계  
5.3 Bitstream 생성 단계  
5.4 JTAG로 보드 프로그래밍  
5.5 XDC 파일이란 무엇인가  
5.6 Digilent 제공 XDC 파일 구조  
5.7 Pcam / HDMI / UART 핀 제약 확인  
5.8 사용자 정의 핀 추가 방법  
5.9 Timing Constraint 기초  
5.10 Bitstream 생성 오류 대처법  

## Chapter 6. Vivado Simulator 기초 실습

6.1 Vivado Simulator란 무엇인가 — Behavioral vs Timing Simulation 차이  
6.2 Simulation 전용 프로젝트 생성  
6.3 Clock / Reset 생성 기초  
6.4 단순 AND 게이트 RTL 작성 + Testbench 시뮬레이션  
6.5 Waveform 창 사용법 — 신호 추가, 확대, 커서  
6.6 결과 파형 스크린샷 저장 및 제출 방법  
6.7 이후 Part 5의 AXI4-Stream Testbench와 연결되는 지점 안내  

---

# Part 2. Zynq PS 구조와 Bare-metal 제어 기초
## 50시간

## Chapter 7. Zynq Processing System 이해

7.1 Zynq SoC란 무엇인가  
7.2 Processing System, PS  
7.3 Programmable Logic, PL  
7.4 ARM Cortex-A9의 역할  
7.5 PS가 PL을 제어하는 방식  
7.6 PS, PL, DDR, AXI의 관계  
7.7 영상 시스템에서 PS의 역할  
7.8 CNN 시스템에서 PS의 역할  
7.9 PS는 시스템 관리자, PL은 연산기라는 관점  

## Chapter 8. PS 내부 구성과 메모리 맵

8.1 ARM Cortex-A9  
8.2 DDR Controller  
8.3 UART  
8.4 GPIO  
8.5 I2C  
8.6 SPI  
8.7 Timer  
8.8 Interrupt Controller  
8.9 AXI Master Interface  
8.10 Memory Map  
8.11 Peripheral Base Address  
8.12 Address Offset  

## Chapter 9. Non-OS Bare-metal 실행 구조

9.1 Non-OS란 무엇인가  
9.2 Standalone BSP  
9.3 `main()` 함수 기반 실행 구조  
9.4 Startup Code  
9.5 Linker Script  
9.6 Stack / Heap 기초  
9.7 Polling 기반 제어  
9.8 Interrupt 없이 시스템 제어하기  
9.9 Bare-metal 방식의 장단점  

## Chapter 10. Vitis Bare-metal 프로젝트 작성

10.1 Platform Project 생성  
10.2 Application Project 생성  
10.3 XSA Import  
10.4 BSP 설정  
10.5 UART 출력  
10.6 `printf` 디버깅  
10.7 FPGA bitstream 다운로드  
10.8 PS 프로그램 실행  
10.9 Debug Configuration  
10.10 자주 발생하는 Vitis 오류  

## Chapter 11. Memory-mapped I/O와 `volatile`

11.1 Memory-mapped I/O 개념  
11.2 Register Address  
11.3 Base Address  
11.4 Offset  
11.5 Bit Mask  
11.6 Register Read  
11.7 Register Write  
11.8 `volatile` 포인터  
11.9 Polling  
11.10 Timeout 처리  
11.11 Register 제어 코드 작성 규칙  
11.12 Read-Modify-Write 패턴  
11.13 Bit-field 조작 매크로 작성  

## Chapter 12. PS에서 PL 제어하기

12.1 AXI GPIO 실습  
12.2 LED 제어  
12.3 Switch 입력  
12.4 Button 입력  
12.5 Custom Register 제어  
12.6 Control Register  
12.7 Status Register  
12.8 Start / Done 구조  
12.9 UART로 상태 출력  
12.10 PS 제어 코드 실습  

---

# Part 3. Pcam to HDMI Reference Design 체험
## 40시간

## Chapter 13. Pcam 5C와 MIPI CSI-2 구조

13.1 Pcam 5C 개요  
13.2 OV5640 이미지 센서 개념  
13.3 MIPI CSI-2란 무엇인가  
13.4 2-lane MIPI CSI-2 구조  
13.5 MIPI Clock Lane과 Data Lane  
13.6 I2C 기반 카메라 설정  
13.7 해상도와 프레임율  
13.8 Pixel Format  
13.9 학생이 직접 구현하지 않는 부분  
13.10 학생이 직접 다룰 부분  

## Chapter 14. HDMI 출력과 TMDS 구조

14.1 HDMI 출력 개요  
14.2 Pixel Clock  
14.3 Video Timing  
14.4 RGB888  
14.5 TMDS 개념  
14.6 `rgb2dvi` 또는 HDMI TX IP 사용  
14.7 HDMI를 직접 RTL로 구현하지 않는 이유  
14.8 Test Pattern 출력 개념  

## Chapter 15. Pcam to HDMI Reference Design 실행

15.1 Digilent Reference Design 구조  
15.2 Vivado 프로젝트 열기  
15.3 Block Design 관찰  
15.4 Bitstream 생성  
15.5 Vitis Bare-metal 실행  
15.6 Pcam 영상 입력 확인  
15.7 HDMI 출력 확인  
15.8 UART 설정 확인  
15.9 Reference Design 내부 흐름 정리  

## Chapter 16. Pcam to HDMI 디버깅 체크리스트

16.1 카메라 영상이 안 나올 때  
16.2 HDMI 화면이 안 나올 때  
16.3 화면 색이 이상할 때  
16.4 화면이 밀리거나 깨질 때  
16.5 보드가 리셋될 때  
16.6 외부 전원 문제  
16.7 Vivado 버전 문제  
16.8 IP Lock / Upgrade 문제  
16.9 UART 로그 확인법  

---

# Part 4. AXI4-Stream Video 구조 이해
## 40시간

## Chapter 17. 영상 데이터 흐름

17.1 Pixel  
17.2 Line  
17.3 Frame  
17.4 Active Video  
17.5 Blank 구간  
17.6 Frame Start  
17.7 Line End  
17.8 Stream 기반 영상처리  
17.9 Frame Buffer 기반 영상처리  

## Chapter 18. AXI4-Stream Video 신호

18.1 `TDATA`  
18.2 `TVALID`  
18.3 `TREADY`  
18.4 `TLAST`  
18.5 `TUSER`  
18.6 Video Stream에서 `TLAST`의 의미  
18.7 Video Stream에서 `TUSER`의 의미  
18.8 일반 AXI4-Stream과 AXI4-Stream Video의 차이  
18.9 Backpressure 개념  

## Chapter 19. Video Stream 관찰과 ILA 디버깅

19.1 ILA 개념  
19.2 Probe 설정  
19.3 `TVALID/TREADY` 관찰  
19.4 `TLAST/TUSER` 관찰  
19.5 Stream 끊김 문제  
19.6 Backpressure 문제  
19.7 화면 밀림 문제  
19.8 영상 디버깅 실습  

---

# Part 5. PL 기반 영상처리 필터 설계
## 70시간

## Chapter 20. AXI4-Stream Video Filter Testbench 설계

20.0 1권에서 사용하는 SystemVerilog 기초 문법 안내 (2권 Ch.11 전방 참조)  
    - logic, always_ff, always_comb, parameter 4가지만 미리 안내  
    - 상세 문법 교육은 2권에서 진행됨을 명시  
20.1 왜 보드 확인 전에 시뮬레이션이 필요한가  
20.2 AXI4-Stream Video Testbench 구조  
20.3 Clock / Reset 생성  
20.4 TVALID / TREADY 랜덤 Stall 주입  
20.5 TUSER로 Frame 경계 시뮬레이션  
20.6 Pixel 값 자동 비교 (Self-checking)  
20.7 Pass / Fail 자동화  
20.8 Vivado Simulator 실행 방법  

## Chapter 21. AXI4-Stream Video Filter 기본 구조

21.1 Video Filter의 위치  
21.2 Slave Stream 입력  
21.3 Master Stream 출력  
21.4 Pixel 단위 처리  
21.5 `TUSER/TLAST` 전달  
21.6 Pipeline 처리  
21.7 Enable Register  
21.8 PS에서 Filter 제어  

## Chapter 22. RGB to Grayscale 설계

22.1 RGB888 구조  
22.2 R/G/B 채널 분리  
22.3 단순 평균 방식  
22.4 가중치 방식  
22.5 Saturation 처리  
22.6 SystemVerilog 구현  
22.7 Test Pattern으로 검증  
22.8 HDMI 출력 확인  

## Chapter 23. Threshold / Invert / Brightness 필터

23.1 Threshold 처리  
23.2 Binary Image  
23.3 Invert 처리  
23.4 Brightness 조정  
23.5 Clipping  
23.6 필터 선택 Register  
23.7 PS에서 필터 모드 변경  
23.8 HDMI 결과 비교  

## Chapter 24. 3×3 영상 필터 설계

24.1 3×3 Window  
24.2 Line Buffer 기초  
24.3 Window Buffer 기초  
24.4 Blur Filter  
24.5 Sharpen Filter  
24.6 Sobel X  
24.7 Sobel Y  
24.8 Edge Magnitude 근사  
24.9 영상 필터와 CNN Convolution의 연결성  
24.10 Border(경계) 처리 방식 — Zero Padding vs. Replicate vs. 무시  
24.11 FPGA에서 Border 처리 구현  

## Chapter 25. 영상 필터 통합 실습

25.1 원본 영상 출력  
25.2 Grayscale 출력  
25.3 Threshold 출력  
25.4 Sobel 출력  
25.5 필터 선택 Register 연결  
25.6 Bare-metal에서 필터 모드 제어  
25.7 HDMI 결과 비교  
25.8 실습 보고서 작성  

---

# Part 6. VDMA와 DDR Frame Buffer
## 50시간

## Chapter 26. DDR Frame Buffer 구조

26.1 Frame Buffer란 무엇인가  
26.2 DDR에 영상 프레임 저장하기  
26.3 Frame Address  
26.4 Frame Size  
26.5 Pixel Format  
26.6 Stride  
26.7 Double Buffering  
26.8 Triple Buffering  
26.9 Frame Buffer 메모리 맵  

## Chapter 27. AXI VDMA 구조

27.1 VDMA 역할  
27.2 Stream to Memory-Mapped  
27.3 Memory-Mapped to Stream  
27.4 VDMA Write Channel  
27.5 VDMA Read Channel  
27.6 VDMA와 DDR 연결  
27.7 VDMA와 AXI4-Stream Video 연결  
27.8 VDMA 상태 확인  
27.9 AXI VDMA vs AXI DMA 비교 — 2권에서 사용할 일반 DMA와의 차이  

## Chapter 28. PS에서 Bare-metal로 VDMA 제어하기

28.1 VDMA 초기화  
28.2 Frame Buffer 주소 설정  
28.3 Horizontal Size 설정  
28.4 Vertical Size 설정  
28.5 Stride 설정  
28.6 Start / Stop 제어  
28.7 상태 확인  
28.8 Cache Flush / Invalidate  
28.9 VDMA Debugging Checklist  

---

# Part 7. 1권 최종 영상처리 프로젝트
## 30시간

## Chapter 29. 1권 최종 프로젝트

### Level 1: Pcam to HDMI 기본 출력
29.1 Pcam → HDMI 영상 출력 동작 확인  
29.2 ILA로 AXI4-Stream Video 파형 캡처 및 제출  
29.3 Level 1 평가 기준  

### Level 2: Grayscale / Threshold 필터
29.4 Grayscale 필터 적용 및 HDMI 출력  
29.5 Threshold 필터 On/Off PS 제어  
29.6 Testbench 시뮬레이션 결과 제출  
29.7 Level 2 평가 기준  

### Level 3: Sobel Edge Detection
29.8 Line Buffer + Window Buffer + Sobel 구현  
29.9 HDMI 출력으로 결과 확인  
29.10 Testbench Pass/Fail 결과 제출  
29.11 Level 3 평가 기준  

### Level 4: 통합 영상처리 시스템
29.12 PS에서 필터 선택 가능한 통합 시스템  
29.13 VDMA Double Buffering 동작 확인  
29.14 결과 캡처 및 코드 제출 기준  
29.15 1권 프로젝트 보고서 작성  
29.16 2권으로 이어지는 정리  

---

# Part 8. 연습문제 해답
## (자습 참고용, 학습시간 미포함)

Part 8은 1권 Part 1~7 각 파트의 연습문제에 대한 해설과 모범 답안을 제공한다.  
각 챕터에서 문제를 먼저 풀고 나서 해답을 확인하는 방식으로 활용한다.

## Chapter 30. Part 1 연습문제 해답 (Ch01~Ch06)

30.1 Chapter 01~06 연습문제 해답  
30.2 Zybo Z7-20 구조 및 Vivado 환경 관련 해설  
30.3 XDC, 시뮬레이터, BRAM 계산 해설  

## Chapter 31. Part 2 연습문제 해답 (Ch07~Ch12)

31.1 Chapter 07~12 연습문제 해답  
31.2 ARM Cortex-A9, 메모리 맵, Bare-metal 제어 해설  
31.3 volatile, GPIO, 인터럽트, CDC 관련 해설  

## Chapter 32. Part 3 연습문제 해답 (Ch13~Ch16)

32.1 Chapter 13~16 연습문제 해답  
32.2 MIPI CSI-2, HDMI TMDS, VDMA Reference Design 해설  
32.3 Triple Buffering, Watchdog, Bandwidth 계산 해설  

## Chapter 33. Part 4 연습문제 해답 (Ch17~Ch19)

33.1 Chapter 17~19 연습문제 해답  
33.2 AXI4-Stream 핸드셰이크, Backpressure, 파형 분석 해설  
33.3 ILA 설계, SOF/EOL 신호, 비트폭 변환 해설  

## Chapter 34. Part 5 연습문제 해답 (Ch20~Ch25)

34.1 Chapter 20~25 연습문제 해답  
34.2 Grayscale BT.601, Sobel 손계산, BRAM 추론 해설  
34.3 파이프라인 설계, CDC Synchronizer, 프레임 경계 해설  

## Chapter 35. Part 6 연습문제 해답 (Ch26~Ch28)

35.1 Chapter 26~28 연습문제 해답  
35.2 Frame Buffer 주소 계산, Stride/Padding, 64비트 캐스팅 해설  
35.3 VDMA 레지스터 순서, Circular/Park Mode, Cache 일관성 해설  

## Chapter 36. Part 7 연습문제 해답 (Ch29)

36.1 Chapter 29 연습문제 해답  
36.2 AXI4-Stream 파형 분석, Grayscale 계산, Sobel 손계산 해설  
36.3 VDMA 메모리 계산, Line Buffer 설계, 시스템 설계 종합 해설  

---

# 1권 최종 산출물

```text
Pcam 영상 입력
HDMI 출력
Zynq PS 기본 이해
Bare-metal 제어 코드
AXI4-Stream Video 이해
PL 영상 필터
VDMA 기반 Frame Buffer
Part 8 연습문제 해답 (Ch30~Ch36)
```
