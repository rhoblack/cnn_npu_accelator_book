# Ch18. AXI4-Stream Video 신호 -- 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/axis_video_passthrough.sv` | AXI4-Stream Video Pass-through (1클럭 파이프라인, 필터 템플릿) |
| `rtl/axis_video_checker.sv` | AXI4-Stream 프로토콜 검증 모듈 (시뮬레이션 전용, SVA 어서션) |
| `tb/tb_axis_video_passthrough.sv` | Pass-through 모듈 Testbench (Backpressure 검증 포함) |
| `sw/axis_video_concepts.c` | AXI4-Stream Video 신호 개념 모델 (PC에서 실행 가능) |

## 시뮬레이션 (Vivado)

### tb_axis_video_passthrough.sv 실행

1. Vivado 시뮬레이션 전용 프로젝트 생성
2. 소스 파일 추가:
   - `rtl/axis_video_passthrough.sv`
   - `rtl/axis_video_checker.sv`
   - `tb/tb_axis_video_passthrough.sv`
3. Simulation -> Run Behavioral Simulation -> Run All
4. Waveform 창에서 다음 신호 관찰:
   - `s_tvalid`, `s_tready`, `m_tvalid`, `m_tready`
   - `s_tlast`, `s_tuser`, `m_tlast`, `m_tuser`
   - `s_tdata`, `m_tdata`

### 확인 포인트

- Backpressure(`m_tready=0`) 구간에서 `s_tvalid=1` 유지 확인
- `TUSER`, `TLAST`가 출력에 정확히 전달되는 것 확인
- 시뮬레이션 종료 시 `=== ALL TESTS PASSED ===` 출력

## C 개념 모델 실행 (PC)

```bash
cd sw
gcc -o axis_video_concepts axis_video_concepts.c
./axis_video_concepts
```

## AXI4-Stream Video 신호 요약

| 신호 | 방향 | 역할 |
|------|------|------|
| `TDATA[23:0]` | M->S | 픽셀 데이터 (R[23:16] G[15:8] B[7:0]) |
| `TVALID` | M->S | 데이터 유효 (Active Video 구간) |
| `TREADY` | S->M | 수신 준비 (0이면 Backpressure) |
| `TLAST` | M->S | 현재 라인의 마지막 픽셀 |
| `TUSER[0]` | M->S | 새 프레임의 첫 번째 픽셀 (Frame Start) |

## AXI4-Stream Handshake 규칙

1. 데이터 전송 발생 조건: `TVALID=1 AND TREADY=1`
2. `TVALID=1`이 된 후 `TREADY=0`이면, `TVALID`는 유지해야 함 (내려서는 안 됨)
3. `TLAST=1`이면 반드시 `TVALID=1`이어야 함
4. `TUSER=1`이면 반드시 `TVALID=1`이어야 함

## 영상 필터 설계 시 Backpressure 처리 원칙

```systemverilog
// 올바른 Backpressure 처리
assign s_axis_tready = m_axis_tready;  // 출력이 준비됐을 때만 입력도 받음

always_ff @(posedge aclk) begin
    if (s_axis_tvalid && s_axis_tready) begin  // Handshake 조건
        // 픽셀 처리
    end
end
```

## 관련 챕터

- Chapter 17: 영상 데이터 흐름 (pixel_counter, 영상 타이밍 기초)
- Chapter 18: AXI4-Stream Video 신호 (이 챕터)
- Chapter 19: Video Stream 관찰과 ILA 디버깅
- Chapter 20: AXI4-Stream 비디오 필터 테스트벤치
- Chapter 21~25: 영상 필터 설계 (axis_video_passthrough 기반)
