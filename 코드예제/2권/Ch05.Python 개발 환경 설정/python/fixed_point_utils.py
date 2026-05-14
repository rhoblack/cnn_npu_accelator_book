"""
fixed_point_utils.py
CNN NPU 가속기 교재 — 2권 Ch05. Python 개발 환경 설정

Fixed-point 반올림 및 포화 유틸리티
RTL 동작과 bit-exact 일치를 위한 명시적 구현

이 모듈은 Ch06 이후 전체 교재에서 재사용됩니다.
"""

import numpy as np


# ──────────────────────────────────────────────────────────────────────────────
# 반올림 함수
# ──────────────────────────────────────────────────────────────────────────────

def rtl_round(x: float) -> int:
    """
    RTL 스타일 반올림 (round-half-up).

    numpy.round는 round-half-to-even (banker's rounding)을 사용하지만,
    RTL에서는 일반적으로 floor(x + 0.5) 방식을 사용한다.
    CNN Golden Model에서 RTL과의 bit-exact 일치를 위해 이 함수를 사용한다.

    Parameters
    ----------
    x : float
        반올림할 값

    Returns
    -------
    int
        반올림 결과

    Examples
    --------
    >>> rtl_round(0.5)
    1
    >>> rtl_round(1.5)
    2
    >>> rtl_round(-0.5)
    0
    """
    return int(np.floor(x + 0.5))


def rtl_round_array(arr: np.ndarray) -> np.ndarray:
    """
    배열 전체에 rtl_round 적용.

    Parameters
    ----------
    arr : np.ndarray
        반올림할 부동소수점 배열

    Returns
    -------
    np.ndarray
        반올림 결과 (dtype=int32)
    """
    return np.floor(arr + 0.5).astype(np.int32)


# ──────────────────────────────────────────────────────────────────────────────
# 포화 함수
# ──────────────────────────────────────────────────────────────────────────────

def saturate(x: int, bit_width: int = 8, signed: bool = True) -> int:
    """
    RTL 포화 연산.

    범위를 벗어난 값을 최솟값/최댓값으로 클램핑한다.

    Parameters
    ----------
    x        : int   포화할 정수값
    bit_width: int   비트 폭 (기본값: 8)
    signed   : bool  부호 있음 여부 (기본값: True)

    Returns
    -------
    int
        포화된 값

    Examples
    --------
    >>> saturate(200, bit_width=8)
    127
    >>> saturate(-200, bit_width=8)
    -128
    >>> saturate(300, bit_width=8, signed=False)
    255
    """
    if signed:
        min_val = -(1 << (bit_width - 1))
        max_val =  (1 << (bit_width - 1)) - 1
    else:
        min_val = 0
        max_val = (1 << bit_width) - 1
    return max(min_val, min(max_val, x))


def saturate_array(arr: np.ndarray, bit_width: int = 8, signed: bool = True) -> np.ndarray:
    """
    배열 전체에 포화 연산 적용.

    Parameters
    ----------
    arr      : np.ndarray  포화할 정수 배열
    bit_width: int         비트 폭
    signed   : bool        부호 있음 여부

    Returns
    -------
    np.ndarray
        포화된 배열
    """
    if signed:
        min_val = -(1 << (bit_width - 1))
        max_val =  (1 << (bit_width - 1)) - 1
    else:
        min_val = 0
        max_val = (1 << bit_width) - 1
    return np.clip(arr, min_val, max_val)


# ──────────────────────────────────────────────────────────────────────────────
# 검증 함수
# ──────────────────────────────────────────────────────────────────────────────

def compare_values(python_val: int, rtl_val: int, tolerance: int = 0,
                   label: str = "") -> str:
    """
    Python Golden Model 값과 RTL 결과 비교.

    Parameters
    ----------
    python_val : int  Python 계산값
    rtl_val    : int  RTL 시뮬레이션 결과
    tolerance  : int  허용 오차 (기본값: 0 = bit-exact)
    label      : str  출력 레이블

    Returns
    -------
    str
        "EXACT_MATCH", "WITHIN_TOLERANCE", "MISMATCH"
    """
    diff = abs(python_val - rtl_val)
    prefix = f"[{label}] " if label else ""
    if diff == 0:
        return f"{prefix}EXACT_MATCH"
    elif diff <= tolerance:
        return f"{prefix}WITHIN_TOLERANCE (diff={diff})"
    else:
        return f"{prefix}MISMATCH (python={python_val}, rtl={rtl_val}, diff={diff})"


def compare_arrays(python_arr: np.ndarray, rtl_arr: np.ndarray,
                   tolerance: int = 0) -> dict:
    """
    배열 전체 비교 및 통계 보고.

    Parameters
    ----------
    python_arr : np.ndarray  Python 기대값 배열
    rtl_arr    : np.ndarray  RTL 결과 배열
    tolerance  : int         허용 오차

    Returns
    -------
    dict
        {
          'total': 전체 원소 수,
          'exact': bit-exact 일치 수,
          'within_tolerance': 허용 오차 이내 수,
          'mismatch': 불일치 수,
          'max_diff': 최대 차이,
          'pass': bool
        }
    """
    assert python_arr.shape == rtl_arr.shape, \
        f"배열 크기 불일치: {python_arr.shape} vs {rtl_arr.shape}"

    diff = np.abs(python_arr.astype(np.int32) - rtl_arr.astype(np.int32))
    total   = diff.size
    exact   = int(np.sum(diff == 0))
    within  = int(np.sum(diff <= tolerance)) - exact
    mismatch = int(np.sum(diff > tolerance))
    max_diff = int(np.max(diff))

    return {
        'total':            total,
        'exact':            exact,
        'within_tolerance': within,
        'mismatch':         mismatch,
        'max_diff':         max_diff,
        'pass':             mismatch == 0,
    }


# ──────────────────────────────────────────────────────────────────────────────
# 간단한 동작 테스트
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== fixed_point_utils.py 동작 확인 ===\n")

    # rtl_round 테스트
    print("[rtl_round 테스트]")
    for v in [0.4, 0.5, 1.5, 2.5, -0.5, -1.5]:
        print(f"  rtl_round({v:5.1f}) = {rtl_round(v)}")

    # saturate 테스트
    print("\n[saturate 테스트]")
    for v in [0, 127, 128, 200, -128, -129, -200]:
        print(f"  saturate({v:5d}) = {saturate(v, 8)}")

    # 배열 비교 테스트
    print("\n[compare_arrays 테스트]")
    a = np.array([1, 2, 3, 4, 5], dtype=np.int8)
    b = np.array([1, 2, 3, 5, 5], dtype=np.int8)  # index 3이 다름
    result = compare_arrays(a, b, tolerance=1)
    for k, v in result.items():
        print(f"  {k}: {v}")
