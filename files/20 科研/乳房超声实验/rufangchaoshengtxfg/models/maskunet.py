import torch
import torch.nn as nn
import torch.nn.functional as F
from einops import rearrange
from timm.models.layers import trunc_normal_
import math


class LayerNorm(nn.Module):
    r""" From ConvNeXt (https://arxiv.org/pdf/2201.03545.pdf)
    """

    def __init__(self, normalized_shape, eps=1e-6, data_format="channels_last"):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(normalized_shape))
        self.bias = nn.Parameter(torch.zeros(normalized_shape))
        self.eps = eps
        self.data_format = data_format
        if self.data_format not in ["channels_last", "channels_first"]:
            raise NotImplementedError
        self.normalized_shape = (normalized_shape,)

    def forward(self, x):
        if self.data_format == "channels_last":
            return F.layer_norm(x, self.normalized_shape, self.weight, self.bias, self.eps)
        elif self.data_format == "channels_first":
            u = x.mean(1, keepdim=True)
            s = (x - u).pow(2).mean(1, keepdim=True)
            x = (x - u) / torch.sqrt(s + self.eps)
            x = self.weight[:, None, None] * x + self.bias[:, None, None]
            return x


class Mask2FormerAttention(nn.Module):
    """Self-attention module"""

    def __init__(self, channels):  # 移除size参数
        super(Mask2FormerAttention, self).__init__()
        self.channels = channels
        self.query = nn.Linear(channels, channels)
        self.key = nn.Linear(channels, channels)
        self.value = nn.Linear(channels, channels)
        self.norm = nn.LayerNorm(channels)

    def forward(self, x):
        batch_size, channels, height, width = x.size()
        if channels != self.channels:
            raise ValueError("Input channel size does not match.")

        # 将特征图转换为序列
        x_seq = x.flatten(2).permute(0, 2, 1)  # [B, H*W, C]
        seq_length = height * width

        Q = self.query(x_seq)
        K = self.key(x_seq)
        V = self.value(x_seq)

        # 计算注意力分数
        scores = torch.matmul(Q, K.transpose(-2, -1))
        scores = scores / (self.channels ** 0.5)

        # 生成随机mask
        binary_mask = torch.randint(0, 2, (batch_size, height, width), device=x.device)
        binary_mask = binary_mask.reshape(batch_size, -1)  # [B, H*W]
        processed_mask = torch.where(
            binary_mask > 0.5,
            torch.tensor(0.0, device=x.device),
            torch.tensor(-float('inf'), device=x.device)
        )
        mask = processed_mask.unsqueeze(1)  # [B, 1, H*W]
        mask = mask.expand(batch_size, seq_length, seq_length)  # [B, H*W, H*W]

        scores = scores + mask
        attention_weights = torch.softmax(scores, dim=-1)
        attention_output = torch.matmul(attention_weights, V)  # [B, H*W, C]

        # 残差连接和归一化
        attention_output = attention_output + x_seq
        attention_output = self.norm(attention_output)  # [B, H*W, C]

        # 重塑回原始形状
        attention_output = attention_output.permute(0, 2, 1)  # [B, C, H*W]
        attention_output = attention_output.reshape(batch_size, channels, height, width)

        return attention_output


class ConvBlock(nn.Module):
    def __init__(self, in_channels, out_channels, mid_channels=None, residual=False):
        super(ConvBlock, self).__init__()
        self.residual = residual
        if mid_channels is None:
            mid_channels = out_channels
        self.conv_block = nn.Sequential(
            nn.Conv2d(in_channels, mid_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(mid_channels),
            nn.GELU(),
            nn.Conv2d(mid_channels, out_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_channels)
        )

    def forward(self, x):
        # MPS dropout/upsample kernels may hand BatchNorm a non-contiguous
        # view; normalize the layout at the block boundary for safe backward.
        x = x.contiguous()
        if self.residual:
            return nn.functional.gelu(x + self.conv_block(x))
        else:
            return self.conv_block(x)


class DownSample(nn.Module):
    def __init__(self, in_channels, out_channels, emb_dim=256):
        super(DownSample, self).__init__()
        self.maxpool_conv = nn.Sequential(
            nn.MaxPool2d(2),
            ConvBlock(in_channels, in_channels, residual=True),
            ConvBlock(in_channels, out_channels),
            nn.BatchNorm2d(out_channels)
        )
        self.emb_layer = nn.Sequential(
            nn.SiLU(),
            nn.Linear(emb_dim, out_channels)
        )

    def forward(self, x):
        x = self.maxpool_conv(x)
        return x


class UpSample(nn.Module):
    def __init__(self, in_channels, skip_channels, out_channels, emb_dim=256):
        super(UpSample, self).__init__()
        self.upsample = nn.Upsample(scale_factor=2, mode="bilinear", align_corners=True)

        # 先对输入进行上采样，然后通过1x1卷积调整通道数
        self.upsample_conv = nn.Sequential(
            nn.Conv2d(in_channels, out_channels, kernel_size=1),
            nn.BatchNorm2d(out_channels),
            nn.GELU()
        )

        # 对skip connection进行1x1卷积调整通道数
        self.skip_conv = nn.Conv2d(skip_channels, out_channels, kernel_size=1)

        # 合并后的卷积块
        self.conv = nn.Sequential(
            ConvBlock(out_channels * 2, out_channels * 2, residual=True),
            ConvBlock(out_channels * 2, out_channels),
            nn.BatchNorm2d(out_channels)
        )
        self.emb_layer = nn.Sequential(
            nn.SiLU(),
            nn.Linear(emb_dim, out_channels)
        )

    def forward(self, x, skip_x):
        x = self.upsample(x)
        # Apple MPS can return a non-contiguous tensor from bilinear upsampling;
        # BatchNorm's backward path otherwise attempts an invalid view.
        x = x.contiguous()
        x = self.upsample_conv(x)

        # 调整skip_x的通道数
        skip_x = self.skip_conv(skip_x)

        # 确保空间尺寸一致
        if skip_x.shape[2:] != x.shape[2:]:
            skip_x = F.interpolate(skip_x, size=x.shape[2:], mode='bilinear', align_corners=True)
        skip_x = skip_x.contiguous()

        x = torch.cat([skip_x, x], dim=1)
        x = self.conv(x)
        return x


class MaskUNet(nn.Module):
    def __init__(self, num_classes=1, input_channels=6, c_list=[8, 16, 24, 32, 48, 64]):
        super(MaskUNet, self).__init__()
        self.num_classes = num_classes
        self.input_channels = input_channels

        # 使用c_list定义通道数
        c_in = c_list[0]  # 8
        c1 = c_list[1]  # 16
        c2 = c_list[2]  # 24
        c3 = c_list[3]  # 32
        c4 = c_list[4]  # 48
        c5 = c_list[5]  # 64

        # Encoder
        self.initial_conv = ConvBlock(input_channels, c_in)
        self.down1 = DownSample(c_in, c1)
        self.attention1 = Mask2FormerAttention(c1)  # 只保留通道数参数
        self.down2 = DownSample(c1, c2)
        self.attention2 = Mask2FormerAttention(c2)  # 移除第二个参数
        self.down3 = DownSample(c2, c3)
        self.attention3 = Mask2FormerAttention(c3)  # 移除第二个参数

        # Bottleneck
        self.bottleneck1 = ConvBlock(c3, c4)  # 输入c3=32, 输出c4=48
        self.bottleneck2 = ConvBlock(c4, c5)  # 输入c4=48, 输出c5=64
        self.bottleneck3 = ConvBlock(c5, c4)  # 输入c5=64, 输出c4=48
        self.dropout = nn.Dropout(0.3)

        # Decoder
        # up1: 输入通道数为bottleneck输出c4=48, skip connection通道数为c2=24, 输出通道数为c2=24
        self.up1 = UpSample(c4, c2, c2)  # 输入: 48, skip: 24, 输出: 24
        self.attention4 = Mask2FormerAttention(c2)  # 移除第二个参数

        # up2: 输入通道数为c2=24, skip connection通道数为c1=16, 输出通道数为c1=16
        self.up2 = UpSample(c2, c1, c1)  # 输入: 24, skip: 16, 输出: 16
        self.attention5 = Mask2FormerAttention(c1)  # 移除第二个参数

        # up3: 输入通道数为c1=16, skip connection通道数为c_in=8, 输出通道数为c_in=8
        self.up3 = UpSample(c1, c_in, c_in)  # 输入: 16, skip: 8, 输出: 8
        self.attention6 = Mask2FormerAttention(c_in)  # 移除第二个参数

        # Final layers
        self.final_conv = nn.Conv2d(c_in, num_classes, kernel_size=1)

        self.apply(self._init_weights)

    def _init_weights(self, m):
        if isinstance(m, nn.Linear):
            trunc_normal_(m.weight, std=.02)
            if isinstance(m, nn.Linear) and m.bias is not None:
                nn.init.constant_(m.bias, 0)
        elif isinstance(m, nn.Conv2d):
            fan_out = m.kernel_size[0] * m.kernel_size[1] * m.out_channels
            fan_out //= m.groups
            m.weight.data.normal_(0, math.sqrt(2.0 / fan_out))
            if m.bias is not None:
                m.bias.data.zero_()

    def forward(self, x):

        # Encoder
        x1 = self.initial_conv(x)  # c_in=8, H, W

        x2 = self.down1(x1)  # c1=16, H/2, W/2
        x2 = self.attention1(x2)

        x3 = self.down2(x2)  # c2=24, H/4, W/4
        x3 = self.attention2(x3)

        x4 = self.down3(x3)  # c3=32, H/8, W/8
        x4 = self.attention3(x4)

        # Bottleneck
        x4 = self.bottleneck1(x4)  # c4=48, H/8, W/8
        x4 = self.bottleneck2(x4)  # c5=64, H/8, W/8
        x4 = self.bottleneck3(x4)  # c4=48, H/8, W/8
        x4 = self.dropout(x4)

        # Decoder
        x = self.up1(x4, x3)  # 输入: x4(c4=48), x3(c2=24) -> 输出: c2=24, H/4, W/4
        x = self.attention4(x)

        x = self.up2(x, x2)  # 输入: x(c2=24), x2(c1=16) -> 输出: c1=16, H/2, W/2
        x = self.attention5(x)

        x = self.up3(x, x1)  # 输入: x(c1=16), x1(c_in=8) -> 输出: c_in=8, H, W
        x = self.attention6(x)

        # Final output
        out = self.final_conv(x)  # num_classes, H, W

        return out
