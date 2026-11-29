"""Colourise a black-and-white photo with DDColor tiny (Apache 2.0; code github.com/piddnad/DDColor, weights
huggingface.co/piddnad/DDColor-models ddcolor_paper_tiny.pth), on the GPU when there is one.

The owner, 2026-11-29: "Color it too", then chose "Colour only (220 MB)". The weights load with weights_only=True, so
the file cannot run code. The model predicts only the colour channels (a and b of Lab); the lightness channel stays the
photo's own, so no detail is invented. The colours are a model's guess, labelled as such on the card.

    python tools/colourise.py in.jpg out.jpg [--size 512] [--strength 1.0]

The code and weights live outside the repository: %LOCALAPPDATA%\\SportsAnalytics\\mrhof\\tools (DDColor, models).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import torch

TOOLS = Path(os.environ.get("LOCALAPPDATA", "")) / "SportsAnalytics" / "mrhof" / "tools"
REPO = TOOLS / "DDColor"
WEIGHTS = TOOLS / "models" / "ddcolor_paper_tiny.pth"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--model", choices=["tiny", "large"], default="tiny", help="large: ddcolor_modelscope.pth (912 MB)")
    ap.add_argument("--strength", type=float, default=1.0, help="scale the predicted colour (1.0 as predicted)")
    ap.add_argument("--smooth", type=float, default=0.0, help="blur the colour layer by this many pixels")
    ap.add_argument("--warm", type=float, default=0.0, help="0 to 1: how far to pull a blue cast toward neutral")
    ap.add_argument("--calm-shadows", action="store_true", help="fade the colour out in the deepest shadows")
    ap.add_argument("--grey", default="", help="feed the model this softer grey picture instead of src (the output keeps src's lightness)")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(REPO))
    from ddcolor.model import DDColor  # noqa: E402
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    large = a.model == "large"
    weights = TOOLS / "models" / ("ddcolor_modelscope.pth" if large else "ddcolor_paper_tiny.pth")
    model = DDColor(encoder_name="convnext-l" if large else "convnext-t", decoder_name="MultiScaleColorDecoder",
                    input_size=[a.size, a.size], num_output_channels=2, last_norm="Spectral", do_normalize=False,
                    num_queries=100, num_scales=3, dec_layers=9)
    ckpt = torch.load(str(weights), map_location="cpu", weights_only=True)
    state = ckpt["params"] if isinstance(ckpt, dict) and "params" in ckpt else ckpt
    missing, unexpected = model.load_state_dict(state, strict=False)
    print(f"weights loaded: missing {len(missing)}, unexpected {len(unexpected)}, device {device}")
    model = model.to(device).eval()

    img = cv2.imread(a.src, cv2.IMREAD_COLOR)
    h, w = img.shape[:2]
    f = (img / 255.0).astype(np.float32)
    orig_l = cv2.cvtColor(f, cv2.COLOR_BGR2Lab)[:, :, :1]
    feed = (cv2.imread(a.grey, cv2.IMREAD_COLOR) / 255.0).astype(np.float32) if a.grey else f
    if feed.shape[:2] != (h, w):
        feed = cv2.resize(feed, (w, h))
    small = cv2.resize(feed, (a.size, a.size), interpolation=cv2.INTER_AREA)
    l_small = cv2.cvtColor(small, cv2.COLOR_BGR2Lab)[:, :, :1]
    gray_rgb = cv2.cvtColor(np.concatenate([l_small, np.zeros_like(l_small), np.zeros_like(l_small)], -1), cv2.COLOR_LAB2RGB)
    t = torch.from_numpy(gray_rgb.transpose(2, 0, 1)).float().unsqueeze(0).to(device)
    with torch.inference_mode():
        ab = model(t).cpu()
    ab = torch.nn.functional.interpolate(ab, size=(h, w), mode="bilinear", align_corners=False)[0].float().numpy().transpose(1, 2, 0)
    # the colour layer only: smooth away the blotches the print's grain leaves, guided by the photo's own edges, then
    # scale it, and pull the cool cast the model gives old prints back toward neutral
    guide = (orig_l[..., 0] / 100.0).astype(np.float32)
    for k in range(2):
        ch = ab[..., k].astype(np.float32)
        ch = cv2.GaussianBlur(ch, (0, 0), a.smooth) if a.smooth > 0 else ch
        if hasattr(cv2, "ximgproc"):
            ch = cv2.ximgproc.guidedFilter(guide, ch, 8, 1e-3)
        ab[..., k] = ch
    ab[..., 1] = ab[..., 1] - a.warm * np.minimum(ab[..., 1], 0)        # b below zero is blue: pull it toward neutral
    ab = ab * a.strength
    if a.calm_shadows:
        # deep shadows carry no real colour in a print this worn: fade the colour out below lightness 35
        fade = np.clip((orig_l - 15.0) / 20.0, 0, 1)
        ab = ab * fade
    lab = np.concatenate([orig_l, ab], -1)
    out = (np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1) * 255).round().astype(np.uint8)
    cv2.imwrite(a.dst, out, [cv2.IMWRITE_JPEG_QUALITY, 93])
    print(f"wrote {a.dst} {w}x{h}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
