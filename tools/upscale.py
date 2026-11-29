"""Real-ESRGAN x4 (Wang et al. 2021; weights RealESRGAN_x4plus.pth, BSD 3-Clause, from github.com/xinntao/Real-ESRGAN
release v0.1.0) on the GPU, for the small inductee photos (the owner, 2026-11-29: "Yes, download it").

The network (RRDBNet: 23 residual-in-residual dense blocks, 64 features, growth 32, x4) is written out here from the
paper's design, so no package is installed, and the weights load with weights_only=True, so the file cannot run code.
An upscaler rebuilds plausible fine texture; it cannot recover detail the photo never held. The card keeps the original.

    python tools/upscale.py in.jpg out.jpg
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

WEIGHTS = Path(os.environ.get("LOCALAPPDATA", "")) / "SportsAnalytics" / "mrhof" / "tools" / "models" / "RealESRGAN_x4plus.pth"


class RDB(nn.Module):
    def __init__(self, nf=64, gc=32):
        super().__init__()
        self.conv1 = nn.Conv2d(nf, gc, 3, 1, 1)
        self.conv2 = nn.Conv2d(nf + gc, gc, 3, 1, 1)
        self.conv3 = nn.Conv2d(nf + 2 * gc, gc, 3, 1, 1)
        self.conv4 = nn.Conv2d(nf + 3 * gc, gc, 3, 1, 1)
        self.conv5 = nn.Conv2d(nf + 4 * gc, nf, 3, 1, 1)
        self.lrelu = nn.LeakyReLU(0.2, inplace=True)

    def forward(self, x):
        x1 = self.lrelu(self.conv1(x))
        x2 = self.lrelu(self.conv2(torch.cat((x, x1), 1)))
        x3 = self.lrelu(self.conv3(torch.cat((x, x1, x2), 1)))
        x4 = self.lrelu(self.conv4(torch.cat((x, x1, x2, x3), 1)))
        x5 = self.conv5(torch.cat((x, x1, x2, x3, x4), 1))
        return x5 * 0.2 + x


class RRDB(nn.Module):
    def __init__(self, nf=64, gc=32):
        super().__init__()
        self.rdb1, self.rdb2, self.rdb3 = RDB(nf, gc), RDB(nf, gc), RDB(nf, gc)

    def forward(self, x):
        return self.rdb3(self.rdb2(self.rdb1(x))) * 0.2 + x


class RRDBNet(nn.Module):
    def __init__(self, nb=23, nf=64, gc=32):
        super().__init__()
        self.conv_first = nn.Conv2d(3, nf, 3, 1, 1)
        self.body = nn.Sequential(*[RRDB(nf, gc) for _ in range(nb)])
        self.conv_body = nn.Conv2d(nf, nf, 3, 1, 1)
        self.conv_up1 = nn.Conv2d(nf, nf, 3, 1, 1)
        self.conv_up2 = nn.Conv2d(nf, nf, 3, 1, 1)
        self.conv_hr = nn.Conv2d(nf, nf, 3, 1, 1)
        self.conv_last = nn.Conv2d(nf, 3, 3, 1, 1)
        self.lrelu = nn.LeakyReLU(0.2, inplace=True)

    def forward(self, x):
        feat = self.conv_first(x)
        feat = feat + self.conv_body(self.body(feat))
        feat = self.lrelu(self.conv_up1(F.interpolate(feat, scale_factor=2, mode="nearest")))
        feat = self.lrelu(self.conv_up2(F.interpolate(feat, scale_factor=2, mode="nearest")))
        return self.conv_last(self.lrelu(self.conv_hr(feat)))


_MODEL = None


def model():
    global _MODEL
    if _MODEL is None:
        net = RRDBNet()
        state = torch.load(str(WEIGHTS), map_location="cpu", weights_only=True)
        state = state.get("params_ema", state.get("params", state))
        net.load_state_dict(state, strict=True)
        dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        _MODEL = (net.to(dev).eval().half() if dev.type == "cuda" else net.eval(), dev)
    return _MODEL


def upscale(bgr: np.ndarray, tile: int = 256) -> np.ndarray:
    """x4, in tiles with a margin so seams never show."""
    net, dev = model()
    img = torch.from_numpy(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255).permute(2, 0, 1)[None]
    _, _, h, w = img.shape
    out = torch.zeros(1, 3, h * 4, w * 4)
    pad = 16
    with torch.inference_mode():
        for y in range(0, h, tile):
            for x in range(0, w, tile):
                y0, x0, y1, x1 = max(0, y - pad), max(0, x - pad), min(h, y + tile + pad), min(w, x + tile + pad)
                part = img[:, :, y0:y1, x0:x1].to(dev)
                part = part.half() if dev.type == "cuda" else part
                res = net(part).float().cpu().clamp(0, 1)
                oy, ox = (y - y0) * 4, (x - x0) * 4
                th, tw = min(tile, h - y) * 4, min(tile, w - x) * 4
                out[:, :, y * 4:y * 4 + th, x * 4:x * 4 + tw] = res[:, :, oy:oy + th, ox:ox + tw]
    return cv2.cvtColor((out[0].permute(1, 2, 0).numpy() * 255).round().astype(np.uint8), cv2.COLOR_RGB2BGR)


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    cv2.imwrite(dst, upscale(cv2.imread(src)), [cv2.IMWRITE_JPEG_QUALITY, 92])
    print("wrote", dst)
