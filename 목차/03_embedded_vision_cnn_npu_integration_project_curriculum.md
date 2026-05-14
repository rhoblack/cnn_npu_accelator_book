# 3권. 임베디드 비전 CNN NPU 통합 프로젝트

## 부제
**PS 통합 제어, Pcam 영상 입력, CNN 가속기, HDMI Overlay 최종 FPGA 시스템 구현**

---

## 3권 목표

학생이 1권의 영상 시스템과 2권의 CNN 가속기를 통합해서 **Pcam 영상 기반 CNN 추론 결과를 HDMI 화면에 표시**할 수 있게 한다.

---

## 3권 최종 시스템

```text
ARM Cortex-A9 PS
    ↓
Bare-metal Main Loop
    ↓
영상 시스템 + CNN 가속기 + HDMI Overlay 통합 제어

Pcam 5C
    ↓
MIPI CSI-2 RX IP
    ↓
AXI4-Stream Video
    ↓
VDMA
    ↓
DDR Frame Buffer
    ↓
ROI / Resize / Grayscale / Quantization
    ↓
AXI DMA
    ↓
CNN Accelerator
    ↓
Classification Result
    ↓
HDMI Overlay
    ↓
Monitor
```

---

# Part 1. 1권과 2권 결과물 통합 준비
## 40시간

## Chapter 1. 최종 통합 시스템 개요

1.1 3권의 목표  
1.2 1권 영상처리 시스템 복습  
1.3 2권 CNN Accelerator 복습  
1.4 최종 시스템 Block Diagram  
1.5 PS의 통합 제어 역할  
1.6 Video Stream과 CNN Stream 차이  
1.7 통합에서 가장 어려운 문제  
1.8 최종 프로젝트 Level 구조  
1.9 본 교재 전권 예제 모델 재확인 — MNIST 28×28, 단일 Conv Layer  
1.10 2권에서 완성한 CNN Accelerator의 인터페이스 요약  

## Chapter 2. Reference/IP 기반 영역과 직접 설계 영역 구분

2.1 MIPI CSI-2 Receiver는 IP 기반 사용  
2.2 HDMI TX는 IP 기반 사용  
2.3 VDMA는 Xilinx IP 기반 사용  
2.4 CNN Accelerator는 직접 설계 결과 사용  
2.5 ROI / Resize / Quantization은 직접 구현  
2.6 HDMI Overlay는 직접 구현  
2.7 PS 통합 제어 코드는 직접 작성  
2.8 통합 범위 확정  

## Chapter 3. 통합 설계 사양서 작성

3.1 System Specification  
3.2 Interface Specification  
3.3 Register Map  
3.4 Memory Map  
3.5 Data Format  
3.6 Timing Requirement  
3.7 Verification Plan  
3.8 팀별 역할 분담  
3.9 최종 보고서 템플릿  

## Chapter 4. 통합 프로젝트 개발 환경 구성

4.1 1권 Vivado Project 정리  
4.2 2권 CNN IP 정리  
4.3 Vivado IP Packager로 CNN Accelerator Custom IP 생성 실습  
4.4 Block Design에 CNN IP 삽입 및 AXI4-Lite / AXI4-Stream 연결  
4.5 공통 Repository 구조  
4.6 Vivado 버전 고정  
4.7 IP Upgrade 관리  
4.8 Build / Simulation / Bitstream 관리  
4.9 합성 통과 확인 — 첫 번째 3권 FPGA 실습  
4.10 통합 Testbench 검증 — AXI4-Lite 레지스터 접근 Behavioral Simulation 확인  
4.11 AXI4-Stream 데이터 패스 기본 동작 Simulation 확인  

---

# Part 2. PS 기반 영상 시스템과 CNN Accelerator 통합 제어
## 50시간

## Chapter 5. 통합 시스템 HP Port 배분과 DDR 메모리 계획

5.1 Zynq-7020 HP Port (HP0~HP3) 구조  
5.2 VDMA HP Port 배정 (영상 경로)  
5.3 AXI DMA HP Port 배정 (CNN 데이터 경로)  
5.4 HP Port 동시 사용 시 DDR Bandwidth 경합  
5.5 DDR 1GB 주소 구획 설계  
    - 0x1000_0000~: VDMA Frame Buffer  
    - 0x2000_0000~: CNN Input Buffer  
    - 0x2100_0000~: CNN Weight Buffer  
    - 0x2200_0000~: CNN Output Buffer  
5.6 DMA Buffer Alignment 기준  
5.7 Cache 관리 구간 설정  
5.8 HP Port 배분 검증 방법  

## Chapter 6. PS 통합 제어 구조

6.1 PS가 제어하는 하드웨어 목록  
6.2 Pcam 설정  
6.3 VDMA 설정  
6.4 Frame Buffer 설정  
6.5 영상 필터 설정  
6.6 CNN Accelerator 설정  
6.7 AXI DMA 설정  
6.8 HDMI Overlay 설정  
6.9 UART 디버깅 출력  
6.10 ILA를 통한 통합 시스템 AXI 버스 관찰  
6.11 통합 시스템 디버깅 체크리스트  

## Chapter 7. Bare-metal Main Loop 설계

7.1 Frame 단위 처리 구조  
7.2 새 Frame 확인  
7.3 ROI 추출 호출  
7.4 CNN 입력 생성  
7.5 CNN Accelerator 실행  
7.6 결과 해석  
7.7 HDMI Overlay 업데이트  
7.8 FPS / 상태 출력  
7.9 Error Handling  
7.10 Frame 처리 루프 UART 로그 출력 실습  
7.11 FPS 측정 방법 (Timer 기반)  

## Chapter 8. 통합 Memory Map 설계

8.1 Frame Buffer 베이스 주소 확정 (Ch.05 설계 결과 적용)  
8.2 CNN Input / Weight / Output Buffer 주소 확정 (Ch.05 결과 적용)  
8.3 Overlay Buffer 추가 주소 할당  
8.4 최종 Memory Map 문서화 — 헤더 파일(`memory_map.h`) 작성  
8.5 DMA Buffer Alignment 검증  
8.6 Cache 관리 구간 설정  
8.7 PS 코드에서 사용하는 주소 상수 매크로 정의  
8.8 Memory Map 유효성 테스트 (각 버퍼 Write/Read 확인)  

## Chapter 9. 통합 Register Map 설계

9.1 영상 필터 Control Register  
9.2 CNN Accelerator Register  
9.3 DMA Control  
9.4 VDMA Status  
9.5 Overlay Control  
9.6 Error Status  
9.7 Debug Register  
9.8 Register Map 검증  

---

# Part 3. 카메라 영상에서 CNN 입력 만들기
## 50시간

## Chapter 10. Frame Buffer에서 영상 데이터 읽기

10.1 VDMA Frame Buffer 구조 복습  
10.2 DDR Frame Address  
10.3 Pixel Address 계산  
10.4 RGB888 데이터 읽기  
10.5 Bare-metal에서 Frame 접근  
10.6 Cache 문제  
10.7 Frame Dump 디버깅  
10.8 PC에서 Frame 확인  
10.9 Frame Dump → UART → PC Python 이미지 렌더링 실습  
10.10 Cache Flush/Invalidate 적용 위치 확인  

## Chapter 11. ROI 추출

11.1 전체 영상과 CNN 입력 크기 차이  
11.2 ROI란 무엇인가  
11.3 Center ROI  
11.4 사용자 지정 ROI  
11.5 좌표 계산  
11.6 ROI 영역 표시  
11.7 ROI Debug 방법  
11.8 ROI 결과 저장  

## Chapter 12. Grayscale 변환과 정규화

12.1 RGB to Grayscale  
12.2 밝기 정규화  
12.3 입력 데이터 범위 변환  
12.4 0~255 데이터 처리  
12.5 CNN 입력 포맷으로 변환  
12.6 PS 처리 방식  
12.7 PL 처리 방식 비교  
12.8 검증 방법  

## Chapter 13. Resize / Downsampling

13.1 CNN 입력 크기 결정  
13.2 28×28  
13.3 32×32  
13.4 64×64  
13.4a 종횡비(Aspect Ratio) 유지 Crop + Resize vs 직접 Resize 비교  
13.4b 종횡비 불일치 시 CNN 인식 성능 저하 원인  
13.5 Nearest Neighbor Resize  
13.6 단순 Downsampling  
13.7 하드웨어 친화적 Resize 방식  
13.8 Resize 결과 검증  

## Chapter 14. INT8 Quantization

14.1 2권 Quantization 복습  
14.2 카메라 입력 데이터 Quantization  
14.3 Scale 적용  
14.3a 2권 Ch.9 Quantization 복습 — Symmetric Quantization  
14.3b 카메라 입력(0~255)에서 왜 비대칭 Quantization이 필요한가  
14.4 Zero Point 개념  
14.5 Saturation  
14.6 CNN Input Buffer 생성  
14.7 Quantized Input 저장  
14.8 Python 결과와 비교  
14.9 2권 Python Golden Model 재사용 방법 — 3권에서 확장하는 방식  

---

# Part 4. CNN Accelerator 실행과 결과 해석
## 45시간

## Chapter 15. CNN Input Buffer 설계

15.1 ROI 데이터 저장  
15.2 CNN 입력 크기 맞추기  
15.3 BRAM Buffer 방식  
15.4 DDR Buffer 방식  
15.5 Buffer Address 관리  
15.6 Frame 단위 CNN 실행  
15.7 Buffer 유효성 검증  
15.8 데이터 포맷 체크  

## Chapter 16. AXI DMA로 CNN 입력 전송

16.1 Input Buffer에서 DMA 전송  
16.2 MM2S 설정  
16.3 Output Buffer 설정  
16.4 S2MM 설정  
16.5 Cache Flush  
16.6 Cache Invalidate  
16.7 DMA 완료 Polling  
16.8 DMA 오류 디버깅  

## Chapter 17. CNN Accelerator 실행 제어

17.1 AXI4-Lite Register 설정  
17.2 Input Address  
17.3 Weight Address  
17.4 Output Address  
17.5 Image Size  
17.6 Config 설정  
17.7 Start  
17.8 Busy  
17.9 Done  
17.10 Timeout 처리  

## Chapter 18. CNN 결과 해석

18.1 Output Feature Map  
18.2 Class Score  
18.3 Argmax  
18.4 Confidence 값  
18.5 UART 출력  
18.6 LED 출력  
18.7 결과 검증  
18.8 오분류 분석  

## Chapter 19. FPGA CNN 추론 정확도 평가

19.1 테스트 이미지셋 준비 (MNIST 테스트 데이터 일부)  
19.2 FPGA 출력 vs Python 모델 Top-1 일치율 측정  
19.3 출력 오차 분포 분석  
19.4 오분류 원인 분석 — Quantization 오차 vs 모델 한계  
19.5 정확도 보고서 작성  

---

# Part 5. HDMI Overlay와 결과 표시
## 35시간

## Chapter 20. HDMI Overlay 개념

20.1 Overlay란 무엇인가  
20.2 Frame Buffer에 결과 표시  
20.3 색상 박스 표시  
20.4 ROI 박스 표시  
20.5 결과 위치 표시  
20.6 Overlay Buffer 방식  
20.7 직접 Pixel Write 방식  
20.8 Overlay Debug  
20.9 ILA를 이용한 Overlay 픽셀 쓰기 타이밍 확인  

## Chapter 21. 간단한 문자와 숫자 표시

21.1 Bitmap Font  
21.2 숫자 표시  
21.3 Class 결과 표시  
21.4 Confidence 표시  
21.5 Overlay 색상 설정  
21.6 화면 좌표 계산  
21.7 Text Rendering 기초  
21.8 HDMI 출력 확인  

## Chapter 22. CNN 결과 HDMI 출력

22.1 Classification 결과 표시  
22.2 ROI 영역 표시  
22.3 정상 / 오류 상태 표시  
22.4 Processing Time 표시  
22.5 FPS 표시  
22.6 HDMI Output Debugging  
22.7 Overlay 성능 측정  
22.8 최종 화면 구성  

---

# Part 6. 최종 시스템 성능 분석과 안정화
## 40시간

## Chapter 23. 성능 측정

23.1 Timer 사용  
23.2 Frame Latency  
23.3 CNN Latency  
23.4 DMA Transfer Time  
23.5 VDMA Frame Time  
23.6 Overlay Time  
23.7 FPS 계산  
23.8 Throughput 계산  

## Chapter 24. FPGA Resource 분석

24.1 LUT  
24.2 FF  
24.3 BRAM  
24.4 DSP  
24.5 Utilization Report  
24.6 Power Report  
24.7 병목 분석  
24.8 최적화 우선순위 선정  

## Chapter 25. Clock 도메인 분석과 Reset 동기화
## 20시간

25.1 PS FCLK  
25.2 AXI Clock  
25.3 Pixel Clock  
25.4 CNN Core Clock  
25.5 Reset 동기화 — Asynchronous Assert / Synchronous De-assert 패턴  
25.6 Clock Domain Crossing 주의사항 (2권 Ch.14 CDC 복습)  
25.7 ILA를 이용한 CDC 신호 관찰 실습  

## Chapter 26. Timing Closure 실전 — XDC 작성과 Timing Report 분석
## 20시간

26.1 Critical Path 분석  
26.2 Pipeline 추가로 Timing 개선  
26.3 Timing Report 분석  
26.4 Vivado XDC Timing Constraint 작성 — create_clock, create_generated_clock  
26.5 set_false_path / set_max_delay 사용 시점  
26.6 Timing Closure 실패 시 Pipeline 추가 방법  
26.7 통합 시스템 전체 Timing Constraint 파일 작성  

## Chapter 27. 전원, 발열, 보드 안정화

27.1 외부 5V 전원 사용  
27.2 USB 전원 한계  
27.3 팬 / 방열판 확인  
27.4 장시간 실습 시 발열 문제  
27.5 보드 리셋 문제  
27.6 HDMI 연결 안정성  
27.7 Pcam 연결 안정성  
27.8 실습실 운영 체크리스트  

---

# Part 7. 3권 최종 프로젝트
## 45시간

## Chapter 28. 최종 프로젝트 Level 1

28.1 Pcam to HDMI 동작  
28.2 영상 필터 적용  
28.3 ROI 박스 표시  
28.4 기본 영상 시스템 완성  
28.5 Level 1 평가 기준  

## Chapter 29. 최종 프로젝트 Level 2

29.1 CNN Accelerator 단독 실행  
29.2 DDR 이미지 기반 CNN 추론  
29.3 UART 결과 출력  
29.4 Python Golden Model 비교  
29.5 Level 2 평가 기준  

## Chapter 30. 최종 프로젝트 Level 2.5 — 카메라 단일 프레임 CNN 추론

30.1 VDMA로 Pcam 프레임 1장 DDR에 캡처  
30.2 캡처된 프레임에서 ROI 추출 → Resize → Quantization  
30.3 CNN Accelerator에 입력 전송 및 실행  
30.4 UART로 분류 결과 출력  
30.5 Python Golden Model과 결과 비교  
30.6 Level 2.5 평가 기준  

## Chapter 31. 최종 프로젝트 Level 3

31.1 Pcam Frame에서 CNN 입력 생성  
31.2 ROI 추출  
31.3 Resize  
31.4 Quantization  
31.5 CNN Accelerator 실행  
31.6 UART / LED 결과 출력  
31.7 ILA로 CNN 입력 데이터 패스 확인  
31.8 Level 3 평가 기준  

## Chapter 32. 최종 프로젝트 Level 4

32.1 Pcam + CNN + HDMI Overlay  
32.2 Classification 결과 화면 표시  
32.3 FPS 측정  
32.4 Latency 측정  
32.5 Resource 분석  
32.6 최종 데모  
32.7 Level 4 평가 기준  

## Chapter 33. 최종 발표와 보고서 작성

33.1 System Architecture Report  
33.2 Interface Specification  
33.3 Register Map  
33.4 Memory Map  
33.5 Verification Report  
33.6 FPGA Implementation Report  
33.7 Performance Report  
33.8 발표 자료 작성  
33.9 코드 리뷰  
33.10 개선 방향 정리  
33.11 향후 발전 방향 — 2개 Layer CNN 확장 방법  
33.12 INT8 → INT16으로 정확도 향상 방법  
33.13 PYNQ / Vitis AI 소개 — 다음 단계 학습 가이드  

---

# 3권 최종 산출물

```text
PS 통합 제어 Bare-metal Main Loop
Pcam 기반 실시간 영상 입력
ROI / Resize / Quantization
CNN Accelerator 연동
CNN 결과 UART / LED / HDMI 표시
HDMI Overlay
FPS / Latency / Resource 분석
최종 프로젝트 보고서
```

---

> **연습문제 해답 파트 예정**  
> 3권 전체 집필 완료 후, 1권과 동일한 방식으로 Part 8 연습문제 해답 파트(Ch34~)를 신설할 예정이다.  
> 각 파트별 연습문제에 대한 해설, 모범 답안, 통합 시스템 설계 해설이 포함된다.
