# AI CNN NPU Accelerator Book

Zybo Z7-20 보드에서 영상 입력, FPGA 영상처리, CNN NPU 가속기, HDMI Overlay까지 단계적으로 구현하는 실습형 교재 프로젝트입니다.

이 저장소는 3권 구성의 원고, 코드 예제, 목차, 참고자료, 진행현황 문서를 함께 담고 있습니다. 최종 목표는 Pcam 5C 카메라 영상을 입력으로 받아 FPGA/PS 통합 시스템에서 CNN 추론을 수행하고, 그 결과를 HDMI 화면에 표시하는 임베디드 비전 CNN NPU 시스템을 만드는 것입니다.

## 전체 구성

| 권 | 주제 | 챕터 | 목표 |
| --- | --- | ---: | --- |
| 1권 | Zybo Z7-20 기반 Non-OS 영상처리 시스템 | 36 | Pcam 입력, HDMI 출력, AXI4-Stream Video, VDMA, DDR Frame Buffer, PL 영상 필터 구현 |
| 2권 | SystemVerilog 기반 CNN NPU Accelerator 설계 | 48 | Fixed-point CNN 연산, RTL 블록, Python Golden Model, AXI4-Lite/AXI4-Stream/AXI DMA 통합 |
| 3권 | Embedded Vision CNN NPU 통합 프로젝트 | 40 | 1권 영상 시스템과 2권 CNN Accelerator를 통합해 최종 FPGA 비전 시스템 구현 |

총 124개 챕터와 권별 코드 예제를 포함합니다.

## 최종 시스템

```text
Pcam 5C
  -> MIPI CSI-2 RX
  -> AXI4-Stream Video
  -> VDMA
  -> DDR Frame Buffer
  -> ROI / Resize / Grayscale / INT8 Quantization
  -> AXI DMA
  -> CNN Accelerator
  -> Classification Result
  -> HDMI Overlay
  -> HDMI Monitor

ARM Cortex-A9 PS
  -> Bare-metal Control
  -> VDMA / DMA / CNN IP / Overlay 제어
  -> 디버깅, 성능 측정, 통합 상태 관리
```

## 학습 흐름

### 1권: Non-OS 영상처리 시스템

Zybo Z7-20 보드와 Vivado/Vitis 환경을 준비한 뒤, Pcam 5C 입력과 HDMI 출력을 기준으로 FPGA 영상처리 시스템을 구성합니다.

주요 내용:

- Zynq PS/PL 구조와 Bare-metal 제어
- Pcam 5C, MIPI CSI-2, HDMI 출력 구조
- AXI4-Stream Video 신호와 디버깅
- RGB to Grayscale, Threshold, Brightness, 3x3 필터, Sobel 필터
- AXI VDMA와 DDR Frame Buffer 제어
- 1권 최종 영상처리 프로젝트

### 2권: CNN NPU Accelerator 설계

Python Golden Model에서 시작해 SystemVerilog RTL로 CNN 가속기를 직접 구성하고, PS에서 AXI4-Lite와 AXI DMA로 제어하는 구조까지 확장합니다.

주요 내용:

- MNIST 기반 교육용 CNN 모델
- Fixed-point, INT8 Quantization, accumulator bit width
- MAC Unit, MAC Array, BRAM Buffer, FIFO, Address Generator
- 3x3 Convolution Core, ReLU, Max Pooling, Multi-channel Convolution
- Python Golden Model과 RTL File I/O 검증
- AXI4-Lite Register Interface, AXI4-Stream CNN Core, AXI DMA 통합
- 2권 최종 CNN NPU 프로젝트와 IP Packaging

### 3권: Embedded Vision CNN NPU 통합

1권의 영상 시스템과 2권의 CNN Accelerator를 하나의 시스템으로 통합합니다. 카메라 프레임에서 CNN 입력을 생성하고, 추론 결과를 HDMI 화면에 Overlay하는 최종 프로젝트를 완성합니다.

주요 내용:

- 통합 시스템 사양서, Memory Map, Register Map
- HP Port 배분과 DDR 메모리 계획
- Frame Buffer에서 ROI 추출, Grayscale, Resize, Quantization
- AXI DMA를 통한 CNN 입력 전송과 결과 수신
- CNN 결과 해석과 HDMI Overlay
- 성능 측정, FPGA Resource 분석, Timing Closure
- 최종 프로젝트 Level 1~4

## 저장소 구조

```text
.
├── 1권/              # 1권 본문 원고
├── 2권/              # 2권 본문 원고
├── 3권/              # 3권 본문 원고
├── 코드예제/          # 권별/챕터별 실습 코드
├── 목차/              # 권별 커리큘럼 목차
├── 공통자료/
│   ├── 참고자료/      # 보드 매뉴얼, Zynq TRM, OV5640 Datasheet 등
│   └── 이미지/        # 공통 이미지 자료
├── 진행현황.md        # 전체 집필 진행 현황
└── 리뷰보고서_참고자료기반_전체리뷰.md
```

코드 예제는 대체로 다음 하위 폴더를 사용합니다.

```text
코드예제/<권>/<챕터명>/
├── rtl/       # SystemVerilog RTL
├── tb/        # Testbench
├── sw/        # Bare-metal C 코드
├── python/    # Golden Model, 분석/검증 스크립트
├── tcl/       # Vivado 자동화 스크립트
└── xdc/       # 제약 파일
```

## 대상 독자

- FPGA 기반 영상처리 시스템을 실제 보드에서 구현해보고 싶은 학습자
- Zynq PS/PL 통합, AXI, VDMA, DMA, Bare-metal 제어를 체계적으로 익히고 싶은 개발자
- CNN 연산을 RTL로 구현하고 FPGA 리소스에 맞게 최적화해보고 싶은 학습자
- 카메라 입력부터 CNN 추론, HDMI 표시까지 이어지는 임베디드 비전 프로젝트를 만들고 싶은 팀

## 사용 환경

기준 하드웨어와 도구:

- Digilent Zybo Z7-20
- Pcam 5C
- HDMI Monitor
- Vivado / Vitis
- Python
- SystemVerilog
- Bare-metal C

교재의 여러 장은 특정 Vivado/Vitis 버전을 고정해 실습하는 흐름을 전제로 합니다. 실제 보드 실습 전에는 각 장의 환경 설정, XDC, Block Design, IP 버전 조건을 확인해야 합니다.

## 참고자료

`공통자료/참고자료/`에는 교재 검토와 실습 기준으로 사용하는 주요 문서가 포함되어 있습니다.

- `zybo_z7_rm.pdf`
- `ug585_zynq7000_trm.pdf`
- `OV5640_datasheet.pdf`

## 현재 상태

`진행현황.md` 기준으로 1권, 2권, 3권 전체 원고와 연습문제 해답은 작성 완료 상태입니다.

다만 `리뷰보고서_참고자료기반_전체리뷰.md`에 정리된 것처럼, 참고자료 기반 검토에서 보드 정보, DDR 용량, DMA 순서, Frame Buffer 포맷, CNN output buffer 계약 등 수정이 필요한 항목이 발견되었습니다. 실습 기준으로 사용하기 전에는 리뷰 보고서의 Critical/High 항목을 먼저 반영하는 것을 권장합니다.

## 권장 읽기 순서

1. `목차/`에서 권별 전체 구조를 먼저 확인합니다.
2. `1권/`을 따라 Pcam-HDMI 영상 경로와 VDMA/Frame Buffer를 이해합니다.
3. `2권/`에서 CNN 연산과 RTL Accelerator를 설계합니다.
4. `3권/`에서 영상 시스템과 CNN Accelerator를 통합합니다.
5. 각 챕터의 `코드예제/`를 함께 실행하며 Python, RTL, Bare-metal C 검증 흐름을 확인합니다.
6. 최종 실습 전 `리뷰보고서_참고자료기반_전체리뷰.md`를 확인해 알려진 오류와 수정 필요 사항을 점검합니다.

## 라이선스

라이선스는 아직 명시되어 있지 않습니다. 외부 배포나 재사용 전 별도 라이선스 정책을 추가해야 합니다.
