# Ch15. Testbench 기초 — 코드 예제

## 파일 목록

### tb/
| 파일 | 설명 |
|------|------|
| `tb_standard_template.sv` | Part 4~6 전체에서 사용할 표준 Testbench 템플릿 |

### python/
| 파일 | 설명 |
|------|------|
| `gen_test_vectors.py` | MAC Unit + Conv 테스트 벡터 생성, RTL 결과 비교 |

## 사용 방법

### 1. 테스트 벡터 생성

```bash
cd 코드예제/2권/Ch15.Testbench 기초/python
python gen_test_vectors.py
```

생성 파일:
- `mac_input_a.mem` — MAC 입력 A (INT8)
- `mac_input_b.mem` — MAC 입력 B (INT8)
- `mac_expected.mem` — MAC 기대 출력 (INT16)
- `conv_input.mem` — Convolution 입력 (INT8)
- `conv_weight.mem` — Convolution 가중치 (INT8)
- `conv_expected.mem` — Convolution 기대 출력 (INT32)

### 2. Testbench 템플릿 사용

1. `tb_standard_template.sv`를 복사한다.
2. `<MODULE_NAME>`을 실제 모듈명으로 교체한다.
3. DUT 포트 신호를 실제 모듈 포트에 맞게 수정한다.
4. 테스트 케이스 섹션에 자극과 check 호출을 추가한다.

### 3. RTL 결과 비교

Vivado 시뮬레이션 후 `rtl_mac_output.mem`이 생성되면:

```python
from gen_test_vectors import compare_results
compare_results("mac_expected.mem", "rtl_mac_output.mem", bits=16, tolerance=1)
```

## 표준 Testbench 구조 (8개 섹션)

```
1. 파라미터 및 상수 (CLK_PERIOD, TIMEOUT_NS)
2. DUT 포트 신호 선언
3. DUT 인스턴스화
4. 클럭 생성
5. 공통 태스크 (wait_clk, do_reset, check_exact, check_within_1lsb)
6. File I/O 벡터 ($readmemh)
7. 메인 자극 시퀀스
8. 최종 요약 + 타임아웃
```

## Part 4~6 Testbench 파일명 규칙

| 챕터 | Testbench 파일명 |
|------|-----------------|
| Ch16 | `tb_mac_unit.sv` |
| Ch17 | `tb_mac_array.sv` |
| Ch18 | `tb_bram_buffer.sv` |
| Ch19 | `tb_fifo_sv.sv` |
| Ch20 | `tb_addr_gen.sv` |
| Ch23 | `tb_conv_core.sv` |
