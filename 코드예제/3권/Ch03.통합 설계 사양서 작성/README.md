# Ch03. 통합 설계 사양서 작성 — 코드 예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `python/generate_spec_doc.py` | 통합 설계 사양서 Markdown 파일 자동 생성 스크립트 |
| `sw/memory_map.h` | DDR Memory Map C 헤더 파일 (3권 통합 시스템용) |

## 빌드 및 실행 방법

### Python (generate_spec_doc.py)

```
cd python
python generate_spec_doc.py [출력_폴더]
```

기본 출력 폴더: `docs/`

생성 파일:
- `docs/interface_spec.md`
- `docs/register_map.md`
- `docs/memory_map.md`
- `docs/verification_plan.md`

### C (memory_map.h)

Xilinx Vitis 프로젝트에 `include` 경로를 설정하고 다음과 같이 사용:

```c
#include "memory_map.h"

// Frame Buffer 픽셀 접근
volatile uint32_t *p = PIXEL_ADDR(FRAME_BUF_0_ADDR, 640, 360);
*p = 0x00FF0000;  // 빨강 픽셀

// CNN Input Buffer 접근
volatile int8_t *cnn_in = (volatile int8_t*)CNN_INPUT_ADDR;
cnn_in[CNN_INPUT_IDX(14, 14)] = 127;  // 중앙 픽셀 최대값
```

## 의존성

- Python: 표준 라이브러리만 사용
- C: `stdint.h` (Vitis BSP 포함)

## 주의사항

- `memory_map.h`의 주소 상수는 Chapter 3 설계 초안 값입니다.
  Ch.05(HP Port 배분과 DDR 메모리 계획)에서 최종 확정 후 업데이트하세요.
- Vivado Address Editor에서 생성된 `xparameters.h`와 주소가 일치하는지
  반드시 확인하세요. IP 베이스 주소는 Block Design에 따라 다릅니다.
