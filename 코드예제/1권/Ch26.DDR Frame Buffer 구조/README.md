# Ch26. DDR Frame Buffer 구조 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `sw/frame_buffer.h` | Frame Buffer 메모리 맵 상수 정의 헤더 |
| `sw/frame_buffer.c` | 주소 유효성 검사 유틸리티 구현 |

## Frame Buffer 메모리 맵 (Zybo Z7-20, 720p RGB888)

| 항목 | 값 | 계산 |
|------|----|----|
| 해상도 | 1280 × 720 | - |
| bytes/pixel | 3 (RGB888) | - |
| HSIZE | 3840 bytes | 1280 × 3 |
| VSIZE | 720 lines | - |
| Stride | 3840 bytes | = HSIZE (패딩 없음) |
| Frame 크기 | 2,764,800 bytes | 3840 × 720 |
| Frame 크기 | ≈ 2.64 MB | - |

## DDR 주소 배치

```
0x1000_0000  Frame Buffer 0  (S2MM Write용)
0x1030_0000  Frame Buffer 1  (MM2S Read용)
0x1060_0000  Frame Buffer 2  (Triple Buffering용)
```

Frame 간격(FRAME_OFFSET) = 3 MB (0x0030_0000)
> Frame 크기 2.64 MB 보다 크고 1 MB 정렬

## 빌드 (Vitis Bare-metal)

1. `frame_buffer.h`와 `frame_buffer.c`를 Vitis 프로젝트 `src/` 에 복사
2. `main.c`에서 호출:

```c
#include "frame_buffer.h"

int main(void) {
    // VDMA 초기화 전에 반드시 주소 검사
    int rc = fb_init_check();
    if (rc != 0) {
        // 오류: 루프 또는 assert 처리
        while (1) {}
    }
    // 이후 VDMA 초기화 (Ch28)
    return 0;
}
```

## 예상 UART 출력

```
[FB] === Frame Buffer 주소 유효성 검사 ===
[FB] 해상도 : 1280 x 720 pixels
[FB] 포맷   : 3 bytes/pixel  HSIZE=3840  VSIZE=720  Stride=3840
[FB] Frame  : 2764800 bytes (2.64 MB)
[FB] Buffers: 3 (Double=YES, Triple=YES)
[FB] ---
[FB] OK   : Frame0   0x10000000  (2.64 MB / frame)
[FB] OK   : Frame1   0x10300000  (2.64 MB / frame)
[FB] OK   : Frame2   0x10600000  (2.64 MB / frame)
[FB] ---
[FB] 결과   : 모든 Frame Buffer 주소 유효. VDMA 초기화 진행.
[FB] ========================================
```

## 픽셀 주소 계산 매크로

```c
// Frame 1, 10번째 라인, 5번째 픽셀의 R채널 주소
uint32_t r_addr = FB_PIXEL_ADDR(1, 10, 5) + 0;  // R
uint32_t g_addr = FB_PIXEL_ADDR(1, 10, 5) + 1;  // G
uint32_t b_addr = FB_PIXEL_ADDR(1, 10, 5) + 2;  // B

// 계산:
// FB_ADDR_1 = 0x10300000
// + row*stride = 10 * 3840 = 38400 = 0x9600
// + col*bpp   = 5 * 3 = 15 = 0x000F
// R 주소 = 0x10300000 + 0x9600 + 0x000F = 0x1030960F
```

## 해상도 변경 방법

`frame_buffer.h`에서 세 값만 수정:

```c
// 1920×1080 RGB888 Triple Buffering으로 변경
#define FB_WIDTH              1920u
#define FB_HEIGHT             1080u
#define FB_BYTES_PER_PIXEL    3u
// FRAME_OFFSET도 조정 필요: 1920*1080*3 = 6,220,800 bytes → 7MB로 설정
#define FB_FRAME_OFFSET       0x00700000UL  // 7 MB
```

## 관련 챕터

- Chapter 26: DDR Frame Buffer 구조 (이 챕터)
- Chapter 27: AXI VDMA 구조 (HSIZE/VSIZE/Stride 레지스터 설정)
- Chapter 28: PS에서 Bare-metal로 VDMA 제어 (FB_ADDR_* 사용)
