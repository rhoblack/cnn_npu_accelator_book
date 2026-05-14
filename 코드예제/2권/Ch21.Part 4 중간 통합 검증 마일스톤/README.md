# Ch21. Part 4 중간 통합 검증 마일스톤 — 코드 예제

## 파일 목록

| 디렉토리 | 파일 | 설명 |
|---------|------|------|
| `rtl/` | `mini_pipeline_top.sv` | Part 4 통합 Top 모듈 (5블록 연결) |
| `rtl/` | `valid_delay_chain.sv` | valid 신호 N클럭 지연 유틸리티 모듈 |
| `python/` | `mini_pipeline_expected.py` | BRAM 초기화 데이터 + 기대값 생성 |
| `tb/` | `mini_pipeline_tb.sv` | 통합 Testbench (bit-exact 비교) |

## 의존 파일 (동일 Vivado 프로젝트에 포함)

| 파일 | 위치 |
|------|------|
| `addr_gen_cnn.sv` | Ch20 RTL |
| `sdp_ram.sv` | Ch18 RTL |
| `mac_array_3x3.sv` | Ch17 RTL |
| `axis_fifo.sv` | Ch19 RTL |

## 실행 방법

### 1. Python 기대값 및 BRAM 초기화 파일 생성
```bash
python python/mini_pipeline_expected.py
```
생성 파일:
- `fmap_data.mem` — Feature Map BRAM 초기화
- `weight_data.mem` — Weight BRAM 초기화
- `expected_out.txt` — 기대 Conv 결과 (INT32)

### 2. Vivado 시뮬레이션
1. 모든 RTL 파일 (Ch17~Ch21) 프로젝트에 추가
2. Simulation Source: `tb/mini_pipeline_tb.sv`
3. `.mem` 파일과 `.txt` 파일을 `<project>.sim/sim_1/behav/xsim/` 에 복사
4. Run Simulation
5. 기대 출력:
   ```
   [INFO] BRAM 초기화 완료
   [INFO] 파이프라인 시작
   [INFO] Address Generator 완료 (done=1)
   ALL 5408 OUTPUTS PASSED (bit-exact)
   ```

## 전체 레이턴시

| 단계 | 레이턴시 |
|------|--------|
| BRAM 읽기 | 1클럭 |
| MAC Array 3×3 | 3클럭 |
| Output FIFO | 1클럭 |
| **합계** | **5클럭** |
