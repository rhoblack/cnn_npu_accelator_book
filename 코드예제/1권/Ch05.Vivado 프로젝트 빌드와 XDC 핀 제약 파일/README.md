# Ch05. Vivado 프로젝트 빌드와 XDC 핀 제약 파일 — 코드 예제

## 파일 목록

| 파일 | 설명 |
|------|------|
| `rtl/blink_top.sv` | LED 4개 동시 점멸 (1Hz, 실습 5-A) |
| `rtl/blink_top.xdc` | blink_top.sv 핀 제약 파일 |
| `rtl/blink_top_v2.sv` | LED 마퀴 패턴 (0.25초, 방향 전환, 실습 5-C) |
| `rtl/blink_top_v2.xdc` | blink_top_v2.sv 핀 제약 파일 |

## 빌드 방법

### Vivado GUI에서 빌드

1. Vivado → Create Project → 이름: `ch05_blink`
2. Boards 탭 → Zybo Z7-20 선택
3. Add Sources → Design Sources → `blink_top.sv` 추가
4. Add Sources → Constraints → `blink_top.xdc` 추가
5. Flow Navigator → Generate Bitstream
6. Hardware Manager → Auto Connect → Program Device

### 예상 리소스 사용량

```
Synthesis 결과 (blink_top.sv):
  LUT     :  9 개  (53,200 중 0.02%)
  FF      : 32 개  (106,400 중 0.03%)
  BRAM    :  0
  DSP     :  0

Timing (sys_clk @ 125MHz):
  WNS     : +7.xx ns  (양수 = 타이밍 충족)
```

## 보드 연결

```
PC (Vivado)
  JTAG (MicroUSB, PROG/UART 포트)
    Zybo Z7-20
      LED0~3: 1Hz 동시 점멸 (blink_top)
      LED0~3: 마퀴 패턴 (blink_top_v2)
```

## 관련 챕터

- Chapter 5: Vivado 프로젝트 빌드와 XDC 핀 제약 파일
- 실습 5-A: LED 점멸 프로젝트 빌드 및 다운로드
- 실습 5-B: XDC 핀 오류 체험
- 실습 5-C: LED 패턴 업그레이드 (마퀴 패턴)
