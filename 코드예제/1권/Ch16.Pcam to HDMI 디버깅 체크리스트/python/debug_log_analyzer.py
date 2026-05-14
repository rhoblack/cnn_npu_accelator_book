#!/usr/bin/env python3
"""
debug_log_analyzer.py
UART 로그 파일을 파싱하여 디버깅 정보를 추출한다.
1권 Chapter 16 -- Pcam to HDMI 디버깅 체크리스트

사용법:
  1. Vitis Terminal에서 로그를 파일로 저장
     (TeraTerm: Log -> 파일 선택 -> Append)
  2. python debug_log_analyzer.py --log uart_log.txt
     인자 없이 실행하면 내장 샘플 로그를 분석한다.

기능:
  - 각 초기화 단계 소요 시간 분석
  - ERROR / WARN 메시지 추출
  - 초기화 성공 여부 판정
  - 실패 시 디버깅 힌트 출력

의존성: Python 3.8+ (표준 라이브러리만 사용)
"""

import re
import sys
from dataclasses import dataclass, field
from typing import List, Optional


# ────────────────────────────────────────────
# 1. 로그 라인 파싱
# ────────────────────────────────────────────
@dataclass
class LogLine:
    ts_ms: int          # 타임스탬프 (ms)
    level: str          # INFO / WARN / ERROR / DEBUG
    message: str        # 메시지 본문
    raw: str            # 원본 라인


LOG_PATTERN = re.compile(
    r'\[\s*(\d+)\s*ms\]\[(INFO |WARN |ERROR|DEBUG)\]\s*(.*)'
)


def parse_log_line(raw: str) -> Optional[LogLine]:
    m = LOG_PATTERN.match(raw.strip())
    if not m:
        return None
    return LogLine(
        ts_ms=int(m.group(1)),
        level=m.group(2).strip(),
        message=m.group(3).strip(),
        raw=raw.rstrip()
    )


# ────────────────────────────────────────────
# 2. 로그 분석
# ────────────────────────────────────────────
@dataclass
class AnalysisResult:
    total_lines: int = 0
    parsed_lines: int = 0
    errors: List[LogLine] = field(default_factory=list)
    warnings: List[LogLine] = field(default_factory=list)
    stage_times: dict = field(default_factory=dict)
    init_success: bool = False
    final_stage: str = "UNKNOWN"


STAGE_KEYWORDS = {
    "GPIO": "INIT_GPIO",
    "I2C": "INIT_I2C",
    "CAM_ID": "CAM_ID",
    "CAM_REGS": "CAM_REGS",
    "VDMA_S2MM": "VDMA_S2MM",
    "VDMA_MM2S": "VDMA_MM2S",
    "video system running": "DONE",
    "Init failed": "FAIL",
}


def analyze_log(lines: List[str]) -> AnalysisResult:
    result = AnalysisResult()
    result.total_lines = len(lines)

    parsed: List[LogLine] = []
    for line in lines:
        ll = parse_log_line(line)
        if ll:
            parsed.append(ll)
            result.parsed_lines += 1

    for ll in parsed:
        if ll.level == "ERROR":
            result.errors.append(ll)
        elif ll.level == "WARN":
            result.warnings.append(ll)

    # 단계별 타임스탬프 추출
    prev_ts = 0
    for ll in parsed:
        for keyword, stage_name in STAGE_KEYWORDS.items():
            if keyword.lower() in ll.message.lower():
                elapsed = ll.ts_ms - prev_ts
                result.stage_times[stage_name] = {
                    "abs_ms": ll.ts_ms,
                    "delta_ms": elapsed
                }
                prev_ts = ll.ts_ms
                if stage_name == "DONE":
                    result.init_success = True
                    result.final_stage = "DONE"
                elif stage_name == "FAIL":
                    result.init_success = False
                    result.final_stage = "FAIL"
                break

    return result


# ────────────────────────────────────────────
# 3. 보고서 출력
# ────────────────────────────────────────────
def print_report(result: AnalysisResult) -> None:
    print("=" * 60)
    print(" UART Log Analysis Report")
    print("=" * 60)
    print(f"  Total lines  : {result.total_lines}")
    print(f"  Parsed lines : {result.parsed_lines}")
    print(f"  Errors       : {len(result.errors)}")
    print(f"  Warnings     : {len(result.warnings)}")
    print(f"  Init result  : {'SUCCESS' if result.init_success else 'FAIL'}")
    print()

    if result.stage_times:
        print("[Stage Timing]")
        for stage, info in result.stage_times.items():
            print(f"  {stage:<15} abs={info['abs_ms']:5d} ms  "
                  f"delta={info['delta_ms']:5d} ms")
        print()

    if result.errors:
        print("[ERROR Messages]")
        for e in result.errors:
            print(f"  [{e.ts_ms:5d} ms] {e.message}")
        print()

    if result.warnings:
        print("[WARN Messages]")
        for w in result.warnings:
            print(f"  [{w.ts_ms:5d} ms] {w.message}")
        print()

    # 디버깅 힌트 (초기화 실패 시)
    if not result.init_success:
        print("[Debugging Hints]")
        for e in result.errors:
            msg = e.message.lower()
            if "ov5640" in msg or "i2c" in msg or "cam_id" in msg:
                print("  * Camera I2C 실패 -> FPC 케이블 방향/고정 확인")
                print("  * I2C 주소 0x3C 가 Board에 맞는지 확인")
            if "vdma" in msg:
                print("  * VDMA 실패 -> Frame Buffer 주소가 0x1A000000 이상인지 확인")
                print("  * Linker Script와 주소 충돌 여부 확인")
            if "gpio" in msg:
                print("  * GPIO 실패 -> BSP의 xgpiops 드라이버 포함 여부 확인")


# ────────────────────────────────────────────
# 4. 엔트리포인트
# ────────────────────────────────────────────
def main() -> None:
    # 내장 샘플 로그 (파일 없이 실행 시 사용)
    sample_log = [
        "[    0 ms][INFO ] Stage 1: GPIO",
        "[    1 ms][INFO ] Stage 2: I2C",
        "[   12 ms][INFO ] Stage 3: CAM_ID",
        "[   15 ms][INFO ] OV5640 device ID = 0x5640  OK",
        "[   15 ms][INFO ] Stage 4: CAM_REGS  (720p 60fps)",
        "[  320 ms][INFO ] OV5640 register init done",
        "[  321 ms][INFO ] Stage 5: VDMA_S2MM",
        "[  323 ms][INFO ] VDMA S2MM buf[0] = 0x1A000000",
        "[  323 ms][INFO ] VDMA S2MM buf[1] = 0x1A2A3000",
        "[  323 ms][INFO ] VDMA S2MM buf[2] = 0x1A546000",
        "[  324 ms][INFO ] VDMA S2MM init done  (1280x720, stride=3840, 3 bufs)",
        "[  324 ms][INFO ] Stage 6: VDMA_MM2S",
        "[  325 ms][INFO ] VDMA MM2S init done  (FrameDelay=1)",
        "[  325 ms][INFO ] All stages complete -- video system running",
    ]

    if len(sys.argv) >= 3 and sys.argv[1] == "--log":
        with open(sys.argv[2], "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    else:
        print("[INFO] No log file specified. Using built-in sample log.\n")
        lines = sample_log

    result = analyze_log(lines)
    print_report(result)


if __name__ == "__main__":
    main()
