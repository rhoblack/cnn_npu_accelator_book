# Ch18. CNN 결과 해석 — 코드 예제

## 파일 목록

### sw/ — Bare-metal C 드라이버
| 파일 | 설명 |
|------|------|
| `cnn_result.h` | 결과 해석 API 헤더 |
| `cnn_result.c` | Argmax, Confidence, UART/LED 출력, 통계 구현 |

### python/ — 검증 스크립트
| 파일 | 설명 |
|------|------|
| `result_verify.py` | UART 로그 파싱 및 Python Argmax 비교 |

## 빌드 방법

```
의존성: xil_cache.h, xil_printf.h, limits.h
GPIO_LED_BASE 주소: Vivado Block Design Address Editor에서 확인
```

## 사용 예시

```c
led_init();

// 추론 완료 후
int32_t scores[10];
cnn_read_scores(scores, 10);
int label = cnn_argmax(scores, 10);
uint8_t conf = cnn_confidence_approx(scores, 10, label);
cnn_print_result(frame_id, label, conf, scores);
led_show_confidence(label, conf);
```

## Python 실행

```bash
python result_verify.py             # 내장 테스트
python result_verify.py capture.txt # UART 로그 검증
```
