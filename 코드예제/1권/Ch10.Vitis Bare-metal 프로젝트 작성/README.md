# Ch10. Vitis Bare-metal 프로젝트 작성 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/vitis_project_template.c` | Vitis 프로젝트 템플릿 (BSP 헤더 순서, DBG 매크로, 읽백 검증, Timeout 폴링) |
| `python/vitis_project_helper.py` | XSCT 스크립트 생성, ELF 크기 분석, 트러블슈팅 체크리스트 |

## 빌드 방법

### sw/vitis_project_template.c (Vitis Bare-metal)

1. Vitis -> New Application Project (Standalone BSP)
2. `vitis_project_template.c`를 프로젝트 소스로 추가
3. `FILTER_BASE` (0x43C00000)를 Vivado Address Editor에서 확인한 실제 주소로 수정
4. `GPIO_DEV_ID`는 `xparameters.h`의 `XPAR_AXI_GPIO_0_DEVICE_ID`를 그대로 사용
5. 디버깅 출력 활성화: Project Properties -> C/C++ Build -> Settings
   -> ARM gcc compiler -> Symbols -> `-DDEBUG_MODE` 추가
6. Build -> Run (UART 터미널 115200 baud)

### python/vitis_project_helper.py

```powershell
cd python
python vitis_project_helper.py
```

## 예상 UART 출력 (vitis_project_template.c)

```
=== Vitis Project Template ===
CPU Clock: 666666687 Hz
[FILTER] 초기화 완료 (임계값=128)
[BOOT] 초기화 완료  소요 시간: 142 us
[MODE] GRAY  (loop=23)
[MODE] SOBEL  (loop=41)
```

DEBUG_MODE 빌드 시 추가 출력:
```
[DBG] GPIO 초기화 완료 (DeviceID=0x0000)
[REG] FILTER_CTRL          = 0x00000005  (addr=0x43C00000)
[REG] FILTER_THRESH        = 0x00000080  (addr=0x43C00004)
[DBG] frame_active 확인 (1253 us 소요)
```

## 핵심 패턴

| 패턴 | 설명 |
|------|------|
| BSP 헤더 순서 | 표준 C -> Xilinx 공통 -> 드라이버 순서로 포함 |
| `DBG` / `DBG_REG` 매크로 | `-DDEBUG_MODE` 없으면 컴파일에서 완전히 제거 |
| 읽백 검증 | 레지스터에 쓴 후 읽어서 값을 비교 — AXI 연결 오류 즉시 감지 |
| Timeout 폴링 | `XTime_GetTime()` 기반 경과 시간 측정으로 무한 대기 방지 |
| `XGpio` 드라이버 | BSP 드라이버 함수로 GPIO 제어 (`XGpio_DiscreteRead/Write`) |
| 오류 코드 패턴 | 초기화 실패 시 즉시 `while(1)` + 힌트 메시지 출력 |

## 관련 챕터

- Chapter 10: Vitis Bare-metal 프로젝트 작성
- Chapter 9: Non-OS Bare-metal 실행 구조 (실행 흐름 이해)
- Chapter 11: Memory-mapped I/O와 volatile (직접 포인터 접근 심화)
- Chapter 12: PS에서 PL 제어하기 (AXI4-Lite 레지스터 제어)
