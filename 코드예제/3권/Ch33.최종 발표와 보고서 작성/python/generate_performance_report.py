"""
generate_performance_report.py — Level 4 성능 분석 그래프 생성
Ch33 최종 발표 자료 준비

사용법:
    python generate_performance_report.py [uart_log.txt]
출력:
    latency_breakdown.png  — Latency 분해 파이 차트
    fps_timeline.png       — FPS 시계열 그래프
    confusion_matrix.png   — 오분류 혼동 행렬 (측정값 입력 필요)
    performance_summary.txt — 텍스트 요약
"""

import sys
import re
import os
import numpy as np

def parse_uart_log(filepath):
    """UART 로그에서 성능 데이터 파싱"""
    preproc_us, cnn_us, lat_ms, fps_list = [], [], [], []

    if not os.path.exists(filepath):
        # 더미 데이터 생성 (파일 없을 때 예시)
        print(f"File not found: {filepath}. Using synthetic data.")
        np.random.seed(42)
        preproc_us = list(np.random.normal(3200, 200, 100).astype(int))
        cnn_us     = list(np.random.normal(1400, 50, 100).astype(int))
        lat_ms     = list(np.random.normal(8, 1, 100).astype(int))
        fps_list   = list(np.random.normal(29.5, 0.5, 100))
        return preproc_us, cnn_us, lat_ms, fps_list

    with open(filepath) as f:
        for line in f:
            # "[L4] FPS=30 Class=7 Conf=95% Preproc=3200 CNN=1400 Lat=8ms"
            m = re.search(r'FPS=(\d+).*Preproc=(\d+).*CNN=(\d+).*Lat=(\d+)', line)
            if m:
                fps_list.append(int(m.group(1)))
                preproc_us.append(int(m.group(2)))
                cnn_us.append(int(m.group(3)))
                lat_ms.append(int(m.group(4)))

    return preproc_us, cnn_us, lat_ms, fps_list

def plot_latency_breakdown(preproc_us, cnn_us, lat_ms):
    """Latency 분해 파이 차트"""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed. Skipping plots.")
        return

    avg_preproc = np.mean(preproc_us) / 1000.0   # us → ms
    avg_cnn     = np.mean(cnn_us) / 1000.0
    avg_other   = np.mean(lat_ms) - avg_preproc - avg_cnn
    if avg_other < 0: avg_other = 0

    labels  = ['Preproc\n(ROI+Resize+Gray)', 'CNN 추론', 'DMA+Overlay+기타']
    sizes   = [avg_preproc, avg_cnn, avg_other]
    colors  = ['#e07b39', '#c0392b', '#7b5ea7']
    explode = (0.05, 0.05, 0)

    fig, ax = plt.subplots(figsize=(7, 5))
    wedges, texts, autotexts = ax.pie(
        sizes, explode=explode, labels=labels, colors=colors,
        autopct='%1.1f%%', startangle=90, textprops={'fontsize': 11}
    )
    ax.set_title(f'Level 4 Latency Breakdown\n(Total avg: {np.mean(lat_ms):.1f} ms)',
                 fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig('latency_breakdown.png', dpi=150)
    print("Saved: latency_breakdown.png")
    plt.close()

def plot_fps_timeline(fps_list):
    """FPS 시계열 그래프"""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        return

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(fps_list, color='#2980b9', linewidth=1.2, label='FPS per second')
    ax.axhline(y=25, color='#e07b39', linestyle='--', linewidth=1.5, label='Min target (25fps)')
    ax.axhline(y=np.mean(fps_list), color='#27ae60', linestyle='-.',
               linewidth=1.5, label=f'Average ({np.mean(fps_list):.1f} fps)')
    ax.set_xlabel('Time (seconds)', fontsize=12)
    ax.set_ylabel('FPS', fontsize=12)
    ax.set_title('Level 4 FPS Timeline', fontsize=13, fontweight='bold')
    ax.legend(fontsize=10)
    ax.set_ylim(0, 35)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig('fps_timeline.png', dpi=150)
    print("Saved: fps_timeline.png")
    plt.close()

def plot_confusion_matrix(cm_data=None):
    """오분류 혼동 행렬"""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        return

    if cm_data is None:
        # 예시 혼동 행렬 (10×10, 대각선 = 정답)
        cm = np.eye(10, dtype=int) * 9
        cm[4, 9] = 1  # 4를 9로 오분류
        cm[5, 6] = 1  # 5를 6으로 오분류
        cm[7, 1] = 1  # 7을 1로 오분류
    else:
        cm = np.array(cm_data)

    fig, ax = plt.subplots(figsize=(8, 6))
    im = ax.imshow(cm, cmap='Blues')
    ax.set_xticks(range(10))
    ax.set_yticks(range(10))
    ax.set_xticklabels(range(10))
    ax.set_yticklabels(range(10))
    ax.set_xlabel('Predicted Class', fontsize=12)
    ax.set_ylabel('True Class', fontsize=12)
    ax.set_title('Confusion Matrix (100 Test Images)', fontsize=13, fontweight='bold')

    for i in range(10):
        for j in range(10):
            if cm[i, j] > 0:
                color = 'white' if cm[i, j] > 5 else 'black'
                ax.text(j, i, str(cm[i, j]), ha='center', va='center',
                        color=color, fontsize=10)

    plt.colorbar(im, ax=ax)
    plt.tight_layout()
    plt.savefig('confusion_matrix.png', dpi=150)
    print("Saved: confusion_matrix.png")
    plt.close()

def save_text_summary(preproc_us, cnn_us, lat_ms, fps_list):
    """텍스트 요약 저장"""
    with open('performance_summary.txt', 'w', encoding='utf-8') as f:
        f.write("=" * 50 + "\n")
        f.write("3권 Level 4 최종 성능 보고서\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"샘플 수: {len(lat_ms)}회\n\n")
        f.write("--- Latency 분해 ---\n")
        f.write(f"  전처리 (ROI+Resize+Gray+Quant): "
                f"avg={np.mean(preproc_us)/1000:.2f}ms, "
                f"max={np.max(preproc_us)/1000:.2f}ms\n")
        f.write(f"  CNN 추론:                        "
                f"avg={np.mean(cnn_us)/1000:.2f}ms, "
                f"max={np.max(cnn_us)/1000:.2f}ms\n")
        f.write(f"  전체 Latency:                    "
                f"avg={np.mean(lat_ms):.1f}ms, "
                f"max={np.max(lat_ms):.1f}ms\n\n")
        f.write("--- FPS ---\n")
        f.write(f"  평균: {np.mean(fps_list):.1f} fps\n")
        f.write(f"  최솟값: {np.min(fps_list):.0f} fps\n")
        f.write(f"  >=25fps 비율: {100*sum(f>=25 for f in fps_list)/len(fps_list):.0f}%\n\n")
        f.write("--- 판정 ---\n")
        passed = (np.mean(fps_list) >= 25 and np.mean(lat_ms) <= 33)
        f.write(f"  Level 4 성능 기준: {'PASS' if passed else 'FAIL'}\n")
    print("Saved: performance_summary.txt")

def main():
    log_file = sys.argv[1] if len(sys.argv) > 1 else 'uart_log.txt'
    print(f"=== Level 4 Performance Analysis ===")
    print(f"Input: {log_file}\n")

    preproc_us, cnn_us, lat_ms, fps_list = parse_uart_log(log_file)

    if not preproc_us:
        print("No data found. Check log format.")
        return

    plot_latency_breakdown(preproc_us, cnn_us, lat_ms)
    plot_fps_timeline(fps_list)
    plot_confusion_matrix()
    save_text_summary(preproc_us, cnn_us, lat_ms, fps_list)
    print("\nDone. Check: latency_breakdown.png, fps_timeline.png, confusion_matrix.png")

if __name__ == '__main__':
    main()
