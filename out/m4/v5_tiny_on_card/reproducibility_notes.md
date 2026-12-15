# Tiny Model Validation & CPU-vs-GPU Reproducibility Log (NVIDIA L4)

Date: 2026-12-15
Hardware: NVIDIA L4 (23.66 GB VRAM, Google Colab via `google-colab-cli` v0.8.1)
Software: `torch 2.14.1+cu130`, `timm 1.0.31`, `numpy 2.4.6`
Code: Commit `b048c66` (`torch.backends.cudnn.allow_tf32 = False`, `torch.backends.cuda.matmul.allow_tf32 = False`)
Bundle commit: `366f0155ab4710645a0596d56f576f325b839a78` (only `bundle/` unpacked from verified ZIPs)

## 1. Tiny Smoke Validation Results (`out/v5_smoke/v5_results.json`)

| Track | L4 GPU (`tiny`) Own-Weights F1 | Original CPU Reference F1 | Deviation | Kept Epoch / Val F1 / Threshold |
|---|---:|---:|---:|---|
| Track S (`solar`) ALL | `0.901` (P=`0.908`, R=`0.894`) | `0.830` | `+0.071` | Epoch 20 / `0.901` / `0.8` |
| Track B (`oscd`) ALL | `0.259` (P=`0.636`, R=`0.163`) | `0.399` | `-0.140` | Epoch 6 / `0.466` / `0.5` |

- `shortened_arithmetic_tf32`: `false`
- `peak_graphics_memory_gb`: `0.7` GB
- Training time: `53s` (`solar`), `44s` (`oscd`); total run `2m 16s`.
- Note on Track B (`oscd`) validation curve: OSCD has 21 validation chips (2 cities). Epoch 6 reached `validation_f1 = 0.466` (`threshold = 0.5`), exceeding epoch 19 (`validation_f1 = 0.462`, `threshold = 0.7`) by `0.004`, so early-best checkpoint selection retained epoch 6.

## 2. Diagnostic Check A — Single-Step & Epoch-1 CPU vs L4 Numeric Parity (`tiny` OSCD)

- Pretrained weight load (`Prithvi_EO_V2_tiny_TL.pt`): `missing_keys = ['encoder.pos_embed', 'decoder.decoder_pos_embed']`, `unexpected_keys = []`.
- Single-batch forward pass max absolute difference (CPU vs L4, identical weights): **`2.980232e-08`**.
- Epoch 1 training loss (identical seed `0`, identical data/augmentations):
  - CPU: **`0.570760`**
  - L4 CUDA: **`0.570838`** (abs diff: `7.8e-05`)

## 3. Diagnostic Check B — CPU vs L4 Inference on Identical Saved Tiny Weights

Evaluated exact saved weights (`prithvi_tiny_solar.pt` sha256 `f0838d9ed3426538...` @ `threshold = 0.8`; `prithvi_tiny_oscd.pt` sha256 `9eb1f87be5700755...` @ `threshold = 0.5`) on all test sites and guard sites using both L4 GPU (`6.1s`) and CPU (`36.4s`):

- **Max probability abs diff across all sites & tracks:** `1.752e-05`
- **Flagged pixel disagreements:** **`0 / 18,835,571` (`0.000000%`)**
- **All reported metrics (Track S own/cross, Track B own/cross, Guard sites):** Exact match between L4 GPU and CPU.

## 4. Assessment

The discrepancy from the original CPU `tiny` reference (`0.830` / `0.399`) does **not** occur during inference (zero classification disagreements across 18.8M pixels) and does **not** stem from broken weight loading or TF32 truncation. It originates during multi-epoch training (though the exact mechanism driving the trajectory divergence beyond FP32 parallel reduction order / cuDNN backward across epochs was not further isolated, in accordance with preserving the frozen protocol without editing code).
