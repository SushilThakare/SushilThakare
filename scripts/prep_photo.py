#!/usr/bin/env python3
"""
prep_photo.py
Step 3a: Prepares source-photo.jpg for high-contrast, clean ASCII generation:
1. Removes the background with rembg (using lightweight u2netp ~4MB model) so the subject is isolated.
2. Boosts local contrast with OpenCV's CLAHE (contrast-limited adaptive histogram equalization).
3. Composites onto pure white so the background maps to the blank end of the ASCII ramp (white -> spaces).
Outputs: data/source-prepped.png
"""

import sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps

# Matches profile-ascii.svg inner content box (100 * 3.42) / (52 * 5.4) ≈ 1.22
TARGET_ASPECT_RATIO = 1.22


def _isolate_subject(input_img: Image.Image):
    """Remove background with u2netp and keep the primary subject component."""
    from rembg import remove, new_session

    print("✂️  Removing background using u2netp...")
    session = new_session("u2netp")
    rgba = np.array(remove(input_img, session=session))
    rgb = rgba[:, :, :3]
    alpha = rgba[:, :, 3]

    mask = (alpha > 128).astype(np.uint8)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if num_labels > 1:
        largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        alpha = alpha * (labels == largest).astype(np.uint8)
        x, y, w, h, _ = stats[largest]
        return rgb, alpha, (int(x), int(y), int(x + w), int(y + h))

    return rgb, alpha, (0, 0, input_img.width, input_img.height)


def _compute_portrait_crop(img_w: int, img_h: int, bbox: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """Frame head and shoulders around the subject bbox at TARGET_ASPECT_RATIO."""
    x1, y1, x2, _ = bbox
    subj_w = max(1, x2 - x1)
    crop_w = min(img_w, max(1, int(subj_w * 1.18)))
    crop_h = min(img_h, max(1, int(crop_w / TARGET_ASPECT_RATIO)))
    crop_w = min(img_w, int(crop_h * TARGET_ASPECT_RATIO))

    cx = (x1 + x2) // 2
    left = max(0, min(img_w - crop_w, cx - crop_w // 2))
    top = max(0, min(img_h - crop_h, y1 - int(crop_h * 0.05)))
    return (left, top, left + crop_w, top + crop_h)


def prep_photo(input_path: Path, output_path: Path):
    print(f"📸 Loading {input_path}...")
    input_img = ImageOps.exif_transpose(Image.open(input_path)).convert("RGB")
    img_w, img_h = input_img.size

    # Try background removal with u2netp (fast ~4.7MB model) and subject-aware framing
    try:
        rgb, alpha, bbox = _isolate_subject(input_img)
        crop_box = _compute_portrait_crop(img_w, img_h, bbox)
    except Exception as e:
        print(f"⚠️  Background removal note ({e}), proceeding with full portrait enhancement...")
        rgb = np.array(input_img)
        alpha = np.ones((img_h, img_w), dtype=np.uint8) * 255
        crop_h = min(img_h, int(img_w / TARGET_ASPECT_RATIO))
        crop_box = (0, 0, img_w, crop_h)

    # Convert RGB to grayscale for CLAHE processing
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    print("✨ Boosting local contrast with CLAHE...")
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)

    print("⚪ Compositing onto pure white background...")
    alpha_norm = alpha.astype(float) / 255.0
    white_bg = np.ones_like(enhanced, dtype=float) * 255.0
    composited = (enhanced.astype(float) * alpha_norm + white_bg * (1.0 - alpha_norm)).astype(np.uint8)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    res_img = Image.fromarray(composited).crop(crop_box)
    res_img.save(output_path)
    print(f"✅ Saved prepped image to {output_path}")

def main():
    if len(sys.argv) > 1:
        inp = Path(sys.argv[1])
    else:
        inp = Path(__file__).parent.parent / "source-photo.jpg"
    
    if not inp.exists():
        print(f"❌ Error: {inp} not found!")
        sys.exit(1)
        
    out = Path(__file__).parent.parent / "data" / "source-prepped.png"
    prep_photo(inp, out)

if __name__ == "__main__":
    main()
