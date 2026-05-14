# Ch19. FIFO와 Stream Buffer 설계 — 코드 예제

교재: 2권 Chapter 19. FIFO와 Stream Buffer 설계

## 파일 목록

### RTL 설계 파일 (rtl/)

| 파일 | 설명 |
|------|------|
| `rtl/axis_fifo.sv` | AXI4-Stream FIFO 메인 모듈 (Synchronous, BRAM 기반) |
| `rtl/ping_pong_buffer.sv` | Ping-Pong Buffer (bank_sel 교대 사용) |

### 시뮬레이션 파일 (tb/)

| 파일 | 설명 |
|------|------|
| `tb/tb_axis_fifo.sv` | axis_fifo Testbench (Random Stall + Almost-Full 검증) |
| `tb/tb_ping_pong.sv` | ping_pong_buffer Testbench (3라인 연속 검증) |

## axis_fifo.sv 파라미터

| 파라미터 | 기본값 | 설명 |
|---------|--------|------|
| `DATA_W` | 32 | TDATA 비트 폭 (INT8x4 패킹 기준) |
| `DEPTH` | 16 | FIFO 깊이 (반드시 2의 제곱수) |
| `AF_THRS` | DEPTH-2 | Almost-Full 임계값 (조기 Backpressure) |
| `AE_THRS` | 2 | Almost-Empty 임계값 |

## FIFO 상태 신호

| 신호 | 조건 | 용도 |
|------|------|------|
| `full` | wr_ptr MSB XOR rd_ptr MSB, 하위 주소 일치 | 쓰기 금지 |
| `empty` | wr_ptr == rd_ptr | 읽기 금지 |
| `almost_full` | count >= AF_THRS | 조기 Backpressure (파이프라인 지연 보상) |
| `almost_empty` | count <= AE_THRS | MAC 선제 대기 |
| `count` | wr_ptr - rd_ptr | 현재 저장 개수 |

## Vivado 프로젝트 설정

1. Design Sources: `rtl/axis_fifo.sv`, `rtl/ping_pong_buffer.sv`
2. Simulation Sources: `tb/tb_axis_fifo.sv`, `tb/tb_ping_pong.sv`
3. Simulation - Run Simulation - Run Behavioral Simulation
4. TCL Console에서 `ALL N TESTS PASSED` 확인

## 주요 설계 포인트

- `s_tready = ~almost_full`: Full보다 2슬롯 먼저 차단하여 파이프라인 지연 보상
- MSB XOR 방식 Full 판단: 포인터 범위 0~2*DEPTH-1, MSB 차이 + 하위주소 일치 = Full
- TLAST는 메모리 [DATA_W] 비트에 저장: 패킷 경계 보존
- 동기 읽기 (1-cycle latency): BRAM 추론 친화적 구조
- Ping-Pong Buffer: bank_sel 1비트로 Write/Read 뱅크 분리, wr_done 시 자동 전환
