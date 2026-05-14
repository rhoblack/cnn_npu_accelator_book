# Ch13. FSM과 Controller 설계 — 코드 예제

## 파일 목록

### rtl/
| 파일 | 설명 |
|------|------|
| `layer_controller_full.sv` | Start/Busy/Done + Timeout + Error 완전 구현 Layer Controller |

### tb/
| 파일 | 설명 |
|------|------|
| `tb_layer_controller_full.sv` | 정상 흐름 + Timeout 오류 검증 Testbench |

## 시뮬레이션 실행 순서

```
1. layer_controller_full.sv
2. tb_layer_controller_full.sv  (Simulation Only)
```

## 파라미터 설명

| 파라미터 | 기본값 | 설명 |
|---------|-------|------|
| `TIMEOUT_CLOCKS` | 1000 | 타임아웃 클럭 수 (100 MHz에서 10 us) |
| `KERNEL_SQ` | 9 | 3×3 Convolution MAC 연산 클럭 수 |
| `WEIGHT_NUM` | 9 | 가중치 수 |

## 시뮬레이션 결과 확인 사항

1. 정상 흐름:
   - IDLE → LOAD_WEIGHT → LOAD_INPUT → COMPUTE → STORE_OUTPUT → DONE → IDLE
   - 각 단계에서 올바른 enable 신호가 활성화되는가?
   - COMPUTE 단계에서 정확히 KERNEL_SQ 클럭 후 STORE_OUTPUT으로 전이하는가?

2. Timeout 흐름:
   - LOAD_WEIGHT에서 load_weight_done이 오지 않으면 TIMEOUT_CLOCKS 후 ERROR 전이하는가?
   - error_code가 ERR_TIMEOUT_WEIGHT(4'h1)로 설정되는가?
   - sw_reset 후 IDLE로 복귀하는가?

## 보드 실습 주의사항

- TIMEOUT_CLOCKS를 보드 실습에서는 1000 이상으로 설정할 것 (10 us 이상)
- 테스트벤치에서는 20으로 설정하여 빠른 시뮬레이션 가능
