"""用科研配色模拟相关性数据并绘制热力图。

运行：
    python 10.24.py

图片会保存为当前目录下的 ``simulated_heatmap.png``。
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np


# 图片中的科研配色：蓝色 -> 中性浅色 -> 红色
PALETTE = [
    "#104E8B",
    "#376B9E",
    "#5F89B7",
    "#AFC3D8",
    "#C5E9E3",
    "#D7E1EB",
    "#F2DADA",
    "#E5B5B5",
    "#D89090",
    "#B22222",
]


def simulate_correlation(seed: int = 2024) -> np.ndarray:
    """生成带有正、负相关结构的模拟数据，并返回相关系数矩阵。"""
    rng = np.random.default_rng(seed)
    n_samples = 90
    n_features = 10

    # 两个潜在因子制造成组的正相关和负相关，噪声让结果更接近真实数据。
    latent = rng.normal(size=(n_samples, 2))
    loadings = np.array(
        [
            [0.88, 0.05],
            [0.78, 0.18],
            [0.72, 0.28],
            [0.60, 0.42],
            [0.50, 0.56],
            [-0.46, 0.56],
            [-0.60, 0.42],
            [-0.72, 0.28],
            [-0.78, 0.18],
            [-0.88, 0.05],
        ]
    )
    noise = rng.normal(scale=0.55, size=(n_samples, n_features))
    data = latent @ loadings.T + noise

    # 标准化后计算 Pearson 相关矩阵，并修正数值误差造成的越界。
    data = (data - data.mean(axis=0)) / data.std(axis=0, ddof=1)
    correlation = np.corrcoef(data, rowvar=False)
    return np.clip(correlation, -1, 1)


def draw_heatmap(correlation: np.ndarray, output_path: Path) -> None:
    """绘制并保存带数值标注的相关性热力图。"""
    labels = [f"Gene {i}" for i in range(1, correlation.shape[0] + 1)]
    # imshow 的数值方向是 -1 -> +1；反转后与示例图一致：正相关为蓝色，负相关为红色。
    cmap = LinearSegmentedColormap.from_list("research_diverging", PALETTE[::-1], N=256)

    # 全局设置字体；Times New Roman 不存在时 matplotlib 会自动使用相近字体。
    plt.rcParams.update(
        {
            "font.family": "Times New Roman",
            "font.size": 11,
            "axes.unicode_minus": False,
        }
    )

    fig, ax = plt.subplots(figsize=(9.2, 7.8), dpi=160)
    image = ax.imshow(correlation, cmap=cmap, vmin=-1, vmax=1, aspect="equal")

    ax.set_xticks(np.arange(len(labels)), labels=labels, rotation=45, ha="right")
    ax.set_yticks(np.arange(len(labels)), labels=labels)
    ax.set_xlabel("Features", labelpad=10, fontweight="bold")
    ax.set_ylabel("Features", labelpad=10, fontweight="bold")
    ax.set_title("Simulated Correlation Heatmap", pad=16, fontsize=16, fontweight="bold")

    # 白色网格线把每个单元格分开，视觉上更接近示例图。
    ax.set_xticks(np.arange(-0.5, len(labels), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(labels), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.2)
    ax.tick_params(which="minor", bottom=False, left=False)

    # 根据底色深浅自动选择黑/白标注文字，提高可读性。
    for row in range(correlation.shape[0]):
        for col in range(correlation.shape[1]):
            value = correlation[row, col]
            text_color = "white" if abs(value) >= 0.55 else "#17324D"
            ax.text(
                col,
                row,
                f"{value:.2f}",
                ha="center",
                va="center",
                color=text_color,
                fontsize=8.5,
                fontweight="bold" if row == col else "normal",
            )

    colorbar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    colorbar.set_label("Pearson correlation (r)", rotation=270, labelpad=18)
    colorbar.set_ticks([-1, -0.5, 0, 0.5, 1])

    fig.text(
        0.01,
        0.01,
        "Data are simulated for illustration (seed = 2024)",
        fontsize=9,
        color="#5F89B7",
    )
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(output_path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.show()


if __name__ == "__main__":
    result_path = Path(__file__).with_name("simulated_heatmap.png")
    matrix = simulate_correlation()
    draw_heatmap(matrix, result_path)
    print(f"Heatmap saved to: {result_path.resolve()}")
