# 2권. SystemVerilog 기반 CNN NPU 가속기 설계

## 부제
**PS 제어, Fixed-point, Convolution Core, AXI4-Stream, AXI DMA, Python Golden Model 검증**

---

## 2권 목표

학생이 **CNN 연산을 하드웨어 구조로 변환**하고, SystemVerilog로 CNN NPU 가속기를 직접 설계한 뒤, PS에서 AXI4-Lite와 AXI DMA로 제어할 수 있게 한다.

---

## 2권 최종 시스템

```text
ARM Cortex-A9 PS
    ↓
Bare-metal CNN Driver
    ↓
AXI4-Lite Register Control
    ↓
AXI DMA 제어

DDR Input / Weight
    ↓
AXI DMA MM2S
    ↓
AXI4-Stream CNN Accelerator
    ↓
Convolution / ReLU / Pooling
    ↓
AXI DMA S2MM
    ↓
DDR Output
```

---

# Part 1. CNN NPU 가속기 전체 구조와 Z7-20 리소스 기준
## 35시간

## Chapter 1. 2권에서 만들 CNN Accelerator

1.1 2권의 목표  
1.2 1권 영상 시스템과의 연결  
1.3 CNN Accelerator의 역할  
1.4 CPU, GPU, FPGA, NPU 비교  
1.5 FPGA에서 CNN을 가속하는 이유  
1.6 PS와 PL의 역할  
1.7 2권 결과물이 3권에서 사용되는 방식  
1.8 본 교재에서 사용하는 예제 CNN 모델  
    - 데이터셋: MNIST (손글씨 숫자 0~9)  
    - 입력 크기: 28×28 Grayscale (INT8)  
    - 구조: Conv(3×3, 8 filters) → ReLU → MaxPooling(2×2) → FC(10)  
    - 이 모델이 1~3권 전체를 관통하는 기준 모델  
1.9 교육용 CNN 모델의 Weight 파일 준비 방법  

## Chapter 2. Zybo Z7-20 리소스 개요

2.1 Zynq-7020 리소스 개요  
2.2 LUT 53,200개 — 사용 가능 범위  
2.3 FF 106,400개 — 사용 가능 범위  
2.4 BRAM 140개 (BRAM36) — 사용 가능 범위  
2.5 DSP48E1 220개 — MAC 연산 자원  
2.6 HP Port 4개 (HP0~HP3) — DDR 접근 채널  
2.7 PS FCLK — 가용 클럭 소스  

## Chapter 3. CNN Accelerator 전체 구조

3.1 Input Feature Map  
3.2 Weight  
3.3 Bias  
3.4 Convolution Core  
3.5 ReLU  
3.6 Pooling  
3.7 Layer Controller  
3.8 AXI4-Lite Control  
3.9 AXI4-Stream Data Path  
3.10 AXI DMA  
3.11 PS Bare-metal Driver  

## Chapter 4. 교육용 CNN 규모 산정과 예제 모델 설계

4.1 MNIST 예제 모델의 연산량 계산  
4.2 Conv Layer 리소스 추정 (LUT / DSP / BRAM)  
4.3 FC Layer 리소스 추정  
4.4 전체 모델이 Z7-20에 맞는지 확인  
4.5 최대 입력 채널 수: 1ch (Grayscale)  
4.6 최대 출력 필터 수: 8 filters (교육용 기준)  
4.7 INT8 선택 이유 — DSP48E1 효율  
4.8 FC Layer는 PS Bare-metal 소프트웨어로 처리  
4.9 Softmax / Argmax는 PS에서 수행  
4.10 교육용 CNN 설계 사양서 확정  

---

# Part 2. CNN 연산과 Fixed-point 이해
## 65시간

## Chapter 5. Python 개발 환경 설정

5.1 Anaconda / venv 환경 구성 (Windows 기준)  
5.2 필수 패키지 설치 — numpy, torch, matplotlib  
5.3 requirements.txt 고정 버전 관리  
5.4 버전 불일치로 인한 Fixed-point 반올림 오차 문제 예방  
5.5 Jupyter Notebook vs 스크립트 선택 기준  
5.6 교재 예제 코드 저장소 구조 안내  

## Chapter 6. CNN 기초

6.1 이미지 데이터 구조  
6.2 Pixel  
6.3 Channel  
6.4 Feature Map  
6.5 Kernel / Filter  
6.6 Convolution Layer  
6.7 Activation Layer  
6.8 Pooling Layer  
6.9 CNN 추론 흐름  

## Chapter 7. 2D Convolution 손계산

7.1 3×3 Convolution  
7.2 Padding  
7.3 Stride  
7.4 Output Feature Map 크기  
7.5 Bias Add  
7.6 ReLU  
7.7 Max Pooling  
7.8 손계산 실습  
7.9 손계산 결과 검증  

## Chapter 8. Python으로 CNN 연산 구현

8.1 Numpy 기반 Convolution  
8.2 Single-channel Convolution  
8.3 Multi-channel Convolution  
8.4 Multiple Filter  
8.5 Bias Add  
8.6 ReLU  
8.7 Max Pooling  
8.8 Test Vector 생성  
8.9 Python 결과 파일 저장  
8.10 Python 결과를 .mem 파일로 저장  
8.11 Vivado Simulator Memory 초기화 파일로 로드하는 방법  
8.12 MNIST 학습 모델에서 Weight 추출 (PyTorch 기준)  
8.13 INT8 Weight 파일 생성  

## Chapter 9. Fixed-point와 INT8 Quantization

9.1 Floating-point와 Fixed-point  
9.2 INT8 / INT16 / INT32  
9.3 Q-format 개념  
9.4 Scale Factor  
9.5 Quantization  
9.6 Dequantization  
9.7 Saturation  
9.8 Rounding  
9.9 CNN에서 정수 연산이 필요한 이유  
9.10 Symmetric vs Asymmetric Quantization 비교  
9.11 Zero Point 개념과 카메라 입력 데이터에서의 적용  
9.12 Quantization-Aware Training(QAT) vs Post-Training Quantization(PTQ) 개요  

## Chapter 10. Accumulator Bit Width 계산

10.1 INT8 × INT8 결과  
10.2 3×3 누산  
10.3 Multi-channel 누산  
10.4 Accumulator Overflow  
10.5 INT32 Accumulator  
10.6 출력 Re-quantization  
10.7 Bit Width 계산표 작성  
10.8 RTL 설계 사양으로 변환  

---

# Part 3. CNN NPU용 SystemVerilog RTL 기초
## 50시간

## Chapter 11. Vivado Simulator 환경 구성과 RTL 워밍업

11.1 Vivado Simulation 프로젝트 생성  
11.2 Simulation Run 설정  
11.3 Waveform 저장 및 비교 방법  
11.4 기초 워밍업: N비트 카운터 RTL 작성  
11.5 Testbench로 카운터 동작 확인 (파형 캡처)  
11.6 카운터 결과를 LED 출력으로 확인 (보드 실습)  
11.7 1권 Verilog와 SystemVerilog의 차이 — 무엇이 추가되는가  
11.8 logic vs reg/wire 비교표  
11.9 always_ff / always_comb vs always @(posedge) 비교  

## Chapter 12. SystemVerilog RTL 핵심 문법

12.1 `module`  
12.2 `logic`  
12.3 `always_comb`  
12.4 `always_ff`  
12.5 `assign`  
12.6 `parameter`  
12.7 `localparam`  
12.8 `typedef enum`  
12.9 signed / unsigned  
12.10 packed / unpacked array  
12.11 이 문법이 CNN NPU 설계 어디에 사용되는가 — 전방 참조 정리  

## Chapter 13. FSM과 Controller 설계

13.1 FSM의 역할  
13.2 상태 정의  
13.3 상태 전이  
13.4 Moore FSM  
13.5 Mealy FSM  
13.6 Counter와 FSM 연결  
13.7 Layer Controller와 FSM  
13.8 Start / Busy / Done 구조  
13.9 Timeout과 Error 상태  

## Chapter 14. 재사용 가능한 RTL 설계 스타일

14.1 합성 가능한 코드  
14.2 Blocking / Non-blocking  
14.3 Reset 설계  
14.4 Latch 방지  
14.5 `generate`  
14.6 Parameterized Module  
14.7 RTL Coding Convention  
14.8 모듈 재사용 전략  
14.9 파일 구조 관리  
14.10 Clock Domain 경계 인식  
14.11 2FF Synchronizer 구조  
14.12 CDC 설계에서 주의할 사항 (3권 Clock 통합 사전 준비)  

## Chapter 15. Testbench 기초

15.1 Clock 생성  
15.2 Reset 생성  
15.3 입력 Stimulus  
15.4 Task 기반 Testbench  
15.5 Self-checking Testbench  
15.6 File I/O  
15.7 Waveform Debug  
15.8 Pass/Fail 자동화  
15.9 Python으로 테스트 벡터 생성 → SV File I/O로 읽기 워크플로  
15.10 이후 모든 블록 Testbench에 적용할 표준 검증 패턴  

---

# Part 4. CNN NPU 기본 RTL 블록 설계
## 65시간

## Chapter 16. MAC Unit 설계

16.1 MAC의 역할  
16.2 Signed Multiplier  
16.3 Adder  
16.4 Accumulator  
16.5 Clear / Enable 제어  
16.6 Overflow 처리  
16.7 Pipelined MAC  
16.7a DSP48E1 내부 구조 — A/B/C 포트, PREG/MREG 파이프라인  
16.7b DSP48E1 Inference 조건 — 합성 도구가 자동 인식하는 패턴  
16.8 DSP Inference 확인  
16.9 Testbench 검증  
16.10 Python 생성 테스트 벡터로 MAC Unit 자동 Pass/Fail 검증  

## Chapter 17. MAC Array 설계

17.1 1D MAC Array  
17.2 3×3 MAC 구조  
17.3 Partial Sum  
17.4 Adder Tree  
17.5 Pipeline Stage  
17.6 DSP 사용량 분석  
17.7 Throughput 계산  
17.8 Resource Trade-off  

## Chapter 18. BRAM Buffer 설계

18.1 FPGA 내부 메모리  
18.2 Distributed RAM  
18.3 Block RAM  
18.4 Single-port RAM  
18.5 Simple Dual-port RAM  
18.6 Feature Map Buffer  
18.7 Weight Buffer  
18.8 Bias Buffer  
18.9 Output Buffer  
18.10 BRAM Inference 확인  
18.11 Single-port / Dual-port BRAM Read-after-Write 타이밍 Testbench  
18.12 BRAM Inference 결과 — Synthesis Report에서 RAMB36 확인  

## Chapter 19. FIFO와 Stream Buffer 설계

19.1 FIFO 구조  
19.2 Valid / Ready Handshake  
19.3 Backpressure  
19.4 Stream Buffer  
19.5 FIFO Full / Empty  
19.6 Random Stall Test  
19.7 CNN 데이터 흐름에서 FIFO의 역할  
19.8 AXI4-Stream과의 연결  

## Chapter 20. Address Generator 설계

20.1 1D Address Generator  
20.2 2D Address Generator  
20.3 Feature Map Address  
20.4 Weight Address  
20.5 Output Address  
20.6 Stride 반영  
20.7 Padding 반영  
20.8 Channel Loop Address  
20.9 Filter Loop Address  
20.10 2D 주소 시퀀스 Python 기대값 생성  
20.11 Address Generator 자동 비교 Testbench  

## Chapter 21. Part 4 중간 통합 검증 마일스톤

21.1 MAC Array + BRAM + FIFO 미니 파이프라인 구성  
21.2 Python으로 미니 파이프라인 기대값 생성  
21.3 통합 Testbench 작성 및 Pass/Fail 확인  
21.4 Address Generator 출력 검증  
21.5 Part 5(Convolution Accelerator) 진입 전 체크리스트  

---

# Part 5. Convolution Accelerator 설계
## 65시간

## Chapter 22. Line Buffer와 Window Buffer

22.1 Sliding Window  
22.2 Line Buffer가 필요한 이유  
22.3 Window Buffer 구조  
22.4 Shift Register 기반 구조  
22.5 BRAM 기반 구조  
22.6 Window Valid  
22.7 Border 처리  
22.8 영상 필터와 CNN Core의 공통점  

## Chapter 23. 3×3 Convolution Core 설계

23.0 1권 Sobel Filter와의 비교 — 무엇이 같고 무엇이 다른가  
23.0a Line Buffer와 Window Buffer를 Ch.22에서 이미 완성했음을 전제로 진행  
23.1 3×3 Window  
23.2 9-MAC 구조  
23.3 Adder Tree  
23.4 Bias Add  
23.5 Output Valid  
23.6 RTL 구현  
23.7 단위 검증  
23.8 Timing 관점 분석  

## Chapter 24. Padding과 Stride 처리

24.1 Zero Padding  
24.2 Valid Convolution  
24.3 Same Convolution  
24.4 Stride 1  
24.5 Stride 2  
24.6 Output 좌표 계산  
24.7 Padding FSM  
24.8 Corner Case 검증  

## Chapter 25. ReLU와 Max Pooling 설계

25.1 ReLU  
25.2 Leaky ReLU 개념  
25.3 Clipping  
25.4 Saturation  
25.5 2×2 Max Pooling  
25.6 Comparator 구조  
25.7 Pooling Output Valid  
25.8 Testbench 검증  

## Chapter 26. Multi-channel과 Multiple Filter

26.1 Channel 방향 누산  
26.2 Partial Sum 저장  
26.3 Input Channel Loop  
26.4 Output Channel Loop  
26.5 Weight Buffer 구조  
26.6 Layer Controller 구조  
26.7 Multi-channel 검증  
26.8 Multiple Filter 검증  

---

# Part 6. Python Golden Model과 RTL 검증
## 45시간

## Chapter 27. Verification Plan 작성

27.1 Unit Test  
27.2 Integration Test  
27.3 End-to-End Test  
27.4 Directed Test  
27.5 Random Test  
27.6 Corner Case  
27.7 Pass/Fail 기준  
27.8 Verification Report 양식  

## Chapter 28. Python Golden Model 작성 — Float 및 Fixed-point

28.1 Floating-point 모델  
28.2 Fixed-point 모델  
28.3 INT8 모델  
28.4 Weight 변환  
28.5 Bias 변환  
28.6 Expected Output 생성  
28.7 오차 허용 범위 정의 — bit-exact 기준 vs ±1 LSB 허용 기준  
28.8 다수 Test Vector 배치 실행 및 통계 리포트 생성  
28.9 Golden Model 검증  

## Chapter 29. SystemVerilog File I/O Testbench

29.1 입력 파일 읽기  
29.2 Weight 파일 읽기  
29.3 Bias 파일 읽기  
29.4 Output 파일 쓰기  
29.5 Expected Output 비교  
29.6 Error Count 계산  
29.7 자동 Pass/Fail  
29.8 Verification Report 작성  

---

# Part 7. PS에서 CNN 가속기를 제어하는 AXI 기반 SoC 통합
## 75시간

## Chapter 30. AXI 구조 개요

30.1 AXI란 무엇인가  
30.2 AXI4  
30.3 AXI4-Lite  
30.4 AXI4-Stream  
30.5 Memory-mapped 방식  
30.6 Stream 방식  
30.7 CNN 가속기에서 AXI가 필요한 이유  
30.8 1권 Video Stream과의 비교  

## Chapter 31. ARM Cache와 DMA Coherency

31.1 ARM Cortex-A9 L1/L2 Cache 구조  
31.2 DMA는 Cache를 모른다 — Coherency 문제 발생 원리  
31.3 Cache Flush — DMA 전송 전 필수 작업  
31.4 Cache Invalidate — DMA 수신 후 필수 작업  
31.5 Xil_DCacheFlushRange / Xil_DCacheInvalidateRange 사용법  
31.6 Cache 문제 발생 시 증상과 디버깅 방법  

## Chapter 32. AXI4-Lite Register Interface

32.1 AXI4-Lite Slave  
32.2 Control Register  
32.3 Status Register  
32.4 Input Address Register  
32.5 Weight Address Register  
32.6 Output Address Register  
32.7 Size Register  
32.8 Config Register  
32.9 Register Map 문서 작성  
32.10 AXI4-Lite Slave 5채널 구조 — AW/W/B/AR/R 채널  
32.11 Slave handshake RTL 전체 코드 구조 (Xilinx AXI4-Lite Template 기반)  
32.12 Write 경로 (AWVALID/AWREADY/WVALID/WREADY/BVALID/BREADY) RTL  
32.13 Read 경로 (ARVALID/ARREADY/RVALID/RREADY) RTL  

## Chapter 33. PS 기반 CNN Accelerator 제어 구조

33.1 PS에서 CNN Accelerator를 실행하는 흐름  
33.2 Register Write  
33.3 Register Read  
33.4 Start  
33.5 Busy Polling  
33.6 Done Polling  
33.7 Timeout 처리  
33.8 Error Status 확인  
33.9 Bare-metal CNN Driver 구조  

## Chapter 34. FC Layer와 Softmax/Argmax PS 구현

34.1 FC Layer가 PS Bare-metal에서 실행되는 이유  
34.2 INT8 행렬-벡터 곱 C 구현 (루프 언롤링 없는 기본 구현)  
34.3 Bias Add C 구현  
34.4 ReLU C 구현 (FC Layer 이후)  
34.5 Softmax 분자/분모 오버플로 방지 — max subtraction trick  
34.6 Softmax C 구현 (Fixed-point 근사)  
34.7 Argmax C 구현  
34.8 FC Layer + Softmax + Argmax 통합 함수 구조  
34.9 Python Golden Model과 C 구현 결과 비교  

## Chapter 35. AXI4-Stream CNN Core

35.1 CNN용 AXI4-Stream 구조  
35.2 `TDATA`  
35.3 `TVALID`  
35.4 `TREADY`  
35.5 `TLAST`  
35.6 `TKEEP`  
35.6a TDATA 비트폭 결정 — INT8 × 4 패킹 (32bit TDATA) 방식  
35.6b 교육용 설계에서 TKEEP 고정 처리 (4'hF)  
35.7 Stall 처리  
35.8 Random Backpressure Test  
35.9 CNN용 AXI4-Stream과 Video Stream 차이  
35.10 Video Stream vs CNN Stream 비교 — TUSER 처리 차이  
35.11 CNN Stream에서 TUSER 미사용 이유 및 tie-off('0') 처리  

## Chapter 36. AXI DMA와 DDR 데이터 전송

36.1 AXI DMA 개념  
36.2 MM2S  
36.3 S2MM  
36.4 Simple Mode  
36.4a Transfer Length 제한 (기본 23비트 = 8MB) 와 오류 케이스  
36.5 DMA Buffer Alignment  
36.6 Cache Flush  
36.7 Cache Invalidate  
36.8 DMA Debugging Checklist  
36.9 DMA 완료 인터럽트 처리 — Polling vs Interrupt 선택 기준  
36.10 mm2s_introut / s2mm_introut 인터럽트 설정  

## Chapter 37. DDR ↔ DMA ↔ CNN Accelerator 통합

37.1 DDR에 Input 배치  
37.2 DDR에 Weight 배치  
37.3 DMA Input 전송  
37.4 CNN Accelerator 실행  
37.5 DMA Output 저장  
37.6 Bare-metal C Driver  
37.7 Python 결과와 FPGA 결과 비교  
37.8 FPGA 출력 → UART → PC Python 자동 비교 스크립트  
37.9 Simulation vs Board 불일치 디버깅 방법론  

## Chapter 38. ILA를 이용한 CNN Accelerator 하드웨어 디버깅

38.1 2권 보드 실습에서 ILA 재활용  
38.2 AXI4-Stream 데이터 패스 신호 Probe 설정  
38.3 AXI4-Lite 레지스터 접근 파형 캡처  
38.4 FSM 상태 전이 관찰  
38.5 DMA Transfer 완료 신호 확인  
38.6 CNN Accelerator 출력 데이터 확인  
38.7 보드 디버깅 체크리스트  

---

# Part 8. 2권 최종 CNN NPU 프로젝트
## 30시간

## Chapter 39. 2권 최종 CNN NPU 프로젝트

### Level 1: Convolution Core 시뮬레이션 검증
39.1 Conv Core 단독 Testbench Pass/Fail  
39.2 Python Golden Model 결과와 bit-exact 비교  
39.3 Level 1 평가 기준  

### Level 2: AXI4-Lite 레지스터 제어 보드 실습
39.4 AXI4-Lite를 통한 Conv Core On/Off 제어  
39.5 UART로 레지스터 상태 출력  
39.6 Level 2 평가 기준  

### Level 3: AXI DMA 포함 전체 데이터 패스 보드 실습
39.7 DDR → DMA → CNN Accelerator → DMA → DDR 전체 경로 실행  
39.8 Python 결과 대비 FPGA 출력 비교  
39.9 Level 3 평가 기준  

### Level 4: 성능 분석 및 보고서 작성
39.10 Resource Report (LUT/FF/BRAM/DSP 사용량)  
39.11 Performance Report (CNN Latency, Throughput)  
39.12 Python Golden Model 대비 bit-exact 일치 또는 ±1 LSB 이내 오차 (Ch.28 기준 적용)  
39.13 Level 4 평가 기준  

## Chapter 40. 3권 통합을 위한 인터페이스 정리와 IP Packaging

40.1 CNN Accelerator Register Map  
40.2 Memory Map  
40.3 Input Data Format (INT8 패킹 방식)  
40.4 Weight Format  
40.5 Output Format  
40.6 Timing Requirement  
40.7 Vivado IP Packager를 이용한 Custom IP 생성  
40.8 AXI4-Lite Slave 인터페이스 선언  
40.9 AXI4-Stream Master/Slave 인터페이스 선언  
40.10 IP 검증 및 패키징 완료 체크리스트  
40.11 3권 통합 체크리스트  

---

# 2권 최종 산출물

```text
SystemVerilog CNN Accelerator
INT8 Quantized CNN 연산 구조
AXI4-Lite Register Interface
AXI4-Stream CNN Data Path
AXI DMA 기반 DDR 연동
Python Golden Model 검증 환경
PS Bare-metal CNN Driver
```

---

> **연습문제 해답 파트 예정**  
> 2권 전체 집필 완료 후, 1권과 동일한 방식으로 Part 9 연습문제 해답 파트(Ch41~)를 신설할 예정이다.  
> 각 파트별 연습문제에 대한 해설, 모범 답안, 설계 코드 해설이 포함된다.
