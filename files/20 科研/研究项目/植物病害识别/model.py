import torch
import torch.nn as nn
from torchvision import models

# ===== CBAM 模块定义 =====

class ChannelAttention(nn.Module):
    """通道注意力：告诉网络哪些特征通道更重要"""
    def __init__(self, in_planes, ratio=16):
        super(ChannelAttention, self).__init__()
        self.avg_pool = nn.AdaptiveAvgPool2d(1)
        self.max_pool = nn.AdaptiveMaxPool2d(1)
        self.fc = nn.Sequential(
            nn.Conv2d(in_planes, in_planes // ratio, 1, bias=False),
            nn.ReLU(),
            nn.Conv2d(in_planes // ratio, in_planes, 1, bias=False)
        )
        self.sigmoid = nn.Sigmoid()

    def forward(self, x):
        avg_out = self.fc(self.avg_pool(x))
        max_out = self.fc(self.max_pool(x))
        return self.sigmoid(avg_out + max_out)


class SpatialAttention(nn.Module):
    """空间注意力：告诉网络图片哪些位置更重要"""
    def __init__(self, kernel_size=7):
        super(SpatialAttention, self).__init__()
        self.conv = nn.Conv2d(2, 1, kernel_size, 
                              padding=kernel_size//2, bias=False)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x):
        avg_out = torch.mean(x, dim=1, keepdim=True)
        max_out, _ = torch.max(x, dim=1, keepdim=True)
        x = torch.cat([avg_out, max_out], dim=1)
        return self.sigmoid(self.conv(x))


class CBAM(nn.Module):
    """CBAM = 通道注意力 + 空间注意力"""
    def __init__(self, in_planes):
        super(CBAM, self).__init__()
        self.ca = ChannelAttention(in_planes)
        self.sa = SpatialAttention()

    def forward(self, x):
        x = x * self.ca(x)  # 先做通道注意力
        x = x * self.sa(x)  # 再做空间注意力
        return x


# ===== 带 CBAM 的 ResNet18 =====

def get_model(num_classes=38):
    model = models.resnet18(pretrained=True)
    
    # 在 ResNet 的第3、4层后插入 CBAM
    model.layer3 = nn.Sequential(
        model.layer3,
        CBAM(256)
    )
    model.layer4 = nn.Sequential(
        model.layer4,
        CBAM(512)
    )
    
    # 换成38分类输出
    in_features = model.fc.in_features
    model.fc = nn.Linear(in_features, num_classes)
    
    return model