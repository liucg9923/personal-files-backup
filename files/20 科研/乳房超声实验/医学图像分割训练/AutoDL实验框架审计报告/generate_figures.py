from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
from PIL import Image


BASE = Path("/Users/liucg/Downloads/科研相关/1.8 科研训练/AutoDL实验框架审计报告")
ASSETS = BASE / "assets"
TEMP = Path("/private/tmp/autodl-report.65aqRu")


def configure_matplotlib():
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
    ]
    for path in candidates:
        if Path(path).exists():
            font_manager.fontManager.addfont(path)
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=path).get_name()
            break
    plt.rcParams["axes.unicode_minus"] = False


def create_workflow_figure():
    fig, ax = plt.subplots(figsize=(12, 3.1), dpi=180)
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 3.1)
    ax.axis("off")
    labels = [
        "BUS-UCLM\n原图+掩膜",
        "Dataset\n缩放/填充/增强",
        "DataLoader\n分批",
        "分割模型\n4 选 1",
        "CE + Dice\n损失",
        "AdamW\n参数更新",
        "验证/测试\n指标",
        "CSV/图像\n结果",
    ]
    colors = ["#E8EEF5", "#EAF4F1", "#F2F4F7", "#E8EEF5", "#FFF6DA", "#EAF4F1", "#FDECEC", "#F2F4F7"]
    xs = np.linspace(0.15, 10.65, len(labels))
    for i, (x, label, color) in enumerate(zip(xs, labels, colors)):
        rect = plt.Rectangle((x, 1.05), 1.2, 1.05, facecolor=color, edgecolor="#49657A", linewidth=1.2)
        ax.add_patch(rect)
        ax.text(x + 0.6, 1.575, label, ha="center", va="center", fontsize=8.6, color="#16324F")
        if i < len(labels) - 1:
            ax.annotate("", xy=(xs[i + 1] - 0.05, 1.575), xytext=(x + 1.25, 1.575),
                        arrowprops=dict(arrowstyle="->", color="#6A7F8E", lw=1.4))
    ax.text(6, 2.72, "当前训练系统的端到端主线", ha="center", va="center", fontsize=13, weight="bold", color="#16324F")
    fig.tight_layout(pad=0.4)
    fig.savefig(ASSETS / "workflow.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def create_mask_bug_figure():
    items = [
        ("SHST_005（良性）", TEMP / "SHST_005_mask.png"),
        ("SIBA_000（恶性）", TEMP / "SIBA_000_mask.png"),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(9.4, 5.6), dpi=180)
    for row, (name, path) in enumerate(items):
        raw = np.array(Image.open(path).convert("RGB"))
        gray = np.array(Image.open(path).convert("L"))
        binary = (gray > 127).astype(np.uint8) * 255
        axes[row, 0].imshow(raw)
        axes[row, 1].imshow(gray, cmap="gray", vmin=0, vmax=255)
        axes[row, 2].imshow(binary, cmap="gray", vmin=0, vmax=255)
        axes[row, 0].set_ylabel(name, fontsize=10.5, color="#16324F", weight="bold")
        for col in range(3):
            axes[row, col].set_xticks([])
            axes[row, col].set_yticks([])
    for ax, title in zip(axes[0], ["原始彩色掩膜", "转灰度", "当前 >127 结果"]):
        ax.set_title(title, fontsize=11.5, color="#16324F", weight="bold")
    axes[0, 1].text(0.5, -0.11, "绿色灰度约 150", transform=axes[0, 1].transAxes, ha="center", fontsize=9, color="#256D5B")
    axes[1, 1].text(0.5, -0.11, "红色灰度约 76", transform=axes[1, 1].transAxes, ha="center", fontsize=9, color="#9B1C1C")
    axes[0, 2].text(0.5, -0.11, "良性病灶被保留", transform=axes[0, 2].transAxes, ha="center", fontsize=9, color="#256D5B")
    axes[1, 2].text(0.5, -0.11, "恶性病灶被清空", transform=axes[1, 2].transAxes, ha="center", fontsize=9, color="#9B1C1C", weight="bold")
    fig.suptitle("当前掩膜二值化对良性和恶性标注的不同影响", fontsize=14, color="#16324F", weight="bold", y=0.99)
    fig.tight_layout(rect=(0, 0.02, 1, 0.95), h_pad=1.8)
    fig.savefig(ASSETS / "mask_threshold_bug.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def create_metrics_figure():
    models = ["SwinUNet", "EGEUNet", "MaskUNet", "EfficientViM"]
    dice = [0.608976, 0.655223, 0.708207, 0.733174]
    iou = [0.437790, 0.487236, 0.548235, 0.578749]
    x = np.arange(len(models))
    width = 0.34
    fig, ax = plt.subplots(figsize=(8.6, 4.6), dpi=180)
    bars1 = ax.bar(x - width / 2, dice, width, label="Foreground Dice", color="#2E74B5")
    bars2 = ax.bar(x + width / 2, iou, width, label="Foreground IoU", color="#D49A2A")
    ax.set_ylim(0, 0.82)
    ax.set_xticks(x, models)
    ax.set_ylabel("指标值")
    ax.set_title("历史前景指标（仅作待复核线索）", fontsize=13, color="#16324F", weight="bold")
    ax.grid(axis="y", alpha=0.2)
    ax.legend(frameon=False, ncol=2, loc="upper left")
    for bars in (bars1, bars2):
        for bar in bars:
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.012,
                    f"{bar.get_height():.3f}", ha="center", va="bottom", fontsize=8.5)
    ax.text(0.5, -0.19, "注：恶性标注丢失、测试集复用和指标实现问题尚未修复，不能解读为最终模型排名。",
            transform=ax.transAxes, ha="center", va="center", fontsize=8.8, color="#9B1C1C")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(ASSETS / "historical_metrics.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    configure_matplotlib()
    create_workflow_figure()
    create_mask_bug_figure()
    create_metrics_figure()


if __name__ == "__main__":
    main()
