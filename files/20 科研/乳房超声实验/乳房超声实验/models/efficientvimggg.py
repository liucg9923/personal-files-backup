import torch
import torch.nn as nn
import torch.nn.functional as F
from timm.models.layers import SqueezeExcite
from timm.models.vision_transformer import trunc_normal_

# ------------------------------------------------------------
#  Layer Normalization (2D & 1D)
# ------------------------------------------------------------
class LayerNorm2D(nn.Module):
    def __init__(self, num_channels, eps=1e-5, affine=True):
        super().__init__()
        self.num_channels = num_channels
        self.eps = eps
        self.affine = affine
        if self.affine:
            self.weight = nn.Parameter(torch.ones(1, num_channels, 1, 1))
            self.bias = nn.Parameter(torch.zeros(1, num_channels, 1, 1))
        else:
            self.register_parameter('weight', None)
            self.register_parameter('bias', None)

    def forward(self, x):
        mean = x.mean(dim=1, keepdim=True)
        var = x.var(dim=1, keepdim=True, unbiased=False)
        x_norm = (x - mean) / torch.sqrt(var + self.eps)
        if self.affine:
            x_norm = x_norm * self.weight + self.bias
        return x_norm


class LayerNorm1D(nn.Module):
    def __init__(self, num_channels, eps=1e-5, affine=True):
        super().__init__()
        self.num_channels = num_channels
        self.eps = eps
        self.affine = affine
        if self.affine:
            self.weight = nn.Parameter(torch.ones(1, num_channels, 1))
            self.bias = nn.Parameter(torch.zeros(1, num_channels, 1))
        else:
            self.register_parameter('weight', None)
            self.register_parameter('bias', None)

    def forward(self, x):
        mean = x.mean(dim=1, keepdim=True)
        var = x.var(dim=1, keepdim=True, unbiased=False)
        x_norm = (x - mean) / torch.sqrt(var + self.eps)
        if self.affine:
            x_norm = x_norm * self.weight + self.bias
        return x_norm


# ------------------------------------------------------------
#  ConvLayer (2D & 1D)
# ------------------------------------------------------------
class ConvLayer2D(nn.Module):
    def __init__(self, in_dim, out_dim, kernel_size=3, stride=1, padding=0,
                 dilation=1, groups=1, norm=nn.BatchNorm2d, act_layer=nn.ReLU,
                 bn_weight_init=1):
        super().__init__()
        self.conv = nn.Conv2d(in_dim, out_dim, kernel_size, stride, padding,
                              dilation, groups=groups, bias=False)
        self.norm = norm(out_dim) if norm else None
        self.act = act_layer() if act_layer else None
        if self.norm:
            nn.init.constant_(self.norm.weight, bn_weight_init)
            nn.init.constant_(self.norm.bias, 0)

    def forward(self, x):
        x = self.conv(x)
        if self.norm:
            x = self.norm(x)
        if self.act:
            x = self.act(x)
        return x


class ConvLayer1D(nn.Module):
    def __init__(self, in_dim, out_dim, kernel_size=3, stride=1, padding=0,
                 dilation=1, groups=1, norm=nn.BatchNorm1d, act_layer=nn.ReLU,
                 bn_weight_init=1):
        super().__init__()
        self.conv = nn.Conv1d(in_dim, out_dim, kernel_size, stride, padding,
                              dilation, groups=groups, bias=False)
        self.norm = norm(out_dim) if norm else None
        self.act = act_layer() if act_layer else None
        if self.norm:
            nn.init.constant_(self.norm.weight, bn_weight_init)
            nn.init.constant_(self.norm.bias, 0)

    def forward(self, x):
        x = self.conv(x)
        if self.norm:
            x = self.norm(x)
        if self.act:
            x = self.act(x)
        return x


# ------------------------------------------------------------
#  FFN (Feed Forward Network)
# ------------------------------------------------------------
class FFN(nn.Module):
    def __init__(self, in_dim, dim):
        super().__init__()
        self.fc1 = ConvLayer2D(in_dim, dim, 1)
        self.fc2 = ConvLayer2D(dim, in_dim, 1, act_layer=None, bn_weight_init=0)

    def forward(self, x):
        return self.fc2(self.fc1(x))


# ------------------------------------------------------------
#  PolyKernelConv
# ------------------------------------------------------------
class PolyKernelConv(nn.Module):
    def __init__(self, dim, kernels=(3, 5, 7), act_layer=nn.GELU):
        super().__init__()
        self.branches = nn.ModuleList([
            nn.Conv2d(dim, dim, k, padding=k // 2, groups=dim, bias=False)
            for k in kernels
        ])
        self.fuse = ConvLayer2D(dim, dim, 1, act_layer=act_layer, bn_weight_init=0)

    def forward(self, x):
        # 多分支大核并行，1x1 融合
        out = sum(branch(x) for branch in self.branches)
        return self.fuse(out)


# ------------------------------------------------------------
#  LSKAttention
# ------------------------------------------------------------
class LSKAttention(nn.Module):
    def __init__(self, dim, kernels=(9, 13)):
        super().__init__()
        k1, k2 = kernels
        self.dw1 = nn.Conv2d(dim, dim, kernel_size=k1, padding=k1//2,
                             groups=dim, bias=False)
        self.dw2 = nn.Conv2d(dim, dim, kernel_size=k2, padding=k2//2,
                             groups=dim, bias=False)
        self.project = nn.Conv2d(dim, dim, 1, bias=False)
        # spatial attention: from the serial output
        self.spatial_conv = nn.Conv2d(dim, 1, 3, padding=1, bias=False)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x):
        u = x  # reserve for residual
        # serial large kernels
        x1 = self.dw1(x)
        x2 = self.dw2(x1)
        # spatial selection mask
        attn = self.sigmoid(self.spatial_conv(x2))
        out = self.project(x1 * attn)
        return out + u


# ------------------------------------------------------------
#  Stem (patch embedding)
# ------------------------------------------------------------
class Stem(nn.Module):
    def __init__(self, in_dim=3, dim=96):
        super().__init__()
        self.conv = nn.Sequential(
            ConvLayer2D(in_dim, dim // 8, 3, stride=2, padding=1),
            ConvLayer2D(dim // 8, dim // 4, 3, stride=2, padding=1),
            ConvLayer2D(dim // 4, dim // 2, 3, stride=2, padding=1),
            ConvLayer2D(dim // 2, dim, 3, stride=2, padding=1, act_layer=None)
        )

    def forward(self, x):
        return self.conv(x)


# ------------------------------------------------------------
#  Patch Merging (downsampling between stages)
# ------------------------------------------------------------
class PatchMerging(nn.Module):
    def __init__(self, in_dim, out_dim, ratio=4.0):
        super().__init__()
        hidden_dim = int(out_dim * ratio)
        self.conv = nn.Sequential(
            ConvLayer2D(in_dim, hidden_dim, kernel_size=1),
            ConvLayer2D(hidden_dim, hidden_dim, kernel_size=3, stride=2,
                        padding=1, groups=hidden_dim),
            SqueezeExcite(hidden_dim, .25),
            ConvLayer2D(hidden_dim, out_dim, kernel_size=1, act_layer=None)
        )
        self.dwconv1 = ConvLayer2D(in_dim, in_dim, 3, padding=1, groups=in_dim,
                                   act_layer=None)
        self.dwconv2 = ConvLayer2D(out_dim, out_dim, 3, padding=1, groups=out_dim,
                                   act_layer=None)

    def forward(self, x):
        x = x + self.dwconv1(x)
        x = self.conv(x)
        x = x + self.dwconv2(x)
        return x


# ============================================================
#  Windowed Scan Enhance
# ============================================================
class WindowedScanEnhance(nn.Module):

    def __init__(self, dim, window_size=7, act_layer=nn.GELU):
        super().__init__()
        self.window_size = window_size
        self.local_dw = ConvLayer2D(
            dim, dim, kernel_size=3, padding=1, groups=dim,
            act_layer=act_layer, bn_weight_init=0
        )

    def forward(self, x, H, W):
        ws = self.window_size
        ws = min(ws, H, W)
        if ws <= 1:
            return self.local_dw(x) + x

        pad_h = (ws - H % ws) % ws
        pad_w = (ws - W % ws) % ws
        if pad_h or pad_w:
            x_pad = F.pad(x, (0, pad_w, 0, pad_h), mode='reflect')
        else:
            x_pad = x
        B, C, Hp, Wp = x_pad.shape
        nH, nW = Hp // ws, Wp // ws

        xw = x_pad.view(B, C, nH, ws, nW, ws)
        xw = xw.permute(0, 2, 4, 3, 5, 1).contiguous()
        xw = xw.view(B * nH * nW, C, ws, ws)

        xw = self.local_dw(xw)

        xw = xw.view(B, nH, nW, ws, ws, C)
        xw = xw.permute(0, 5, 1, 3, 2, 4).contiguous()
        xw = xw.view(B, C, Hp, Wp)

        if xw.shape[2] != Hp or xw.shape[3] != Wp:
            raise RuntimeError(
                f"WindowedScanEnhance: restore shape mismatch, "
                f"view got ({B},{C},{Hp},{Wp}) but tensor is {xw.shape}"
            )

        if pad_h or pad_w:
            xw = xw[:, :, :H, :W]
        return xw + x


# ------------------------------------------------------------
#  HSMSSD (Hybrid State Space Dual)
# ------------------------------------------------------------
class HSMSSD(nn.Module):
    def __init__(self, d_model, ssd_expand=1, A_init_range=(1, 16), state_dim=64,
                 win_size=7):
        super().__init__()
        self.ssd_expand = ssd_expand
        self.d_inner = int(self.ssd_expand * d_model)
        self.state_dim = state_dim

        self.BCdt_proj = ConvLayer1D(d_model, 3*state_dim, 1,
                                     norm=None, act_layer=None)
        conv_dim = self.state_dim * 3
        self.dw = ConvLayer2D(conv_dim, conv_dim, 3, 1, 1, groups=conv_dim,
                              norm=None, act_layer=None, bn_weight_init=0)

        self.win_enhance = WindowedScanEnhance(conv_dim, window_size=win_size)

        self.hz_proj = ConvLayer1D(d_model, 2*self.d_inner, 1,
                                   norm=None, act_layer=None)
        self.out_proj = ConvLayer1D(self.d_inner, d_model, 1, norm=None,
                                    act_layer=None, bn_weight_init=0)

        A = torch.empty(self.state_dim, dtype=torch.float32).uniform_(*A_init_range)
        self.A = nn.Parameter(A)
        self.act = nn.SiLU()
        self.D = nn.Parameter(torch.ones(1))
        self.D._no_weight_decay = True

    def forward(self, x, H, W):
        B, _, L = x.shape
        bc = self.BCdt_proj(x).view(B, -1, H, W)
        bc = self.dw(bc)
        bc = self.win_enhance(bc, H, W)
        BCdt = bc.flatten(2)

        B_mat, C, dt = torch.split(
            BCdt, [self.state_dim, self.state_dim, self.state_dim], dim=1
        )
        A = (dt + self.A.view(1, -1, 1)).softmax(-1)
        AB = A * B_mat
        h = x @ AB.transpose(-2, -1)
        h, z = torch.split(self.hz_proj(h),
                           [self.d_inner, self.d_inner], dim=1)
        h = self.out_proj(h * self.act(z) + h * self.D)
        y = h @ C
        y = y.view(B, -1, H, W).contiguous()
        return y, h


# ------------------------------------------------------------
#  EfficientViM Block  (inserted PolyKernelConv + LSKAttention)
# ------------------------------------------------------------
class EfficientViMBlock(nn.Module):
    def __init__(self, dim, mlp_ratio=4., ssd_expand=1, state_dim=64,
                 win_size=7):
        super().__init__()
        self.dim = dim
        self.mlp_ratio = mlp_ratio
        self.mixer = HSMSSD(d_model=dim, ssd_expand=ssd_expand,
                            state_dim=state_dim, win_size=win_size)
        self.norm = LayerNorm1D(dim)
        self.dwconv1 = ConvLayer2D(dim, dim, 3, padding=1, groups=dim,
                                   bn_weight_init=0, act_layer=None)
        self.dwconv2 = ConvLayer2D(dim, dim, 3, padding=1, groups=dim,
                                   bn_weight_init=0, act_layer=None)
        # [New] PolyKernelConv (PKINet, CVPR 2024, arXiv:2403.19681)
        self.pk_conv = PolyKernelConv(dim, kernels=(3, 5, 7), act_layer=nn.GELU)
        # [New] LSKAttention
        self.lsk_attn = LSKAttention(dim, kernels=(9, 13))
        self.ffn = FFN(in_dim=dim, dim=int(dim * mlp_ratio))
        # alpha: [dw1, mixer, dw2, pk, lsk] → 5 元
        self.alpha = nn.Parameter(1e-4 * torch.ones(5, dim), requires_grad=True)

    def forward(self, x):
        alpha = torch.sigmoid(self.alpha).view(5, -1, 1, 1)
        x = (1 - alpha[0]) * x + alpha[0] * self.dwconv1(x)
        x_prev = x
        H, W = x.shape[2:]
        x, h = self.mixer(self.norm(x.flatten(2)), H, W)
        x = (1 - alpha[1]) * x_prev + alpha[1] * x
        x = (1 - alpha[2]) * x + alpha[2] * self.dwconv2(x)
        # 多分支大核增强
        x = x + self.pk_conv(x)
        # 大核空间选择注意力
        x = (1 - alpha[3]) * x + alpha[3] * self.lsk_attn(x)
        x = (1 - alpha[4]) * x + alpha[4] * self.ffn(x)
        return x, h


# ------------------------------------------------------------
#  EfficientViM Stage
# ------------------------------------------------------------
class EfficientViMStage(nn.Module):
    def __init__(self, in_dim, out_dim, depth, mlp_ratio=4., downsample=None,
                 ssd_expand=1, state_dim=64, win_size=7):
        super().__init__()
        self.depth = depth
        self.blocks = nn.ModuleList([
            EfficientViMBlock(dim=in_dim, mlp_ratio=mlp_ratio,
                              ssd_expand=ssd_expand, state_dim=state_dim,
                              win_size=win_size)
            for _ in range(depth)
        ])
        self.downsample = downsample(in_dim=in_dim, out_dim=out_dim) if downsample else None

    def forward(self, x):
        for blk in self.blocks:
            x, h = blk(x)
        x_out = x
        if self.downsample is not None:
            x = self.downsample(x)
        return x, x_out, h


# ------------------------------------------------------------
#  EfficientViM Backbone
# ------------------------------------------------------------
class EfficientViM(nn.Module):
    def __init__(self, in_dim=3, embed_dim=[128, 256, 512], depths=[2, 2, 2],
                 mlp_ratio=4., ssd_expand=1, state_dim=[49, 25, 9],
                 win_sizes=None):
        super().__init__()
        self.num_layers = len(depths)
        self.patch_embed = Stem(in_dim=in_dim, dim=embed_dim[0])

        if win_sizes is None:
            win_sizes = [7] * len(depths)
        assert len(win_sizes) == len(depths)

        self.stages = nn.ModuleList()
        for i in range(self.num_layers):
            stage = EfficientViMStage(
                in_dim=embed_dim[i],
                out_dim=embed_dim[i+1] if i < self.num_layers-1 else None,
                depth=depths[i],
                mlp_ratio=mlp_ratio,
                downsample=PatchMerging if i < self.num_layers-1 else None,
                ssd_expand=ssd_expand,
                state_dim=state_dim[i],
                win_size=win_sizes[i],
            )
            self.stages.append(stage)

        self.apply(self._init_weights)

    def _init_weights(self, m):
        if isinstance(m, nn.Linear):
            trunc_normal_(m.weight, std=.02)
            if m.bias is not None:
                nn.init.constant_(m.bias, 0)
        elif isinstance(m, (LayerNorm2D, LayerNorm1D,
                            nn.BatchNorm2d, nn.BatchNorm1d)):
            nn.init.constant_(m.bias, 0)
            nn.init.constant_(m.weight, 1.0)

    def forward(self, x):
        x = self.patch_embed(x)
        outs = []
        for stage in self.stages:
            x, x_out, h = stage(x)
            outs.append(x_out)
        return tuple(outs)


# ------------------------------------------------------------
#  UPerHead (decoder)
# ------------------------------------------------------------
class UPerHead(nn.Module):
    def __init__(self, in_channels, out_channels, num_classes):
        super().__init__()
        self.in_channels = in_channels
        self.out_channels = out_channels

        self.ppm = nn.ModuleList([
            nn.Sequential(
                nn.AdaptiveAvgPool2d(pool_size),
                nn.Conv2d(in_channels[-1], out_channels, 1),
                nn.BatchNorm2d(out_channels),
                nn.ReLU(inplace=True)
            ) for pool_size in (1, 2, 3, 6)
        ])

        self.fpn_1x1 = nn.ModuleList([
            nn.Conv2d(c, out_channels, 1) for c in in_channels[:-1]
        ])
        self.fpn_3x3 = nn.ModuleList([
            nn.Conv2d(out_channels, out_channels, 3, padding=1)
            for _ in range(len(in_channels)-1)
        ])

        self.fpn_fuse = nn.Conv2d(len(self.ppm) * out_channels,
                                  out_channels, 3, padding=1)
        self.cls_seg = nn.Conv2d(out_channels, num_classes, 1)

    def forward(self, feats):
        c1, c2, c3 = feats
        ppm_outs = [
            F.interpolate(m(c3), size=c3.shape[2:],
                          mode='bilinear', align_corners=False)
            for m in self.ppm
        ]
        ppm_out = torch.cat(ppm_outs, dim=1)
        ppm_out = self.fpn_fuse(ppm_out)

        p3 = ppm_out
        p2 = self.fpn_1x1[1](c2) + F.interpolate(
            p3, size=c2.shape[2:], mode='bilinear', align_corners=False
        )
        p2 = self.fpn_3x3[1](p2)
        p1 = self.fpn_1x1[0](c1) + F.interpolate(
            p2, size=c1.shape[2:], mode='bilinear', align_corners=False
        )
        p1 = self.fpn_3x3[0](p1)

        out = F.interpolate(p1, scale_factor=4,
                            mode='bilinear', align_corners=False)
        out = self.cls_seg(out)
        return out


# ------------------------------------------------------------
#  EfficientViMSeg
# ------------------------------------------------------------
class EfficientViMSeg(nn.Module):
    VARIANTS = {
        'M1': dict(embed_dim=[128, 192, 320], depths=[2, 2, 2],
                   state_dim=[49, 25, 9], win_sizes=[7, 7, 5]),
        'M2': dict(embed_dim=[128, 256, 512], depths=[2, 2, 2],
                   state_dim=[49, 25, 9], win_sizes=[7, 7, 5]),
        'M3': dict(embed_dim=[224, 320, 512], depths=[2, 2, 2],
                   state_dim=[49, 25, 9], win_sizes=[7, 7, 5]),
        'M4': dict(embed_dim=[224, 320, 512], depths=[3, 4, 2],
                   state_dim=[64, 32, 16], win_sizes=[7, 7, 5]),
    }

    def __init__(self, variant='M2', num_classes=150, in_chans=3):
        super().__init__()
        cfg = self.VARIANTS[variant]
        self.backbone = EfficientViM(
            in_dim=in_chans,
            embed_dim=cfg['embed_dim'],
            depths=cfg['depths'],
            mlp_ratio=4.,
            ssd_expand=1.,
            state_dim=cfg['state_dim'],
            win_sizes=cfg.get('win_sizes', [7, 7, 5]),
        )
        self.decode_head = UPerHead(
            in_channels=cfg['embed_dim'],
            out_channels=256,
            num_classes=num_classes
        )

    def forward(self, x):
        feats = self.backbone(x)
        out = self.decode_head(list(feats))
        out = F.interpolate(out, size=x.shape[2:],
                           mode='bilinear', align_corners=False)
        return out


# ------------------------------------------------------------
#  Quick test
# ------------------------------------------------------------
if __name__ == '__main__':
    model = EfficientViMSeg(variant='M2', num_classes=19)
    dummy = torch.randn(2, 3, 384, 768)
    output = model(dummy)
    print(f"Input shape : {dummy.shape}")
    print(f"Output shape: {output.shape}")

    for size in [(384, 768), (352, 704), (320, 736), (512, 512), (350, 630)]:
        dummy2 = torch.randn(1, 3, *size)
        out2 = model(dummy2)
        print(f"  {size} -> {out2.shape}")