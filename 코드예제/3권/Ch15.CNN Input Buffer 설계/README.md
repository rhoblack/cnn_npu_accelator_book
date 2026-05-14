# Ch15. CNN Input Buffer 설계 — 코드 예제

## 파일 목록

### sw/ — Bare-metal C 드라이버
| 파일 | 설명 |
|------|------|
| `cnn_input_buf.h` | API 헤더 — Buffer 상수, 구조체, 함수 선언 |
| `cnn_input_buf.c` | 구현 — init, selftest, write, swap, dump |

### python/ — 검증 스크립트
| 파일 | 설명 |
|------|------|
| `buf_verify.py` | UART 덤프 파싱 및 체크섬 검증 |

## 빌드 방법

Vitis 프로젝트에 `sw/cnn_input_buf.c`와 `sw/cnn_input_buf.h`를 추가한다.

```
Vitis BSP 의존성:
  - xil_cache.h  (Xil_DCacheFlushRange, Xil_DCacheInvalidateRange)
  - xil_printf.h
  - string.h     (memcpy, memset)
```

## 실행 방법

```c
// 시스템 초기화 시
cnn_input_buf_init();
cnn_input_buf_selftest();  // 하드웨어 검증

// 프레임 처리 시
int8_t q_data[784];        // Ch14에서 채운 배열
cnn_input_buf_write(q_data, frame_id);

// DMA 소스 주소 획득
uint32_t src_addr = cnn_input_buf_get_read_addr();

// CNN 처리 완료 후
cnn_input_buf_swap();
```

## Python 검증

```bash
python buf_verify.py             # 내장 테스트
python buf_verify.py capture.txt # UART 덤프 파일 검증
```

## 의존성

- 3권 Ch14 INT8 Quantization 결과물
- memory_map.h (DDR_CNN_INPUT_BASE 정의)
