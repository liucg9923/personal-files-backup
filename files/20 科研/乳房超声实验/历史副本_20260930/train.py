import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader
import torch.backends.cudnn as cudnn
from torchvision import transforms
import numpy as np
import os
import random
import logging
from matplotlib import pyplot as plt
from tqdm import tqdm
from sklearn.metrics import confusion_matrix, roc_auc_score, average_precision_score
from torch.cuda.amp import autocast as autocast, GradScaler
import pandas as pd
import warnings
import cv2
from PIL import Image
warnings.filterwarnings("ignore")

# Import models
from models.egeunet import EGEUNet
from models.swinunet import SwinTransformerSys
from models.maskunet import MaskUNet
from models.efficientvimggg import EfficientViMSeg


# ==================== Data Augmentation Classes ====================
class myAddNoise:
    def __init__(self, noise_type='gaussian', noise_level=0.05, prob=0.5):
        self.noise_type = noise_type
        self.noise_level = noise_level
        self.prob = prob

    def __call__(self, data):
        image, mask = data
        if random.random() > self.prob:
            return image, mask
        if self.noise_type == 'gaussian':
            noise = np.random.normal(0, self.noise_level, image.shape)
            image = image + noise
        return np.clip(image, 0, 255), mask


class myToTensor:
    def __call__(self, data):
        image, mask = data
        image = np.nan_to_num(image, nan=0.0, posinf=0.0, neginf=0.0)
        mask = np.nan_to_num(mask, nan=0.0, posinf=0.0, neginf=0.0)

        # Process image - RGB to tensor format [C, H, W]
        if len(image.shape) == 3:
            image = image.transpose(2, 0, 1)
        elif len(image.shape) == 2:
            image = np.expand_dims(image, axis=0)

        # Process mask - ensure 2D and convert to long
        if len(mask.shape) > 2:
            mask = np.squeeze(mask)
        if len(mask.shape) == 2:
            mask = np.expand_dims(mask, axis=0)  # Convert to [1, H, W]

        return torch.tensor(image, dtype=torch.float32), torch.tensor(mask, dtype=torch.long)


class myNormalize:
    def __init__(self, mean=None, std=None):
        self.mean = mean
        self.std = std

    def __call__(self, data):
        image, mask = data
        image = np.nan_to_num(image, nan=0.0, posinf=0.0, neginf=0.0)
        if self.mean is None or self.std is None:
            self.mean, self.std = np.mean(image, axis=(0, 1), keepdims=True), np.std(image, axis=(0, 1),
                                                                                     keepdims=True) + 1e-8
        self.std = np.where(self.std < 1e-8, 1.0, self.std)
        return np.clip((image - self.mean) / self.std, -5, 5), mask


class myRandomCrop:
    def __init__(self, size_h=512, size_w=512):
        self.size_h, self.size_w = size_h, size_w

    def __call__(self, data):
        image, mask = data
        h, w = image.shape[:2]

        if h < self.size_h or w < self.size_w:
            # 计算需要放大的比例
            scale = max(self.size_h / h, self.size_w / w)
            new_h, new_w = int(h * scale), int(w * scale)

            # 使用双线性插值放大图像（保持平滑）
            image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
            # 使用最近邻插值放大掩码（保持标签准确）
            mask = cv2.resize(mask, (new_w, new_h), interpolation=cv2.INTER_NEAREST)

            h, w = image.shape[:2]

        max_top = h - self.size_h
        max_left = w - self.size_w

        # 如果图像刚好等于目标尺寸，直接返回
        if max_top == 0 and max_left == 0:
            return image, mask

        # 随机选择裁剪位置
        top = np.random.randint(0, max_top + 1) if max_top > 0 else 0
        left = np.random.randint(0, max_left + 1) if max_left > 0 else 0

        return (image[top:top + self.size_h, left:left + self.size_w],
                mask[top:top + self.size_h, left:left + self.size_w])


class myRandomFlipRotation:
    def __init__(self, flip_p=0.5, rotate_p=0.5):
        self.flip_p, self.rotate_p = flip_p, rotate_p

    def __call__(self, data):
        image, mask = data
        if random.random() < self.flip_p:
            image, mask = np.flip(image, axis=1).copy(), np.flip(mask, axis=1).copy()
        if random.random() < self.flip_p:
            image, mask = np.flip(image, axis=0).copy(), np.flip(mask, axis=0).copy()
        if random.random() < self.rotate_p:
            k = random.randint(0, 3)
            if k != 0:
                image, mask = np.rot90(image, k=k, axes=(0, 1)).copy(), np.rot90(mask, k=k, axes=(0, 1)).copy()
        return image, mask


def set_data_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    os.environ['PYTHONHASHSEED'] = str(seed)


def set_model_seed(seed=None):
    if seed is not None:
        torch.manual_seed(seed)
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        cudnn.deterministic = True
        cudnn.benchmark = False
    else:
        cudnn.deterministic = False
        cudnn.benchmark = True


def get_logger(name, log_dir):
    os.makedirs(log_dir, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    handler = logging.StreamHandler()
    handler.setLevel(logging.INFO)
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger


def plot_metrics(metrics_history, save_dir):
    """Plot training metrics curves with 6 subplots arranged in 3 rows and 2 columns"""
    os.makedirs(save_dir, exist_ok=True)
    if not metrics_history.get('train_loss'):
        print("Warning: No training data to plot")
        return

    fig, axes = plt.subplots(3, 2, figsize=(16, 18))
    fig.suptitle('Training Metrics - Foreground Segmentation', fontsize=16, fontweight='bold')
    epochs = range(1, len(metrics_history['train_loss']) + 1)

    # Loss curves
    axes[0, 0].plot(epochs[:len(metrics_history['train_loss'])], metrics_history['train_loss'],
                    label='Train Loss', linewidth=2, color='blue')
    axes[0, 0].plot(epochs[:len(metrics_history['test_loss'])], metrics_history['test_loss'],
                    label='Test Loss', linewidth=2, color='red')
    axes[0, 0].set_title('Loss Curves')
    axes[0, 0].set_xlabel('Epochs')
    axes[0, 0].set_ylabel('Loss')
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)

    # Accuracy metrics
    axes[0, 1].plot(epochs[:len(metrics_history['test_accuracy_micro'])], metrics_history['test_accuracy_micro'],
                    label='Accuracy', linewidth=2, color='green')
    axes[0, 1].plot(epochs[:len(metrics_history['test_balanced_accuracy_micro'])],
                    metrics_history['test_balanced_accuracy_micro'],
                    label='Balanced Accuracy', linewidth=2, color='orange')
    axes[0, 1].set_title('Accuracy Metrics')
    axes[0, 1].set_xlabel('Epochs')
    axes[0, 1].set_ylabel('Value')
    axes[0, 1].legend()
    axes[0, 1].grid(True, alpha=0.3)

    # Precision/Recall/F1
    axes[1, 0].plot(epochs[:len(metrics_history['test_precision_micro'])], metrics_history['test_precision_micro'],
                    label='Precision', linewidth=2, color='purple')
    axes[1, 0].plot(epochs[:len(metrics_history['test_recall_micro'])], metrics_history['test_recall_micro'],
                    label='Recall', linewidth=2, color='brown')
    axes[1, 0].plot(epochs[:len(metrics_history['test_f1_micro'])], metrics_history['test_f1_micro'],
                    label='F1-Score', linewidth=2, color='cyan')
    axes[1, 0].set_title('Precision/Recall/F1')
    axes[1, 0].set_xlabel('Epochs')
    axes[1, 0].set_ylabel('Value')
    axes[1, 0].legend()
    axes[1, 0].grid(True, alpha=0.3)

    # Segmentation metrics - IoU
    axes[1, 1].plot(epochs[:len(metrics_history['test_iou_micro'])], metrics_history['test_iou_micro'],
                    label='IoU', linewidth=2, color='magenta')
    axes[1, 1].set_title('IoU Metric')
    axes[1, 1].set_xlabel('Epochs')
    axes[1, 1].set_ylabel('Value')
    axes[1, 1].legend()
    axes[1, 1].grid(True, alpha=0.3)

    # Segmentation metrics - Dice
    axes[2, 0].plot(epochs[:len(metrics_history['test_dice_micro'])], metrics_history['test_dice_micro'],
                    label='Dice', linewidth=2, color='darkgreen')
    axes[2, 0].set_title('Dice Metric')
    axes[2, 0].set_xlabel('Epochs')
    axes[2, 0].set_ylabel('Value')
    axes[2, 0].legend()
    axes[2, 0].grid(True, alpha=0.3)

    # AUC-ROC/AP
    axes[2, 1].plot(epochs[:len(metrics_history['test_auc_roc_micro'])], metrics_history['test_auc_roc_micro'],
                    label='AUC-ROC', linewidth=2, color='navy')
    axes[2, 1].plot(epochs[:len(metrics_history['test_avg_precision_micro'])],
                    metrics_history['test_avg_precision_micro'],
                    label='Average Precision', linewidth=2, color='crimson')
    axes[2, 1].set_title('AUC-ROC and AP')
    axes[2, 1].set_xlabel('Epochs')
    axes[2, 1].set_ylabel('Value')
    axes[2, 1].legend()
    axes[2, 1].grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(os.path.join(save_dir, 'foreground_metrics_curves.png'), dpi=300, bbox_inches='tight')
    plt.close()
    print(f"Saved metrics curves to: {os.path.join(save_dir, 'foreground_metrics_curves.png')}")


def save_metrics_to_csv(metrics_history, save_dir, filename='foreground_metrics_history.csv'):
    """Save metrics to CSV file"""
    os.makedirs(save_dir, exist_ok=True)
    df = pd.DataFrame({k: v for k, v in metrics_history.items() if isinstance(v, list) and k != 'epoch'})
    if 'epoch' in metrics_history:
        df.insert(0, 'epoch', metrics_history['epoch'][:len(df)])
    df.to_csv(os.path.join(save_dir, filename), index=False, float_format='%.6f')
    print(f"Saved metrics to CSV: {os.path.join(save_dir, filename)}")
    return df


# ==================== Segmentation Visualization Functions ====================
def save_segmentation_results(model, test_loader, config, save_dir='results/foreground_segmentation'):
    """
    Save foreground segmentation result images
    Args:
        model: Trained model
        test_loader: Test data loader
        config: Configuration object
        save_dir: Save directory
    """
    os.makedirs(save_dir, exist_ok=True)
    model.eval()

    print(f"\nGenerating foreground segmentation result images, saving to: {save_dir}")

    # Get test data
    images_list, masks_list, preds_list = [], [], []
    with torch.no_grad():
        for images, masks in tqdm(test_loader, desc="Processing test data"):
            images, masks = images.cuda().float(), masks.cuda().long()
            outputs = model(images)
            probs = F.softmax(outputs, dim=1)

            foreground_probs = probs[:, 1, :, :]

            preds = (foreground_probs > 0.5).long()

            images_list.append(images.cpu().numpy())
            masks_list.append(masks.cpu().numpy())
            preds_list.append(preds.cpu().numpy())

    if not images_list:
        print("Warning: No test data")
        return

    # Concatenate all batch data
    all_images = np.concatenate(images_list, axis=0)
    all_masks = np.concatenate(masks_list, axis=0)
    all_preds = np.concatenate(preds_list, axis=0)

    # Save first 20 test samples
    num_samples = min(20, len(all_images))

    for sample_idx in range(num_samples):
        # Create figure
        fig, axes = plt.subplots(1, 3, figsize=(15, 5))

        # Original image (RGB)
        image = all_images[sample_idx]
        if image.shape[0] == 3:  # CHW format
            img_display = image.transpose(1, 2, 0)
            img_display = (img_display - img_display.min()) / (img_display.max() - img_display.min() + 1e-8)
        else:
            img_display = image[0] if len(image.shape) == 3 else image

        axes[0].imshow(img_display)
        axes[0].set_title(f'Original Image (Sample {sample_idx + 1})')
        axes[0].axis('off')

        # Ground truth mask
        mask = all_masks[sample_idx]
        if mask.ndim == 3 and mask.shape[0] == 1:
            mask = mask.squeeze(0)
        axes[1].imshow(mask, cmap='gray', vmin=0, vmax=1)
        axes[1].set_title(f'Ground Truth (Foreground)')
        axes[1].axis('off')

        # Prediction result
        pred = all_preds[sample_idx]
        if pred.ndim == 3 and pred.shape[0] == 1:
            pred = pred.squeeze(0)
        axes[2].imshow(pred, cmap='gray', vmin=0, vmax=1)
        axes[2].set_title(f'Prediction (Foreground)')
        axes[2].axis('off')

        plt.suptitle(f'Foreground Segmentation Result (Sample {sample_idx + 1}/{num_samples})', fontsize=12)
        plt.tight_layout()

        # Save image
        save_path = os.path.join(save_dir, f'foreground_sample_{sample_idx + 1}.png')
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        plt.close()

    print(f"Foreground segmentation result images saved to: {save_dir}")


# ==================== Loss Function ====================
class MultiClassDiceCE(nn.Module):
    def __init__(self, num_classes=2, dice_weight=0.5, ce_weight=0.5, smooth=1e-7):
        super(MultiClassDiceCE, self).__init__()
        self.num_classes, self.dice_weight, self.ce_weight, self.smooth = num_classes, dice_weight, ce_weight, smooth
        self.ce_loss = nn.CrossEntropyLoss()

    def forward(self, pred, target):
        # Ensure target is 2D (batch_size, height, width)
        if target.dim() == 4:
            target = target.squeeze(1)  # Convert from [B, 1, H, W] to [B, H, W]

        ce_loss = self.ce_loss(pred, target)
        pred_softmax = torch.softmax(pred, dim=1)

        # Create one-hot encoding
        target_one_hot = F.one_hot(target, num_classes=self.num_classes).permute(0, 3, 1, 2).float()

        dice_loss = 0
        for class_idx in range(self.num_classes):
            pred_flat = pred_softmax[:, class_idx, :, :].contiguous().view(-1)
            target_flat = target_one_hot[:, class_idx, :, :].contiguous().view(-1)
            intersection = (pred_flat * target_flat).sum()
            dice_loss += 1 - (2. * intersection + self.smooth) / (pred_flat.sum() + target_flat.sum() + self.smooth)
        dice_loss /= self.num_classes
        return self.ce_weight * ce_loss + self.dice_weight * dice_loss


# ==================== Dataset Class ====================
    class ForegroundDataset(Dataset):
    def __init__(self, image_dir, mask_dir, mode='train', transform=None, split_ratio=0.8):
        super().__init__()
        self.image_dir = image_dir
        self.mask_dir = mask_dir
        self.mode = mode
        self.transform = transform
        self.split_ratio = split_ratio

        # 支持的图片后缀
        valid_ext = ('.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif')

        # 获取图像文件
        all_images = sorted([
            f for f in os.listdir(image_dir)
            if f.lower().endswith(valid_ext)
        ])

        valid_files = []
        missing_masks = []

        for img_file in all_images:
            # 获取不带扩展名的文件名
            base_name = os.path.splitext(img_file)[0]

            # 尝试查找对应的掩码文件
            mask_found = False
            for ext in ['.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif']:
                mask_file = base_name + ext
                mask_path = os.path.join(mask_dir, mask_file)
                if os.path.exists(mask_path):
                    valid_files.append((img_file, mask_file))  # 存储图像和掩码文件名对
                    mask_found = True
                    break

            if not mask_found:
                missing_masks.append(img_file)

        if missing_masks:
            print(f"[WARNING] Missing masks for {len(missing_masks)} images")
            print("Example:", missing_masks[:3])

        # 划分数据集
        split_idx = int(split_ratio * len(valid_files))

        if mode == 'train':
            self.file_pairs = valid_files[:split_idx]
        else:
            self.file_pairs = valid_files[split_idx:]

        print(f"Foreground dataset ({mode}): {len(self.file_pairs)} valid samples "
              f"(dropped {len(all_images) - len(valid_files)})")

    def __len__(self):
        return len(self.file_pairs)

    def __getitem__(self, idx):
        img_name, mask_name = self.file_pairs[idx]

        img_path = os.path.join(self.image_dir, img_name)
        mask_path = os.path.join(self.mask_dir, mask_name)

        image = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
        mask = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)
        mask = (mask > 127).astype(np.uint8)

        if image is None or mask is None:
            raise RuntimeError(
                f"Failed to read:\nImage: {img_path}\nMask: {mask_path}"
            )

        mask = (mask > 0).astype(np.uint8)

        target_size = 512

        h, w = image.shape[:2]

        # 计算缩放比例，保持宽高比
        scale = min(target_size / h, target_size / w)
        new_h, new_w = int(h * scale), int(w * scale)

        # 缩放图像和掩码
        image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        mask = cv2.resize(mask, (new_w, new_h), interpolation=cv2.INTER_NEAREST)

        # 计算需要填充的像素数
        pad_h = target_size - new_h
        pad_w = target_size - new_w

        # 上下左右均匀填充（使用黑色填充）
        top = pad_h // 2
        bottom = pad_h - top
        left = pad_w // 2
        right = pad_w - left

        # 填充图像
        if len(image.shape) == 3:
            image = cv2.copyMakeBorder(image, top, bottom, left, right,
                                       cv2.BORDER_CONSTANT, value=[0, 0, 0])
        else:
            image = cv2.copyMakeBorder(image, top, bottom, left, right,
                                       cv2.BORDER_CONSTANT, value=0)

        # 填充掩码（使用0填充）
        mask = cv2.copyMakeBorder(mask, top, bottom, left, right,
                                  cv2.BORDER_CONSTANT, value=0)

        # 最终确认尺寸
        assert image.shape[:2] == (target_size, target_size), f"Image size mismatch: {image.shape}"
        assert mask.shape == (target_size, target_size), f"Mask size mismatch: {mask.shape}"

        if self.transform:
            image, mask = self.transform((image, mask))

        return image, mask


# ==================== Training/Validation Functions ====================
def train_one_epoch(train_loader, model, criterion, optimizer, scheduler, scaler, epoch, step, config, metrics_history):
    model.train()
    loss_list = []

    for iter, (images, targets) in enumerate(train_loader):
        step += 1
        optimizer.zero_grad()

        if torch.isnan(images).any() or torch.isinf(images).any():
            continue

        images, targets = images.cuda().float(), targets.cuda().long()

        with autocast(enabled=config.amp):
            output = model(images)
            loss = criterion(output, targets)

        if torch.isnan(loss) or torch.isinf(loss):
            continue

        scaler.scale(loss).backward()
        if config.grad_clip > 0:
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), config.grad_clip)
        scaler.step(optimizer)
        scaler.update()

        loss_list.append(loss.item())
        if iter % config.print_interval == 0 and len(loss_list) >= config.print_interval:
            print(
                f'Epoch {epoch}, Iter {iter}, Loss: {np.mean(loss_list[-config.print_interval:]):.6f}, LR: {optimizer.param_groups[0]["lr"]:.8f}')

    scheduler.step()
    avg_loss = np.mean(loss_list) if loss_list else 0
    metrics_history['train_loss'].append(avg_loss)
    return step, avg_loss


def test(test_loader, model, criterion, epoch, config, metrics_history):
    model.eval()
    preds, gts, loss_list = [], [], []

    with torch.no_grad():
        for images, masks in tqdm(test_loader, desc=f'Test Epoch {epoch}'):
            images, masks = images.cuda().float(), masks.cuda().long()
            masks = torch.clamp(masks, 0, config.num_classes - 1)

            with autocast(enabled=config.amp):
                output = model(images)
                loss = criterion(output, masks)

                if torch.isnan(loss) or torch.isinf(loss):
                    continue

                loss_list.append(loss.item())
                out_prob = torch.softmax(output, dim=1)
                preds.append(out_prob.cpu().numpy())
                gts.append(masks.cpu().numpy())

    avg_loss = np.mean(loss_list) if loss_list else 0
    metrics = calculate_metrics(np.concatenate(preds, axis=0), np.concatenate(gts, axis=0),
                                config.num_classes) if preds else {}

    metrics_history['test_loss'].append(avg_loss)
    for metric_name, metric_value in metrics.items():
        if metric_name not in ['per_class_metrics', 'confusion_matrix']:
            metrics_history.setdefault(f'test_{metric_name}', []).append(metric_value)

    log_info = f'Test epoch: {epoch}, loss: {avg_loss:.6f}'
    for metric_name, metric_value in metrics.items():
        if 'micro' in metric_name:
            log_info += f', {metric_name}: {metric_value:.4f}'
    print(log_info)

    return avg_loss, metrics


# ==================== Metrics Calculation ====================
def calculate_metrics(preds, gts, num_classes=2):
    preds, gts = np.nan_to_num(preds, nan=0.0), np.nan_to_num(gts, nan=0.0)
    y_pred, y_true = np.argmax(preds, axis=1), gts

    # Ensure gts is 2D
    if y_true.ndim == 4:
        y_true = y_true.squeeze(1)

    y_pred_flat, y_true_flat = np.clip(y_pred.flatten(), 0, num_classes - 1), np.clip(y_true.flatten(), 0,
                                                                                      num_classes - 1)

    cm = confusion_matrix(y_true_flat, y_pred_flat, labels=range(num_classes))
    metrics, per_class_metrics = {}, []

    for class_idx in range(num_classes):
        tp, fp, fn = cm[class_idx, class_idx], cm[:, class_idx].sum() - cm[class_idx, class_idx], cm[
            class_idx, :].sum() - cm[class_idx, class_idx]
        tn = cm.sum() - (tp + fp + fn)

        class_metrics = {
            'accuracy': (tp + tn) / (tp + tn + fp + fn) if (tp + tn + fp + fn) > 0 else 0,
            'precision': tp / (tp + fp) if (tp + fp) > 0 else 0,
            'recall': tp / (tp + fn) if (tp + fn) > 0 else 0,
            'f1': 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) > 0 else 0,
            'iou': tp / (tp + fp + fn) if (tp + fp + fn) > 0 else 0,
            'dice': 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) > 0 else 0,
            'balanced_accuracy': (tp / (tp + fn) if (tp + fn) > 0 else 0 + tn / (tn + fp) if (tn + fp) > 0 else 0) / 2
        }
        per_class_metrics.append(class_metrics)

    # Calculate macro average
    for metric_name in ['accuracy', 'precision', 'recall', 'f1', 'iou', 'dice', 'balanced_accuracy']:
        metrics[f'{metric_name}_macro'] = np.mean([m[metric_name] for m in per_class_metrics])

    # Calculate micro average
    total_tp = np.trace(cm)
    total_fp, total_fn = cm.sum(axis=0) - np.diag(cm), cm.sum(axis=1) - np.diag(cm)
    total_tn = cm.sum() - (total_tp + total_fp.sum() + total_fn.sum())

    metrics.update({
        'accuracy_micro': (total_tp + total_tn) / cm.sum() if cm.sum() > 0 else 0,
        'precision_micro': total_tp / (total_tp + total_fp.sum()) if (total_tp + total_fp.sum()) > 0 else 0,
        'recall_micro': total_tp / (total_tp + total_fn.sum()) if (total_tp + total_fn.sum()) > 0 else 0,
        'f1_micro': 2 * total_tp / (2 * total_tp + total_fp.sum() + total_fn.sum()) if (
                                                                                               2 * total_tp + total_fp.sum() + total_fn.sum()) > 0 else 0,
        'iou_micro': total_tp / (total_tp + total_fp.sum() + total_fn.sum()) if (
                                                                                        total_tp + total_fp.sum() + total_fn.sum()) > 0 else 0,
        'dice_micro': 2 * total_tp / (2 * total_tp + total_fp.sum() + total_fn.sum()) if (
                                                                                                 2 * total_tp + total_fp.sum() + total_fn.sum()) > 0 else 0,
        'balanced_accuracy_micro': (total_tp / (total_tp + total_fn.sum()) if (total_tp + total_fn.sum()) > 0 else 0 +
                                                                                                                   total_tn / (
                                                                                                                           total_tn + total_fp.sum()) if (
                                                                                                                                                                 total_tn + total_fp.sum()) > 0 else 0) / 2
    })

    # Calculate AUC-ROC and AP
    auc_rocs, aps = [], []
    for class_idx in range(num_classes):
        y_true_binary = (y_true_flat == class_idx).astype(int)
        y_pred_binary = preds[:, class_idx, :, :].flatten()
        try:
            auc_rocs.append(roc_auc_score(y_true_binary, y_pred_binary) if len(np.unique(y_true_binary)) > 1 else 0.0)
            aps.append(
                average_precision_score(y_true_binary, y_pred_binary) if len(np.unique(y_true_binary)) > 1 else 0.0)
        except:
            auc_rocs.append(0.0)
            aps.append(0.0)

    metrics['auc_roc_micro'], metrics['avg_precision_micro'] = np.mean([m for m in auc_rocs if m > 0]) if any(
        m > 0 for m in auc_rocs) else 0, np.mean([m for m in aps if m > 0]) if any(m > 0 for m in aps) else 0
    metrics['per_class_metrics'], metrics['confusion_matrix'] = per_class_metrics, cm.tolist()

    return metrics


# ==================== Configuration Class ====================
class Config:
    def __init__(self):
        # Model configuration
        self.network = 'efficientvim'
        self.num_classes = 2  # Background and foreground

        # Data paths
        self.data_root = './BUS-UCLM'
        self.image_dir = os.path.join(self.data_root, 'images')
        self.mask_dir = os.path.join(self.data_root, 'masks')

        # Model configuration for MaskUNet
        self.model_config = {
            'num_classes': self.num_classes,
            'input_channels': 1,
            'c_list': [8, 16, 24, 32, 48, 64],
            'bridge': True,
            'gt_ds': True,
        }

        # Training parameters
        self.patch_size = 512
        self.patch_stride = 512
        self.batch_size = 4
        self.epochs = 200    #200
        self.lr = 5e-4
        self.weight_decay = 1e-2
        self.betas = (0.9, 0.999)
        self.eps = 1e-8
        self.amsgrad = False
        self.grad_clip = 1.0

        # Learning rate scheduling
        self.T_max = 50
        self.eta_min = 1e-8
        self.warmup_epochs = 0

        # Noise augmentation
        self.use_noise_aug = True
        self.noise_type = 'gaussian'
        self.noise_level = 0.05
        self.noise_prob = 0.01

        # Other settings
        self.amp = True
        self.seed = 42
        self.gpu_id = '0'
        self.num_workers = 0
        self.print_interval = 20
        self.val_interval = 1
        self.work_dir = 'results'
        self.criterion = MultiClassDiceCE(num_classes=self.num_classes, dice_weight=0.5, ce_weight=0.5)

        # Data augmentation
        self.train_transformer = transforms.Compose([
            myRandomCrop(self.patch_size, self.patch_size),
            myRandomFlipRotation(flip_p=0.5, rotate_p=0.5),
            myAddNoise(noise_type=self.noise_type, noise_level=self.noise_level,
                       prob=self.noise_prob) if self.use_noise_aug else None,
            myToTensor()
        ])
        self.test_transformer = transforms.Compose([myToTensor()])


# ==================== Generate Report ====================
def save_class_metrics_report(metrics_history, config, save_dir, test_metrics):
    """Save optimal metrics report for foreground segmentation without experiment settings"""
    os.makedirs(save_dir, exist_ok=True)

    if 'test_f1_micro' in metrics_history and metrics_history['test_f1_micro']:
        best_epoch_idx = np.argmax(metrics_history['test_f1_micro'])
        best_epoch = metrics_history['epoch'][best_epoch_idx] if 'epoch' in metrics_history and best_epoch_idx < len(
            metrics_history['epoch']) else best_epoch_idx + 1

        with open(os.path.join(save_dir, 'foreground_best_metrics_report.txt'), 'w') as f:
            f.write("=" * 80 + "\nForeground Segmentation - Test Set Detailed Metrics Report\n" + "=" * 80 + "\n\n")

            metric_names = [('accuracy_micro', 'Accuracy'), ('precision_micro', 'Precision'),
                            ('recall_micro', 'Recall'),
                            ('f1_micro', 'F1-Score'), ('iou_micro', 'IoU'), ('dice_micro', 'Dice'),
                            ('balanced_accuracy_micro', 'Balanced Accuracy'), ('auc_roc_micro', 'AUC-ROC'),
                            ('avg_precision_micro', 'Average Precision')]

            f.write("=" * 80 + "\nOverall Metrics (Micro Average):\n" + "=" * 80 + "\n")
            for metric_key, metric_name in metric_names:
                if metric_key in test_metrics:
                    f.write(f"{metric_name:20s}: {test_metrics[metric_key]:.6f}\n")

            if 'per_class_metrics' in test_metrics:
                f.write("\n" + "=" * 80 + "\nDetailed Metrics for Each Class:\n" + "=" * 80 + "\n")
                f.write(f"{'Class':<6} {'Accuracy':<12} {'Precision':<12} {'Recall':<12} ")
                f.write(
                    f"{'F1':<12} {'IoU':<12} {'Dice':<12} {'BalancedAcc':<12} {'AUC-ROC':<12} {'AvgPrecision':<12}\n")
                f.write("-" * 120 + "\n")

                for class_idx, class_metrics in enumerate(test_metrics['per_class_metrics']):
                    class_name = "Background" if class_idx == 0 else "Foreground"
                    f.write(f"{class_name:<6} ")
                    for metric in ['accuracy', 'precision', 'recall', 'f1', 'iou', 'dice', 'balanced_accuracy',
                                   'auc_roc', 'avg_precision']:
                        f.write(f"{class_metrics.get(metric, 0):.6f}     ")
                    f.write("\n")
        print(f"Generated foreground metrics report: {os.path.join(save_dir, 'foreground_best_metrics_report.txt')}")


# ==================== Main Function ====================
def main(config):
    print('#----------Initialization----------#')
    for dir_name in ['checkpoints', 'metrics', 'segmentation_results']:
        os.makedirs(os.path.join(config.work_dir, dir_name), exist_ok=True)

    logger = get_logger('foreground_training', os.path.join(config.work_dir, 'metrics'))

    set_data_seed(config.seed)

    os.environ["CUDA_VISIBLE_DEVICES"] = config.gpu_id
    torch.cuda.empty_cache()

    print('#----------Preparing Dataset----------#')
    try:
        train_dataset = ForegroundDataset(
            config.image_dir,
            config.mask_dir,
            mode='train',
            transform=config.train_transformer
        )
        test_dataset = ForegroundDataset(
            config.image_dir,
            config.mask_dir,
            mode='test',
            transform=config.test_transformer
        )
    except Exception as e:
        print(f"Failed to create dataset: {e}")
        import traceback
        traceback.print_exc()
        return

    train_loader = DataLoader(train_dataset, batch_size=config.batch_size, shuffle=True, pin_memory=True,
                              num_workers=config.num_workers, drop_last=True)
    test_loader = DataLoader(test_dataset, batch_size=1, shuffle=False, pin_memory=True, num_workers=config.num_workers,
                             drop_last=True)

    print(f'Training set: {len(train_dataset)} samples, Test set: {len(test_dataset)} samples')
    print(f'Number of classes: {config.num_classes}, Input channels: {config.model_config["input_channels"]}')

    print('#----------Preparing Model----------#')
    if config.network == 'egeunet':
        model = EGEUNet(**config.model_config)
    elif config.network == 'swinunet':
        model = SwinTransformerSys(img_size=config.patch_size, patch_size=4, window_size=7,
                                   in_chans=config.model_config['input_channels'],
                                   num_classes=config.model_config['num_classes'])
    elif config.network == 'maskunet':
        model = MaskUNet(num_classes=config.model_config['num_classes'],
                         input_channels=config.model_config['input_channels'])
    elif config.network == 'efficientvim':
        model = EfficientViMSeg(
            variant=config.model_config.get('variant', 'M4'),
            num_classes=config.model_config['num_classes'],
            in_chans=config.model_config.get('input_channels', 3)
        )
    else:
        raise ValueError(f"Unsupported network: {config.network}")

    print(f"Total parameters: {sum(p.numel() for p in model.parameters()):,}")
    model = model.cuda()

    print('#----------Preparing Optimizer----------#')
    optimizer = torch.optim.AdamW(model.parameters(), lr=config.lr, betas=config.betas, eps=config.eps,
                                  weight_decay=config.weight_decay)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=config.epochs, eta_min=1e-8)
    criterion, scaler = config.criterion, GradScaler(enabled=config.amp)

    print('#----------Starting Training----------#')
    metrics_history = {'train_loss': [], 'test_loss': [], 'epoch': []}
    min_loss, best_epoch, step = float('inf'), 1, 0

    for epoch in range(1, config.epochs + 1):
        print(f'\nEpoch {epoch}/{config.epochs}, LR: {optimizer.param_groups[0]["lr"]:.8f}')
        step, train_loss = train_one_epoch(train_loader, model, criterion, optimizer, scheduler, scaler, epoch, step,
                                           config, metrics_history)

        if epoch % config.val_interval == 0 or epoch == config.epochs:
            test_loss, test_metrics = test(test_loader, model, criterion, epoch, config, metrics_history)

            if not np.isnan(test_loss) and test_loss < min_loss:
                min_loss, best_epoch = test_loss, epoch
                torch.save(model.state_dict(), os.path.join(config.work_dir, 'checkpoints', 'best_foreground_model.pth'))
                print(f'New best model at epoch {epoch}, test_loss: {test_loss:.6f}')

            metrics_history['epoch'].append(epoch)

            if epoch % 5 == 0 or epoch == config.epochs:
                plot_metrics(metrics_history, os.path.join(config.work_dir, 'metrics'))
                save_metrics_to_csv(metrics_history, os.path.join(config.work_dir, 'metrics'))

        if epoch == config.epochs:
            torch.save({
                'epoch': epoch,
                'model_state_dict': model.state_dict(),
                'optimizer_state_dict': optimizer.state_dict(),
                'scheduler_state_dict': scheduler.state_dict(),
                'scaler_state_dict': scaler.state_dict(),
                'min_loss': min_loss,
                'best_epoch': best_epoch,
                'metrics_history': metrics_history
            }, os.path.join(config.work_dir, 'checkpoints', f'foreground_checkpoint_epoch_{epoch}.pth'))

    print('#----------Training Completed----------#')
    plot_metrics(metrics_history, os.path.join(config.work_dir, 'metrics'))
    save_metrics_to_csv(metrics_history, os.path.join(config.work_dir, 'metrics'))

    print('#----------Testing Best Model----------#')
    best_model_path = os.path.join(config.work_dir, 'checkpoints', 'best_foreground_model.pth')
    if os.path.exists(best_model_path):
        model.load_state_dict(torch.load(best_model_path))
        test_loss, test_metrics = test(test_loader, model, criterion, best_epoch, config, metrics_history)

        # Generate segmentation result images
        save_segmentation_results(model, test_loader, config,
                                  os.path.join(config.work_dir, 'segmentation_results'))

        test_metrics['loss'] = test_loss
        save_class_metrics_report(metrics_history, config,
                                  os.path.join(config.work_dir, 'metrics'), test_metrics)

        print('\n' + '=' * 50 + '\nFinal Test Results:\n' + '=' * 50)
        for metric_name, metric_value in test_metrics.items():
            if metric_name not in ['per_class_metrics', 'confusion_matrix']:
                print(f'{metric_name:25s}: {metric_value:.6f}')
        print('=' * 50)

        print(f'\nForeground segmentation training completed! Results saved to: {config.work_dir}')


if __name__ == '__main__':
    config = Config()
    main(config)
    