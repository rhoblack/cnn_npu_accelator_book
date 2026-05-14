"""
truncation_vs_rounding.py
CNN NPU 가속기 교재 — 2권 Ch10. Accumulator Bit Width 계산

Truncation vs Round-half-up 오차 비교
- 두 방식의 정확도 차이 분석
- 편향(bias) 측정
- 1000개 무작위 ACC 값으로 통계 비교
- matplotlib 히스토그램 (선택)

실행: python truncation_vs_rounding.py
"""

import numpy as np
import math
import sys


# ──────────────────────────────────────────────────────────────────────────────
# 핵심 함수
# ──────────────────────────────────────────────────────────────────────────────

def truncate(acc: np.ndarray, shift: int) -> np.ndarray:
    """
    Truncation: 하위 비트를 버리는 단순 오른쪽 시프트.
    항상 음의 방향으로 반올림 → 편향 발생.
    """
    return (acc.astype(np.int64) >> shift).astype(np.int32)


def round_half_up(acc: np.ndarray, shift: int) -> np.ndarray:
    """
    Round-half-up: (acc + 2^(shift-1)) >> shift.
    반올림 기준점을 더해 편향 제거.
    RTL: acc_rounded = acc + (1 << (SHIFT-1)); result = acc_rounded >> SHIFT
    """
    rounded = acc.astype(np.int64) + (1 << (shift - 1))
    return (rounded >> shift).astype(np.int32)


def round_half_even(acc: np.ndarray, shift: int) -> np.ndarray:
    """
    Round-half-even (Banker's Rounding): 가장 가까운 짝수로 반올림.
    편향이 가장 낮지만 RTL 구현이 복잡하다.
    Python의 기본 round() 동작.
    """
    # Python의 내장 round()를 활용
    result = np.array(
        [round(int(v) / (1 << shift)) for v in acc],
        dtype=np.int32
    )
    return result


def saturate_int8(arr: np.ndarray) -> np.ndarray:
    """INT8 범위로 포화"""
    return np.clip(arr, -128, 127).astype(np.int8)


# ──────────────────────────────────────────────────────────────────────────────
# 오차 분석
# ──────────────────────────────────────────────────────────────────────────────

def compute_error_stats(acc_values: np.ndarray,
                        shift: int,
                        method_fn,
                        method_name: str) -> dict:
    """
    특정 방식으로 Re-quantization 후 오차 통계 계산.

    Parameters
    ----------
    acc_values : INT32 Accumulator 배열
    shift      : 비트 시프트 값
    method_fn  : truncate 또는 round_half_up
    method_name: 표시용 이름

    Returns
    -------
    dict: mean_error, std_error, max_abs_error
    """
    # 정확한 실수 결과 (기준값)
    exact = acc_values.astype(np.float64) / (1 << shift)

    # 각 방식의 정수 결과
    quantized = method_fn(acc_values, shift).astype(np.float64)

    # 오차 계산 (LSB 단위)
    errors = quantized - exact

    stats = {
        'name':          method_name,
        'mean_error':    float(np.mean(errors)),
        'std_error':     float(np.std(errors)),
        'max_abs_error': float(np.max(np.abs(errors))),
        'min_error':     float(np.min(errors)),
        'max_error':     float(np.max(errors)),
    }
    return stats


def print_stats(stats: dict):
    """통계 출력"""
    print(f"  방식: {stats['name']}")
    print(f"    평균 오차  : {stats['mean_error']:+.6f} LSB")
    print(f"    표준편차   : {stats['std_error']:.6f} LSB")
    print(f"    최대 오차  : {stats['max_abs_error']:.6f} LSB")
    print(f"    오차 범위  : [{stats['min_error']:+.4f}, {stats['max_error']:+.4f}] LSB")


# ──────────────────────────────────────────────────────────────────────────────
# 단계별 예시
# ──────────────────────────────────────────────────────────────────────────────

def demo_step_by_step(shift: int = 14):
    """SHIFT=14 기준 단계별 예시"""
    print("=" * 60)
    print(f"  Truncation vs Round-half-up 단계별 비교 (SHIFT={shift})")
    print("=" * 60)

    test_values = np.array([
        8191,    # 0.4999... → Truncation=0, Round=1
        8192,    # 0.5000    → Truncation=0, Round=1
        8193,    # 0.5001... → Truncation=0, Round=1
        16383,   # 0.9999... → Truncation=0, Round=1
        16384,   # 1.0000    → Truncation=1, Round=1
        24575,   # 1.4999... → Truncation=1, Round=1
        24576,   # 1.5000    → Truncation=1, Round=2
        -8193,   # -0.5001   → Truncation=-1, Round=-1
        -8192,   # -0.5000   → Truncation=-1, Round=0 (Round-half-up 특성)
        -8191,   # -0.4999   → Truncation=-1, Round=0
        0,
        147456,  # 3×3 최악 INT8 누산
    ], dtype=np.int32)

    divisor = 1 << shift
    print(f"\n  {'ACC 값':>10}  {'정확한 실수':>14}  {'Truncation':>12}  {'Round-half-up':>14}  {'차이'}")
    print("  " + "-" * 74)

    trunc  = truncate(test_values, shift)
    rnd    = round_half_up(test_values, shift)

    for i, v in enumerate(test_values):
        exact = v / divisor
        diff  = int(rnd[i]) - int(trunc[i])
        marker = " <-- 차이!" if diff != 0 else ""
        print(f"  {v:>10,}  {exact:>14.4f}  {int(trunc[i]):>12}  {int(rnd[i]):>14}{marker}")


def demo_error_distribution(n_samples: int = 10000, shift: int = 14):
    """무작위 샘플에서 오차 분포 비교"""
    print("\n" + "=" * 60)
    print(f"  오차 분포 통계 (n={n_samples:,}, SHIFT={shift})")
    print("=" * 60)

    rng = np.random.default_rng(42)
    # 3×3 누산 범위 내의 무작위 ACC 값 생성
    max_acc = 16384 * 9  # 147456
    acc_values = rng.integers(-max_acc, max_acc + 1, size=n_samples, dtype=np.int32)

    methods = [
        (truncate,       "Truncation"),
        (round_half_up,  "Round-half-up"),
        (round_half_even, "Round-half-even"),
    ]

    all_stats = []
    for fn, name in methods:
        stats = compute_error_stats(acc_values, shift, fn, name)
        all_stats.append(stats)
        print()
        print_stats(stats)

    # 편향 비교
    print("\n  편향(Bias) 비교:")
    for s in all_stats:
        bias_level = "없음" if abs(s['mean_error']) < 0.01 else f"{s['mean_error']:+.4f} LSB"
        print(f"    {s['name']:20s}: {bias_level}")

    return all_stats


def demo_cumulative_error(n_layers: int = 10, shift: int = 14):
    """누적 오차: 층이 깊어질수록 편향이 어떻게 누적되는가"""
    print("\n" + "=" * 60)
    print(f"  누적 오차 시뮬레이션 ({n_layers}층, SHIFT={shift})")
    print("=" * 60)

    rng = np.random.default_rng(0)
    n_pixels = 100

    trunc_errors  = []
    round_errors  = []

    for layer in range(n_layers):
        acc = rng.integers(-147456, 147457, size=n_pixels, dtype=np.int32)
        exact   = acc.astype(np.float64) / (1 << shift)
        t_out   = truncate(acc, shift).astype(np.float64)
        r_out   = round_half_up(acc, shift).astype(np.float64)

        trunc_errors.append(float(np.mean(t_out - exact)))
        round_errors.append(float(np.mean(r_out - exact)))

    print(f"\n  {'레이어':>8}  {'Truncation 평균 오차':>22}  {'Round-half-up 평균 오차':>24}")
    print("  " + "-" * 60)
    for i in range(n_layers):
        print(f"  {i+1:>8}  {trunc_errors[i]:>+22.6f}  {round_errors[i]:>+24.6f}")

    print()
    trunc_cumulative = sum(trunc_errors)
    round_cumulative = sum(round_errors)
    print(f"  누적 합계:")
    print(f"    Truncation  : {trunc_cumulative:+.4f} LSB  ← 편향 누적!")
    print(f"    Round-half-up: {round_cumulative:+.4f} LSB  ← 거의 0")


# ──────────────────────────────────────────────────────────────────────────────
# matplotlib 히스토그램 (선택)
# ──────────────────────────────────────────────────────────────────────────────

def plot_error_histogram(n_samples: int = 10000, shift: int = 14):
    """오차 히스토그램 (matplotlib 설치 필요)"""
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("\n  matplotlib 미설치 — 히스토그램 건너뜀")
        print("  설치: pip install matplotlib")
        return

    rng = np.random.default_rng(42)
    max_acc = 16384 * 9
    acc_values = rng.integers(-max_acc, max_acc + 1, size=n_samples, dtype=np.int32)

    exact      = acc_values.astype(np.float64) / (1 << shift)
    trunc_err  = truncate(acc_values, shift).astype(np.float64) - exact
    round_err  = round_half_up(acc_values, shift).astype(np.float64) - exact

    fig, axes = plt.subplots(1, 2, figsize=(12, 4))

    axes[0].hist(trunc_err, bins=50, color='salmon', edgecolor='darkred', alpha=0.8)
    axes[0].axvline(np.mean(trunc_err), color='red', linestyle='--',
                    label=f'평균={np.mean(trunc_err):.4f}')
    axes[0].set_title(f'Truncation 오차 분포 (SHIFT={shift})')
    axes[0].set_xlabel('오차 [LSB]')
    axes[0].set_ylabel('빈도')
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    axes[1].hist(round_err, bins=50, color='lightblue', edgecolor='navy', alpha=0.8)
    axes[1].axvline(np.mean(round_err), color='blue', linestyle='--',
                    label=f'평균={np.mean(round_err):.4f}')
    axes[1].set_title(f'Round-half-up 오차 분포 (SHIFT={shift})')
    axes[1].set_xlabel('오차 [LSB]')
    axes[1].set_ylabel('빈도')
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)

    plt.tight_layout()
    out_path = "rounding_error_histogram.png"
    plt.savefig(out_path, dpi=150, bbox_inches='tight')
    print(f"\n  히스토그램 저장: {out_path}")
    plt.show()


# ──────────────────────────────────────────────────────────────────────────────
# 메인
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    SHIFT = 14  # MNIST 기준

    demo_step_by_step(SHIFT)
    demo_error_distribution(n_samples=10000, shift=SHIFT)
    demo_cumulative_error(n_layers=10, shift=SHIFT)

    # matplotlib 히스토그램 (--plot 옵션 시 실행)
    if "--plot" in sys.argv:
        plot_error_histogram(n_samples=10000, shift=SHIFT)

    print("\n" + "=" * 60)
    print("  결론")
    print("=" * 60)
    print("  1. Truncation: 항상 음의 방향 편향 → 층이 깊어질수록 누적")
    print("  2. Round-half-up: 편향 없음 → RTL 구현 단순 (덧셈+시프트)")
    print("  3. Round-half-even: 편향 가장 낮지만 RTL 복잡")
    print("  4. 교재 채택: Round-half-up (DSP48E1 C 입력 활용 가능)")
    print()
    print("  RTL 구현 (1줄):")
    print(f"    assign acc_rounded = acc + 32'd{1 << (SHIFT-1)};  // 2^{SHIFT-1}")
    print(f"    assign result = acc_rounded >>> {SHIFT};")
