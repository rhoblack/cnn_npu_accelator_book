"""
reg_map_verify.py — CNN Accelerator AXI4-Lite 레지스터 맵 검증
3권 Ch17. CNN Accelerator 실행 제어

UART 로그에서 레지스터 덤프를 파싱해 예상값과 비교한다.

사용법:
  python reg_map_verify.py              # 내장 테스트
  python reg_map_verify.py capture.txt  # UART 덤프 파일 검증
"""

import sys
import re


# ============================================================
#  예상 레지스터값 (설정 후)
# ============================================================
EXPECTED_AFTER_CONFIG = {
    "INPUT_ADDR":  0x20000000,  # CNN_INPUT_BUF_A
    "WEIGHT_ADDR": 0x21000000,  # DDR_CNN_WEIGHT_BASE
    "OUTPUT_ADDR": 0x22000000,  # DDR_CNN_OUTPUT_BASE
    "IMG_SIZE":    0x00001C1C,  # H=28(0x1C), W=28(0x1C)
    "CONFIG":      0x00000081,  # filters=8(0x8<<4), in_ch=1
}


def decode_img_size(val: int) -> tuple:
    h = (val >> 8) & 0xFF
    w = val & 0xFF
    return h, w


def decode_config(val: int) -> tuple:
    filters = (val >> 4) & 0xF
    in_ch   = val & 0xF
    return in_ch, filters


def parse_register_dump(text: str) -> dict:
    """cnn_dump_registers() 출력 파싱"""
    result = {}
    patterns = {
        "CTRL":        r"CTRL\s+\[0x00\]\s*=\s*(0x[0-9A-Fa-f]+)",
        "STATUS":      r"STATUS\s+\[0x04\]\s*=\s*(0x[0-9A-Fa-f]+)",
        "INPUT_ADDR":  r"INPUT_ADDR\s+\[0x08\]\s*=\s*(0x[0-9A-Fa-f]+)",
        "WEIGHT_ADDR": r"WEIGHT_ADDR\s+\[0x0C\]\s*=\s*(0x[0-9A-Fa-f]+)",
        "OUTPUT_ADDR": r"OUTPUT_ADDR\s+\[0x10\]\s*=\s*(0x[0-9A-Fa-f]+)",
        "IMG_SIZE":    r"IMG_SIZE\s+\[0x14\]\s*=\s*(0x[0-9A-Fa-f]+)",
        "CONFIG":      r"CONFIG\s+\[0x18\]\s*=\s*(0x[0-9A-Fa-f]+)",
        "DONE_CYCLES": r"DONE_CYCLES\s+\[0x1C\]\s*=\s*(0x[0-9A-Fa-f]+)",
    }
    for name, pat in patterns.items():
        m = re.search(pat, text)
        if m:
            result[name] = int(m.group(1), 16)
    return result


def verify_registers(regs: dict):
    print("=== CNN Accelerator 레지스터 검증 ===\n")

    all_ok = True
    for name, exp in EXPECTED_AFTER_CONFIG.items():
        got = regs.get(name, None)
        if got is None:
            print(f"  {name:12s}: [MISS] 값 없음")
            all_ok = False
            continue
        status = "OK  " if got == exp else "FAIL"
        if got != exp:
            all_ok = False
        print(f"  {name:12s}: {status} | 예상 0x{exp:08X} | 실제 0x{got:08X}")

    # IMG_SIZE 디코딩
    if "IMG_SIZE" in regs:
        h, w = decode_img_size(regs["IMG_SIZE"])
        print(f"\n  IMG_SIZE 디코딩: Height={h}, Width={w}")

    # CONFIG 디코딩
    if "CONFIG" in regs:
        in_ch, filters = decode_config(regs["CONFIG"])
        print(f"  CONFIG 디코딩:   in_ch={in_ch}, filters={filters}")

    # DONE_CYCLES
    if "DONE_CYCLES" in regs:
        cyc = regs["DONE_CYCLES"]
        us = cyc / 100.0  # 100 MHz 기준
        print(f"  DONE_CYCLES:     {cyc} cycles ({us:.1f} µs @ 100 MHz)")

    print(f"\n결과: {'ALL PASS' if all_ok else 'SOME FAIL'}")


def run_selftest():
    print("=== CNN 레지스터 맵 내장 테스트 ===\n")

    # IMG_SIZE 인코딩/디코딩 검증
    for h, w in [(28, 28), (32, 32), (64, 64)]:
        encoded = (h << 8) | w
        dh, dw = decode_img_size(encoded)
        assert (dh, dw) == (h, w), f"IMG_SIZE encode/decode failed for {h}×{w}"
        print(f"  IMG_SIZE {h}×{w}: encoded=0x{encoded:04X}, decoded={dh}×{dw} OK")

    # CONFIG 인코딩/디코딩
    for ic, nf in [(1, 8), (3, 16), (1, 32)]:
        encoded = (nf << 4) | (ic & 0xF)
        dic, dnf = decode_config(encoded)
        assert (dic, dnf) == (ic, nf), f"CONFIG encode/decode failed"
        print(f"  CONFIG in_ch={ic} filters={nf}: encoded=0x{encoded:02X}, decoded={dic}/{dnf} OK")

    print("\n모든 내장 테스트 PASS")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        with open(sys.argv[1], "r") as f:
            text = f.read()
        regs = parse_register_dump(text)
        verify_registers(regs)
    else:
        run_selftest()
