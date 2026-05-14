"""
check_env.py
CNN NPU 가속기 교재 — 2권 Ch05. Python 개발 환경 설정

환경 확인 스크립트: 필수 패키지 버전 및 동작 검증
실행: python check_env.py
"""

import sys
import importlib

# ── 필수 패키지 버전 정의 ──────────────────────────────────────────────────────
REQUIRED = {
    "numpy":       "1.26.4",
    "torch":       "2.1.2",
    "torchvision": "0.16.2",
    "matplotlib":  "3.8.4",
    "scipy":       "1.13.0",
}

PASS_COLOR = "\033[92m"  # 녹색
FAIL_COLOR = "\033[91m"  # 빨간색
WARN_COLOR = "\033[93m"  # 노란색
RESET      = "\033[0m"


def check_python_version():
    """Python 버전 확인"""
    major, minor = sys.version_info.major, sys.version_info.minor
    version_str  = f"{major}.{minor}.{sys.version_info.micro}"
    ok = (major == 3 and minor == 10)
    status = f"{PASS_COLOR}OK{RESET}" if ok else f"{WARN_COLOR}WARNING{RESET}"
    print(f"  Python        : {version_str:12s}  [{status}]  (권장: 3.10.x)")
    return ok


def check_package(name: str, required_version: str) -> bool:
    """단일 패키지 버전 확인"""
    try:
        mod = importlib.import_module(name)
        installed = getattr(mod, "__version__", "unknown")
        ok = (installed == required_version)
        status = f"{PASS_COLOR}OK{RESET}" if ok else f"{WARN_COLOR}MISMATCH{RESET}"
        print(f"  {name:<15s}: {installed:<12s}  [{status}]  (권장: {required_version})")
        return ok
    except ImportError:
        print(f"  {name:<15s}: {'NOT FOUND':<12s}  [{FAIL_COLOR}FAIL{RESET}]")
        return False


def test_numpy_rounding():
    """numpy 반올림 동작 검증 (Fixed-point 오차 확인)"""
    import numpy as np

    print("\n[numpy 반올림 동작 테스트]")
    test_cases = [0.5, 1.5, 2.5, 3.5, 4.5]
    print(f"  {'값':<8} {'numpy.round':<15} {'rtl_round (floor+0.5)':<22} {'일치?'}")
    print("  " + "-" * 55)

    all_ok = True
    for val in test_cases:
        np_result  = float(np.round(val))
        rtl_result = float(int(val + 0.5))  # RTL 스타일 반올림
        match      = "OK" if np_result == rtl_result else "DIFF"
        color      = PASS_COLOR if match == "OK" else WARN_COLOR
        print(f"  {val:<8.1f} {np_result:<15.1f} {rtl_result:<22.1f} [{color}{match}{RESET}]")
        if match != "OK":
            all_ok = False

    if not all_ok:
        print(f"\n  {WARN_COLOR}주의{RESET}: numpy round-half-to-even과 RTL round-half-up이 다릅니다.")
        print(         "  Fixed-point Golden Model에서 rtl_round() 함수를 사용하세요.")
    else:
        print(f"\n  {PASS_COLOR}이 테스트 케이스에서는 numpy와 RTL 반올림이 일치합니다.{RESET}")


def test_int8_range():
    """INT8 범위 및 오버플로 동작 확인"""
    import numpy as np

    print("\n[INT8 범위 및 오버플로 테스트]")
    min_val = np.iinfo(np.int8).min
    max_val = np.iinfo(np.int8).max
    print(f"  INT8 범위: [{min_val}, {max_val}]")

    # 오버플로 테스트
    a = np.int8(100)
    b = np.int8(100)
    result = np.int8(int(a) + int(b))  # 명시적 캐스트
    overflow_val = a + b               # numpy 자동 처리

    print(f"  100 + 100 (안전 계산): {result}")
    print(f"  100 + 100 (numpy 자동): {overflow_val}  (dtype: {overflow_val.dtype})")
    print(f"  {WARN_COLOR}주의{RESET}: CNN 연산에서는 INT32 누산 후 재양자화가 필요합니다 (Ch09, Ch10 참조)")


def test_torch_basic():
    """PyTorch 기본 동작 확인"""
    try:
        import torch
        print("\n[PyTorch 기본 동작 테스트]")
        x = torch.randn(1, 1, 28, 28)
        print(f"  MNIST 텐서 shape : {x.shape}")
        print(f"  dtype            : {x.dtype}")

        # INT8 변환
        x_int8 = x.mul(127).clamp(-128, 127).to(torch.int8)
        print(f"  INT8 변환 후 dtype: {x_int8.dtype}")
        print(f"  INT8 min/max     : {x_int8.min().item()} / {x_int8.max().item()}")
        print(f"  {PASS_COLOR}PyTorch 동작 정상{RESET}")
        return True
    except Exception as e:
        print(f"  {FAIL_COLOR}PyTorch 오류: {e}{RESET}")
        return False


def main():
    print("=" * 60)
    print("  CNN NPU 가속기 교재 — Python 환경 확인")
    print("  2권 Ch05. Python 개발 환경 설정")
    print("=" * 60)

    print("\n[Python 버전]")
    py_ok = check_python_version()

    print("\n[필수 패키지 버전]")
    results = {}
    for pkg, ver in REQUIRED.items():
        results[pkg] = check_package(pkg, ver)

    # 반올림 동작 테스트
    if results.get("numpy", False):
        test_numpy_rounding()

    # INT8 범위 테스트
    if results.get("numpy", False):
        test_int8_range()

    # PyTorch 테스트
    if results.get("torch", False):
        test_torch_basic()

    # 최종 결과
    all_passed = py_ok and all(results.values())
    print("\n" + "=" * 60)
    if all_passed:
        print(f"  {PASS_COLOR}전체 환경 확인 통과 — 교재 실습을 시작할 수 있습니다.{RESET}")
    else:
        failed = [k for k, v in results.items() if not v]
        print(f"  {FAIL_COLOR}다음 항목을 확인하세요: {', '.join(failed)}{RESET}")
        print("  requirements.txt를 사용하여 환경을 재구성하세요.")
        print("  명령: pip install -r requirements.txt")
    print("=" * 60)


if __name__ == "__main__":
    main()
