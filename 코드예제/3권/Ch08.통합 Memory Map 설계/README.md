# Ch08. 통합 Memory Map 설계 — 코드예제

## 파일 목록

| 폴더 | 파일 | 설명 |
|------|------|------|
| sw/ | memory_map_final.h | 최종 확정 DDR 메모리 맵 (컴파일 타임 검증 포함) |
| sw/ | memory_map_test.c | 각 버퍼 Write/Read 유효성 테스트 |

## 빌드 / 실행 방법

```
1. memory_map_final.h를 프로젝트의 include 경로에 추가
2. memory_map_test.c를 src/ 폴더에 추가
3. main.c에서:
     if (memory_map_test_all() != XST_SUCCESS) { while(1); }
   를 platform_init_all() 후, main_loop_run() 전에 호출
4. 모든 버퍼 [PASS] 확인 후 Main Loop 진행
```

## 주요 매크로

| 매크로 | 설명 |
|--------|------|
| FRAME_R/G/B(base,x,y) | Frame Buffer RGB 픽셀 읽기 |
| CNN_INPUT_PTR(row,col) | CNN Input int8 포인터 |
| CONV_OUT_PTR(ch,row,col) | Conv Output int16 포인터 |
| FC_SCORE_PTR(cls) | FC 출력 int32 포인터 |
| OVERLAY_SET_PIX(x,y,argb) | Overlay ARGB 픽셀 설정 |
| ARGB(a,r,g,b) | ARGB32 값 조합 |
| ARGB_GREEN/RED/WHITE 등 | 사전 정의 색상 |
