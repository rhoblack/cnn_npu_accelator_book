# Ch18. BRAM Buffer 설계 — 코드 예제

## 파일 목록

| 디렉토리 | 파일 | 설명 |
|---------|------|------|
| `rtl/` | `sdp_ram.sv` | Simple Dual-port RAM (BRAM Inference 완성본) |
| `rtl/` | `feature_map_buf.sv` | Feature Map Buffer (28×28 INT8, BRAM) |
| `rtl/` | `multi_bank_fmap_buf.sv` | 멀티 뱅크 Feature Map Buffer (8채널 병렬) |
| `rtl/` | `ping_pong_buf.sv` | Ping-Pong Feature Map Buffer (이중 버퍼) |
| `rtl/` | `bram_cascade_deep.sv` | 깊이 방향 BRAM Cascade (대용량 버퍼) |
| `tb/` | `tb_sdp_ram.sv` | Read-after-Write 타이밍 Testbench |
| `tb/` | `tb_ping_pong.sv` | Ping-Pong Buffer 동작 검증 Testbench |
| `tb/` | `tb_multi_bank.sv` | 멀티 뱅크 병렬 읽기 Testbench |
| `python/` | `gen_coe.py` | numpy 배열 → Vivado COE 파일 생성기 |

## 빠른 시작

### 실습 18-A: Simple Dual-port BRAM 설계 검증

1. Vivado 프로젝트 생성 (Part: xc7z020clg400-1)
2. Design Source: `rtl/sdp_ram.sv`
3. Simulation Source: `tb/tb_sdp_ram.sv`
4. Run Simulation → `ALL N TESTS PASSED` 확인
5. Run Synthesis → Report Utilization → Block RAM Tile 항목 확인

### 실습 18-B: CNN Buffer 통합 시뮬레이션

1. Design Sources: `rtl/sdp_ram.sv`, `rtl/feature_map_buf.sv`
2. 2권 Ch17의 `mac_array.sv` 추가
3. 통합 Testbench 작성 후 시뮬레이션
4. BRAM 읽기 레이턴시(1클럭) + MAC 파이프라인(3클럭) = 4클럭 총 레이턴시 확인

### 실습 18-C: Ping-Pong Buffer 파이프라인 검증

1. Design Source: `rtl/ping_pong_buf.sv`
2. Simulation Source: `tb/tb_ping_pong.sv`
3. Run Simulation → `ALL TESTS PASSED` 확인
4. 파형에서 `sel`, `wr_bank`, `rd_bank` 신호 관찰

## COE 파일 생성

```
cd python
python gen_coe.py
```

생성 파일:
- `sobel_x_kernel.coe` — Sobel X 커널 (9 bytes)
- `weights_ch0.coe` — CNN 가중치 (72 bytes)
- `feature_map.coe` — 테스트용 Feature Map (784 bytes)

## BRAM Inference 핵심 조건

| 조건 | 설명 |
|------|------|
| 동기 읽기 | `always_ff @(posedge clk) dout <= mem[addr]` |
| 크기 임계값 | > 512bit (64byte) |
| 강제 지시어 | `(* ram_style = "block" *)` |
| 비동기 읽기 | `assign dout = mem[addr]` → Distributed RAM으로 강등 |

## 설계 패턴 선택 가이드

| 버퍼 유형 | 권장 패턴 | BRAM 수 | 대역폭 |
|---------|---------|--------|--------|
| 단일 채널 Feature Map | SDP 1개 | 1 | 8bit/clk |
| 8채널 Feature Map | 멀티 뱅크 | 8 | 64bit/clk |
| 프레임 파이프라인 | Ping-Pong | 2 | 충돌 없음 |
| 대용량 (>4.5KB) | BRAM Cascade | N | 8bit/clk |

## Vivado 합성 결과 (예상)

```
+--------------------------------------+------+-------+
|              Site Type               | Used | Avail |
+--------------------------------------+------+-------+
| Block RAM Tile                       |    N |   140 |
|   RAMB36/FIFO*                       |    N |   140 |
|     RAMB36E1 only                    |    N |   140 |
|   RAMB18                             |    0 |   280 |
+--------------------------------------+------+-------+
```

- `sdp_ram` (1KB): RAMB18 1개
- `feature_map_buf` (784B): RAMB18 1개
- `ping_pong_buf` (784B×2): RAMB18 2개
- `multi_bank_fmap_buf` (784B×8): RAMB18 8개
