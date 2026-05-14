"""
axi_timing_sim.py
Chapter 30 — AXI4-Stream 타이밍 시뮬레이터 (Python)

AXI4-Stream VALID/READY 핸드셰이크와 TLAST 동작을
Python으로 시각화하는 교육용 시뮬레이터.

실행: python axi_timing_sim.py
의존성: matplotlib (pip install matplotlib)
"""

import random
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches


def simulate_axis(num_data: int, stall_prob: float = 0.3, seed: int = 42):
    """
    AXI4-Stream 핸드셰이크 시뮬레이션.

    Parameters
    ----------
    num_data   : 전송할 데이터 beat 수
    stall_prob : 매 사이클 READY=0(Backpressure) 확률
    seed       : 랜덤 시드 (재현성)

    Returns
    -------
    cycles : 전체 시뮬레이션 사이클 수
    log    : [(cycle, tvalid, tready, tdata, tlast, handshake), ...]
    """
    random.seed(seed)
    log = []
    cycle = 0
    beat_sent = 0
    # VALID는 데이터가 있으면 항상 1
    while beat_sent < num_data:
        tvalid = 1  # 마스터가 항상 데이터 준비
        tready = 0 if random.random() < stall_prob else 1  # 슬레이브 준비 여부
        tlast = 1 if beat_sent == num_data - 1 else 0
        handshake = (tvalid == 1) and (tready == 1)
        # 현재 데이터 값 (예시: beat 번호 기반 INT8 값)
        tdata = (beat_sent * 13 + 7) & 0xFF
        log.append((cycle, tvalid, tready, tdata, tlast, handshake))
        if handshake:
            beat_sent += 1
        cycle += 1
        if cycle > num_data * 10:
            print("[WARN] simulation timeout")
            break
    return cycle, log


def plot_timing(log, filename="axis_timing.png"):
    """
    시뮬레이션 결과를 타이밍 다이어그램으로 저장.
    """
    cycles = [e[0] for e in log]
    tvalid = [e[1] for e in log]
    tready = [e[2] for e in log]
    tlast  = [e[4] for e in log]
    hs     = [e[5] for e in log]

    fig, axes = plt.subplots(4, 1, figsize=(14, 8), sharex=True)
    fig.suptitle("AXI4-Stream Timing Diagram (VALID / READY Handshake)", fontsize=14)

    def step_plot(ax, x, y, label, color):
        # step-style plot
        xs = []
        ys = []
        for i, (xi, yi) in enumerate(zip(x, y)):
            if i == 0:
                xs.append(xi)
                ys.append(yi)
            else:
                xs.append(xi)
                ys.append(ys[-1])
                xs.append(xi)
                ys.append(yi)
        ax.plot(xs, ys, color=color, linewidth=1.8)
        ax.set_ylabel(label, fontsize=10)
        ax.set_ylim(-0.2, 1.4)
        ax.set_yticks([0, 1])
        ax.grid(axis="x", linestyle="--", alpha=0.5)

    step_plot(axes[0], cycles, tvalid, "TVALID", "#2980b9")
    step_plot(axes[1], cycles, tready, "TREADY", "#27ae60")
    step_plot(axes[2], cycles, tlast,  "TLAST",  "#e74c3c")
    step_plot(axes[3], cycles, hs,     "Handshake\n(V&R)", "#8e44ad")

    # 핸드셰이크 발생 사이클 강조
    for i, (c, h) in enumerate(zip(cycles, hs)):
        if h:
            for ax in axes:
                ax.axvline(x=c, color="#f39c12", linewidth=1.0, alpha=0.6)

    axes[3].set_xlabel("Clock Cycle", fontsize=11)
    yellow_patch = mpatches.Patch(color="#f39c12", alpha=0.6, label="Handshake 발생")
    fig.legend(handles=[yellow_patch], loc="upper right")
    plt.tight_layout()
    plt.savefig(filename, dpi=100, bbox_inches="tight")
    print(f"[INFO] Timing diagram saved to {filename}")


def print_stats(num_data, total_cycles, log):
    """
    전송 통계 출력.
    """
    handshakes = sum(1 for e in log if e[5])
    stall_cycles = total_cycles - handshakes
    efficiency = handshakes / total_cycles * 100 if total_cycles > 0 else 0
    print("=" * 50)
    print(f"AXI4-Stream 전송 통계")
    print(f"  전송 데이터 수   : {num_data} beat")
    print(f"  총 소요 사이클   : {total_cycles} cycle")
    print(f"  핸드셰이크 발생  : {handshakes} cycle")
    print(f"  스톨 사이클      : {stall_cycles} cycle")
    print(f"  버스 효율        : {efficiency:.1f}%")
    print("=" * 50)


if __name__ == "__main__":
    NUM_DATA = 16      # 전송할 데이터 beat 수
    STALL_PROB = 0.35  # READY=0 확률 (백프레셔 강도)

    total_cycles, log = simulate_axis(NUM_DATA, stall_prob=STALL_PROB)
    print_stats(NUM_DATA, total_cycles, log)
    plot_timing(log, filename="axis_timing.png")

    # 타이밍 로그 출력 (상위 20사이클)
    print("\n[Timing Log] 상위 20 사이클:")
    print(f"{'Cycle':>6} | {'TVALID':>6} | {'TREADY':>6} | {'TDATA':>6} | {'TLAST':>5} | {'HS':>4}")
    print("-" * 48)
    for entry in log[:20]:
        cyc, tv, tr, td, tl, hs = entry
        print(f"{cyc:>6} | {tv:>6} | {tr:>6} | {td:>6} | {tl:>5} | {int(hs):>4}")
