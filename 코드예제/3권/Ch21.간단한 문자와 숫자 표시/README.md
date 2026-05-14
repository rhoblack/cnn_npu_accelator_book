# Ch21. 간단한 문자와 숫자 표시 — 코드 예제

## 파일 목록

| 파일 | 언어 | 설명 |
|------|------|------|
| sw/font.h | C | 8×8 Bitmap Font 헤더 (인터페이스) |
| sw/font.c | C | 폰트 테이블 + draw_char + draw_string + int_to_str |
| sw/text_overlay.c | C | CNN 결과 텍스트 Overlay 고수준 함수 |
| python/font_verify.py | Python | 폰트 렌더링 검증 + CNN 레이블 레이아웃 시각화 |

## 빌드 방법 (Vitis Bare-metal)

1. sw/font.h, sw/font.c, sw/text_overlay.c를 Vitis 프로젝트 src/ 에 복사
2. Ch20의 overlay.h, overlay.c도 함께 포함
3. memory_map.h에서 FB_WIDTH, FB_HEIGHT, FRAME_BUFFER_BASE 확인
4. main.c에서 `#include "font.h"` 및 `#include "text_overlay.h"` 추가

## Python 시뮬레이터 실행

```
cd python
pip install numpy Pillow
python font_verify.py
```

출력:
- 폰트 비트 패턴 (콘솔)
- test_digits.png (숫자 0~9 렌더링, 3가지 scale)
- test_cnn_label.png (CNN 결과 Overlay 레이아웃 미리보기)

## 의존성

- Ch20의 overlay.h / overlay.c
- Xilinx xil_cache.h (Vitis BSP)
- numpy >= 1.20
- Pillow >= 8.0
