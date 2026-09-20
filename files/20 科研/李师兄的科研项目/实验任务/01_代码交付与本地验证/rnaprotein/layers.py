# -*- coding: utf-8 -*-
import torch
import torch.nn as nn

class AngularEncoding(nn.Module):
    """Same 13-values-per-angle Fourier encoding used in the user's code."""
    def __init__(self, num_funcs=3):
        super().__init__()
        self.num_funcs = num_funcs
        self.register_buffer(
            "freq_bands",
            torch.FloatTensor(
                [i + 1 for i in range(num_funcs)]
                + [1.0 / (i + 1) for i in range(num_funcs)]
            ),
        )

    def get_out_dim(self, in_dim):
        return in_dim * (1 + 2 * 2 * self.num_funcs)

    def forward(self, x):
        # x: (..., d)
        shape = list(x.shape[:-1]) + [-1]
        x = x.unsqueeze(-1)
        code = torch.cat(
            [x, torch.sin(x * self.freq_bands), torch.cos(x * self.freq_bands)],
            dim=-1,
        )
        return code.reshape(shape)

class LayerNorm(nn.Module):
    def __init__(self, normal_shape, gamma=True, beta=True, epsilon=1e-10):
        super().__init__()
        if isinstance(normal_shape, int):
            normal_shape = (normal_shape,)
        self.normal_shape = torch.Size(normal_shape)
        self.epsilon = epsilon
        self.gamma = nn.Parameter(torch.ones(*normal_shape)) if gamma else None
        self.beta = nn.Parameter(torch.zeros(*normal_shape)) if beta else None

    def forward(self, x):
        mean = x.mean(dim=-1, keepdim=True)
        var = ((x - mean) ** 2).mean(dim=-1, keepdim=True)
        y = (x - mean) / (var + self.epsilon).sqrt()
        if self.gamma is not None:
            y = y * self.gamma
        if self.beta is not None:
            y = y + self.beta
        return y
