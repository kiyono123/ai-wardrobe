#!/usr/bin/env python3
"""压缩 assets 里超过目标体积的 WebP 图片，保持原尺寸。

用法：
  python tools/optimize_assets.py            # 默认目标 280 KB
  python tools/optimize_assets.py --max-kb 240
"""
from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

from PIL import Image


def encode_webp(im: Image.Image, out_path: Path, quality: int) -> None:
    if im.mode in ("RGBA", "LA"):
        im = im.convert("RGBA")
    else:
        im = im.convert("RGB")
    im.save(out_path, "WEBP", quality=quality, method=6)


def optimize_file(path: Path, max_bytes: int) -> tuple[int, int]:
    before = path.stat().st_size
    if before <= max_bytes:
        return before, before

    with Image.open(path) as im:
        im.load()
        size = im.size
        tmp_fd, tmp_name = tempfile.mkstemp(prefix=".opt_", suffix=".webp", dir=str(path.parent))
        os.close(tmp_fd)
        tmp = Path(tmp_name)
        try:
            best_quality = None
            for quality in range(88, 47, -4):
                encode_webp(im, tmp, quality)
                if tmp.stat().st_size <= max_bytes:
                    best_quality = quality
                    break
            if best_quality is None:
                # 压不到目标就保留原图，避免越压越糊还更大
                return before, before
            if tmp.stat().st_size >= before:
                return before, before
            os.replace(tmp, path)
            return before, path.stat().st_size
        finally:
            if tmp.exists():
                tmp.unlink()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-kb", type=int, default=280, help="单张 WebP 目标上限（KB），默认 280")
    parser.add_argument("--assets", default=None, help="assets 目录，默认取脚本上一级的 assets")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    assets = Path(args.assets).resolve() if args.assets else root / "assets"
    max_bytes = args.max_kb * 1024

    files = sorted(assets.rglob("*.webp"))
    total_before = total_after = 0
    changed = []
    for f in files:
        before, after = optimize_file(f, max_bytes)
        total_before += before
        total_after += after
        if after < before:
            changed.append((f.relative_to(assets), before, after))

    for rel, before, after in changed:
        print(f"{rel}: {before / 1024:.0f}KB -> {after / 1024:.0f}KB")
    print(f"扫描 {len(files)} 张 WebP，优化 {len(changed)} 张，"
          f"共节省 {(total_before - total_after) / 1024:.0f}KB")


if __name__ == "__main__":
    main()