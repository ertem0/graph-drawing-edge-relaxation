#!/usr/bin/env python3
import argparse
import os
from pathlib import Path

from PIL import Image


IMAGE_EXTS = {".png", ".jpg", ".jpeg"}


def _list_images(folder: Path):
    images = {}
    for entry in folder.iterdir():
        if not entry.is_file():
            continue
        if entry.suffix.lower() in IMAGE_EXTS:
            images[entry.name] = entry
    return images


def _pad_to_width(img: Image.Image, width: int, mode: str, bg):
    if img.width == width:
        return img
    canvas = Image.new(mode, (width, img.height), bg)
    x = (width - img.width) // 2
    canvas.paste(img, (x, 0), img if mode == "RGBA" else None)
    return canvas


def _stack_pair(top_path: Path, bottom_path: Path, out_path: Path, out_format: str):
    top = Image.open(top_path)
    bottom = Image.open(bottom_path)

    use_alpha = out_format == "png"
    mode = "RGBA" if use_alpha else "RGB"
    bg = (255, 255, 255, 0) if use_alpha else (255, 255, 255)

    top = top.convert(mode)
    bottom = bottom.convert(mode)

    width = max(top.width, bottom.width)
    top = _pad_to_width(top, width, mode, bg)
    bottom = _pad_to_width(bottom, width, mode, bg)

    stacked = Image.new(mode, (width, top.height + bottom.height), bg)
    stacked.paste(top, (0, 0), top if mode == "RGBA" else None)
    stacked.paste(bottom, (0, top.height), bottom if mode == "RGBA" else None)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_format == "png":
        stacked.save(out_path, format="PNG")
    else:
        stacked.convert("RGB").save(out_path, format="JPEG", quality=95)


def main():
    parser = argparse.ArgumentParser(
        description="Stack images from two folders (top then bottom) by matching filenames."
    )
    parser.add_argument("top_dir", type=Path, help="Folder containing the top images.")
    parser.add_argument("bottom_dir", type=Path, help="Folder containing the bottom images.")
    parser.add_argument("output_dir", type=Path, help="Folder to write stacked images.")
    parser.add_argument(
        "--output-format",
        choices=["png", "jpg", "jpeg"],
        default="png",
        help="Output format for stacked images.",
    )
    args = parser.parse_args()

    top_images = _list_images(args.top_dir)
    bottom_images = _list_images(args.bottom_dir)

    common_names = sorted(set(top_images) & set(bottom_images))
    if not common_names:
        raise SystemExit("No matching image names found between the two folders.")

    out_ext = ".png" if args.output_format == "png" else ".jpg"
    for name in common_names:
        out_name = Path(name).with_suffix(out_ext).name
        _stack_pair(
            top_images[name],
            bottom_images[name],
            args.output_dir / out_name,
            args.output_format,
        )

    missing_in_bottom = sorted(set(top_images) - set(bottom_images))
    missing_in_top = sorted(set(bottom_images) - set(top_images))
    if missing_in_bottom:
        print(f"Skipped {len(missing_in_bottom)} image(s) missing in bottom folder.")
    if missing_in_top:
        print(f"Skipped {len(missing_in_top)} image(s) missing in top folder.")
    print(f"Wrote {len(common_names)} stacked image(s) to {args.output_dir}.")


if __name__ == "__main__":
    main()
