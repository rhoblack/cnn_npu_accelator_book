# Ch02. Reference IP 기반 영역과 직접 설계 영역 구분 — 코드 예제

## 파일 목록

| 경로 | 설명 |
|------|------|
| `python/integration_scope_check.py` | 1권/2권 산출물 파일 존재 여부 자동 확인 스크립트 |
| `sw/overlay_basic.c` | PS 직접 픽셀 쓰기 방식 HDMI Overlay 기본 구현 |

## 빌드 및 실행 방법

### Python (integration_scope_check.py)

```
cd python
python integration_scope_check.py [프로젝트_루트_경로]
```

프로젝트 루트를 지정하지 않으면 현재 디렉토리에서 파일을 탐색합니다.

출력:
- 1권/2권 산출물 체크리스트 (터미널)
- `integration_checklist.json` (결과 파일)

### C (overlay_basic.c)

Xilinx Vitis 프로젝트에 추가하여 사용:
1. `overlay_basic.c`와 함께 `overlay_basic.h` 헤더를 작성 (함수 선언 포함)
2. BSP에 `xil_cache` 포함 확인
3. `overlay_init()`으로 컨텍스트 초기화 후 `draw_*` 함수 호출

```c
// 사용 예시
overlay_ctx_t ctx;
overlay_init(&ctx, (uint32_t*)VDMA_FRAME_BUF_BASE, 1280, 720);
overlay_cnn_result(&ctx, 400, 200, 200, 200, 7, 95);
overlay_flush_cache(&ctx);
```

## 의존성

- Python: 표준 라이브러리만 사용 (추가 설치 불필요)
- C: Xilinx Vitis 2022.1, Zynq-7020 BSP, xil_cache

## 주의사항

- `overlay_basic.c`의 `draw_digit` 함수는 0~9 숫자만 지원합니다.
  전체 알파벳 폰트가 필요하면 5×7 비트맵 폰트 테이블을 확장하세요.
- Cache Flush (`overlay_flush_cache`) 호출을 잊으면 VDMA가 오래된 데이터를
  읽어 화면에 Overlay가 표시되지 않습니다.
