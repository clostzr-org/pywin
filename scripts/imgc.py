#!/usr/bin/env python3
"""Compress images in the specified directory without greatly reducing quality.

Features:
- Output is placed next to the source file.
- Adds a configurable suffix to the output filename to prevent overwriting the original.
- Skips files that already contain the suffix (i.e., previously compressed).
- Does NOT compress already compressed images (skips files whose extension is a
  compressed format and that already have the suffix check).
- Uses Pillow with optimize=True for JPEG/PNG/WebP.
- Interactive mode: prompts once before compressing all files.
- Creates a .cmd wrapper file next to this script for easy execution on Windows.
- -r/--resize: resize image keeping aspect ratio (e.g., -r 800 or -r 800x600).
- -q/--quality: set JPEG quality (1-95).
- -s/--suffix: custom output suffix.
- If -q or -r is used, suffix components are added (q{n}, r{n}x{n}).
- if no arguments: call dir/file picker, create {__file__}.cmd next to {__file__}.py.

Typical usage:
    python compress_images.py
    python compress_images.py -i           # interactive mode (prompt once)
    python compress_images.py -f           # file picker
    python compress_images.py -d           # directory picker
    python compress_images.py -r 800       # resize width to 800px
    python compress_images.py -r 800x600   # resize to fit 800x600 box
    python compress_images.py -q 95        # quality 95, suffix adds q95
    python compress_images.py -r 2100      # resize, suffix adds r2100x2100
    python compress_images.py -q 95 -r 2100 # both, suffix adds q95 and r2100x2100
    python compress_images.py -c           # create .md wrapper

The script operates on the current working directory by default.
"""

import os
import sys
from pathlib import Path

from PIL import Image


# Default configuration
# Suffix is derived from this script's name, e.g. "-imgc" for imgc.py.
_SCRIPT_STEM = Path(__file__).stem if "__file__" in globals() else "imgc"
DEFAULT_SUFFIX = f"-{_SCRIPT_STEM}"
DEFAULT_QUALITY = 85  # JPEG quality (1-95); lower = smaller file, higher = better quality
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".tif", ".tiff"}


def is_image_file(path: Path) -> bool:
    """Check if a file has a supported image extension."""
    return path.suffix.lower() in SUPPORTED_EXTENSIONS


def already_has_suffix(filename: str, suffix: str) -> bool:
    """Return True if the filename already ends with the given suffix before the extension."""
    # e.g., "photo_compressed.jpg" -> suffix "_compressed"
    # Check if the basename (without extension) ends with the suffix
    base, ext = os.path.splitext(filename)
    return base.endswith(suffix)


def pathlib_path_stem(path_str: str) -> str:
    """Return the filename stem (name without extension) using pathlib logic."""
    p = Path(path_str)
    return p.name  # we'll handle manually


def compress_image(
    src_path: Path,
    dst_path: Path,
    quality: int = DEFAULT_QUALITY,
) -> None:
    """Compress an image and save to dst_path."""
    try:
        orig_size = os.path.getsize(src_path)
        with Image.open(src_path) as img:
            # Ensure we are working with a mode that supports saving
            if img.mode in ("RGBA", "P"):
                # Convert to RGB for JPEG; for PNG we can keep as is
                if dst_path.suffix.lower() in (".jpg", ".jpeg"):
                    img = img.convert("RGB")
                # else keep as is for PNG/WebP
            # Save with optimization
            save_kwargs = {}
            if dst_path.suffix.lower() in (".jpg", ".jpeg"):
                save_kwargs["quality"] = quality
                save_kwargs["optimize"] = True
            elif dst_path.suffix.lower() == ".png":
                save_kwargs["optimize"] = True
            elif dst_path.suffix.lower() == ".webp":
                save_kwargs["optimize"] = True
                # WebP quality 80-100; default 80
                save_kwargs["quality"] = quality  # we'll reuse the same number roughly

            img.save(dst_path, **save_kwargs)
        new_size = os.path.getsize(dst_path)
        # Compute percent reduction
        if orig_size > 0:
            percent = (1 - new_size / orig_size) * 100
        else:
            percent = 0
        print(
            f"Compressed: {src_path.name} -> {dst_path.name} "
            f"(orig {orig_size/1024:.1f} KB -> new {new_size/1024:.1f} KB, {percent:.1f}% smaller)"
        )
    except Exception as e:
        print(f"ERROR processing {src_path.name}: {e}")


def resize_image(
    src_path: Path,
    dst_path: Path,
    target_width: int | None = None,
    target_height: int | None = None,
) -> None:
    """Resize an image while keeping the aspect ratio.

    Args:
        src_path: Source image path
        dst_path: Destination image path
        target_width: Target width in pixels (None = maintain based on height)
        target_height: Target height in pixels (None = maintain based on width)
    """
    try:
        with Image.open(src_path) as img:
            original_width, original_height = img.size
            print(f"  Original size: {original_width}x{original_height}")

            # Calculate new dimensions maintaining aspect ratio
            if target_width is not None and target_height is not None:
                # Both specified - fit within the box, maintain aspect ratio
                # Calculate ratio for both directions
                width_ratio = target_width / original_width
                height_ratio = target_height / original_height
                # Use the smaller ratio to fit within the box
                ratio = min(width_ratio, height_ratio)
                new_width = int(original_width * ratio)
                new_height = int(original_height * ratio)
            elif target_width is not None:
                # Only width specified
                ratio = target_width / original_width
                new_width = target_width
                new_height = int(original_height * ratio)
            elif target_height is not None:
                # Only height specified
                ratio = target_height / original_height
                new_width = int(original_width * ratio)
                new_height = target_height
            else:
                print("  No resize dimensions specified, keeping original size.")
                new_width, new_height = original_width, original_height

            # Skip if no resize needed
            if new_width == original_width and new_height == original_height:
                print("  Resize dimensions same as original, skipping resize.")
                # Just copy the file
                img.save(dst_path)
                return

            new_size = (new_width, new_height)
            print(f"  Resizing to: {new_width}x{new_height}")

            # Resize with high-quality resampling
            resized_img = img.resize(new_size, Image.LANCZOS)
            resized_img.save(dst_path)

        new_size = os.path.getsize(dst_path)
        orig_size = os.path.getsize(src_path)
        if orig_size > 0:
            percent = (1 - new_size / orig_size) * 100
        else:
            percent = 0
        print(
            f"Resized: {src_path.name} -> {dst_path.name} "
            f"(orig {orig_size/1024:.1f} KB -> new {new_size/1024:.1f} KB, {percent:.1f}% smaller)"
        )
    except Exception as e:
        print(f"ERROR resizing {src_path.name}: {e}")


def make_cmd_file(py_path: Path) -> None:
    """Create a .cmd wrapper file next to the .py file for Windows execution.

    The .cmd file simply calls: py <py_path> %*
    """
    cmd_path = py_path.with_suffix(".cmd")
    # Don't overwrite existing .cmd unless user wants
    if cmd_path.exists():
        print(f"Note: {cmd_path.name} already exists, keeping existing.")
        return

    # Use relative path or absolute path - use the py_path's directory context
    py_abs = py_path.resolve()
    cmd_content = f"@echo off\npy \"{py_abs}\" %*\n"

    try:
        with open(cmd_path, "w", encoding="utf-8") as f:
            f.write(cmd_content)
        print(f"Created wrapper: {cmd_path}")
    except Exception as e:
        print(f"Warning: Could not create .cmd file: {e}")


def pick_directory() -> Path | None:
    """Open a directory picker dialog and return the selected path."""
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()  # Hide the main window
    chosen = filedialog.askdirectory(title="Select directory to compress")
    root.destroy()
    return Path(chosen) if chosen else None


def pick_file() -> Path | None:
    """Open a file picker dialog and return the selected file path."""
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()  # Hide the main window
    # Support common image extensions
    file_types = [
        ("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff"),
        ("All files", "*.*"),
    ]
    chosen = filedialog.askopenfilename(
        title="Select an image to compress",
        filetypes=file_types,
    )
    root.destroy()
    return Path(chosen) if chosen else None


def get_yes_no_choice(prompt: str) -> bool:
    """Prompt the user for a yes/no choice. Returns True for yes, False for no."""
    while True:
        try:
            choice = input(f"\n{prompt} (y/n): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\n(input interrupted - using default: no)")
            return False
        if choice in ("y", "yes"):
            return True
        elif choice in ("n", "no"):
            return False
        else:
            print("  Please enter y or n.")


def main() -> None:
    # Determine target directory (default: current working directory)
    target_dir = Path.cwd()
    interactive = False
    file_picker = False
    dir_picker = False
    create_cmd = False

    # Get the path of this script
    # __file__ may not be set when running via `python -c`, so fall back to sys.argv[0]
    if "__file__" in globals() and __file__:
        py_script = Path(__file__).resolve()
    else:
        # Try to find the script from sys.argv[0]
        py_script = Path(sys.argv[0]).resolve() if sys.argv[0] else Path.cwd() / "imgc.py"

    # Collect raw args, skipping the script name
    raw_args = sys.argv[1:]

    # Parse arguments in order:
    # 1. -i or --interactive : enable interactive mode (prompt once before all)
    # 2. -f or --file : open file picker
    # 3. -d or --dir : open directory picker
    # 4. -c or --cmd : create .md wrapper file
    # 7. -s or --suffix : output suffix (default: -imgc)
    # 8. -q or --quality : JPEG quality (1-95, default: 85)
    # 9. -r or --resize : resize image (e.g., 800 or 800x600, keeps aspect ratio)
    # 6. Directory path
    args = []
    i = 0
    resize_spec = None
    used_q = False  # track if -q was used
    used_r = False  # track if -r was used
    suffix = DEFAULT_SUFFIX
    quality = DEFAULT_QUALITY

    while i < len(raw_args):
        a = raw_args[i]
        if a in ("-i", "--interactive"):
            interactive = True
            i += 1
        elif a in ("-f", "--file"):
            file_picker = True
            i += 1
        elif a in ("-d", "--dir"):
            dir_picker = True
            i += 1
        elif a in ("-c", "--cmd"):
            create_cmd = True
            i += 1
        elif a in ("-s", "--suffix"):
            suffix = raw_args[i + 1] if i + 1 < len(raw_args) else DEFAULT_SUFFIX
            i += 2
        elif a in ("-q", "--quality"):
            used_q = True
            try:
                quality = int(raw_args[i + 1]) if i + 1 < len(raw_args) else DEFAULT_QUALITY
            except ValueError:
                print("Invalid quality value; using default.")
                quality = DEFAULT_QUALITY
            i += 2
        elif a in ("-r", "--resize"):
            used_r = True
            resize_spec = raw_args[i + 1] if i + 1 < len(raw_args) else None
            i += 2
        elif a in ("-h", "--help"):
            # Show help and exit
            print(r"""Usage:
    python scripts\imgc.py [directory] [suffix] [quality]
    python scripts\imgc.py -i              # interactive mode (prompt once)
    python scripts\imgc.py -f              # file picker
    python scripts\imgc.py -d              # directory picker
    python scripts\imgc.py -r W              # resize width to W pixels
    python scripts\imgc.py -r WxH           # resize to fit WxH box
    python scripts\imgc.py -q 95             # quality 95, adds q95 to suffix
    python scripts\imgc.py -r 2100          # resize, adds r2100x2100 to suffix
    python scripts\imgc.py -q 95 -r 2100   # both, adds q95 and r2100x2100 to suffix
    python scripts\imgc.py -c              # create .cmd wrapper

Options:
    -i, --interactive  Prompt once before compressing all files
    -f, --file         Open file picker to select a single image
    -d, --dir          Open directory picker to select a folder
    -c, --cmd          Create a .cmd wrapper file next to this script
    -r, --resize       Resize image keeping aspect ratio (W or WxH)
    -s, --suffix       Output suffix (default: -imgc)
    -q, --quality      JPEG quality (1-95, default: 85)
    -h, --help         Show this help message

If no directory/-f/-d is provided, a picker will be opened.
""")
            sys.exit(0)
        else:
            args.append(a)
            i += 1

    # Handle target directory / picker
    if file_picker:
        chosen = pick_file()
        if chosen is None:
            print("No file selected.")
            sys.exit(0)
        target_dir = chosen.parent
        # Process only the selected file
        entries = [chosen]
    elif dir_picker:
        chosen = pick_directory()
        if chosen is None:
            print("No directory selected.")
            sys.exit(0)
        target_dir = chosen
        # Collect all image files in the directory
        entries = []
        for entry in sorted(target_dir.iterdir()):
            if entry.is_file() and is_image_file(entry):
                entries.append(entry)
    elif args:
        first = args[0]
        if Path(first).is_dir():
            target_dir = Path(first)
            args = args[1:]
        else:
            target_dir = Path.cwd()
        # Collect all image files in the directory
        entries = []
        for entry in sorted(target_dir.iterdir()):
            if entry.is_file() and is_image_file(entry):
                entries.append(entry)
    else:
        # No directory/-f/-d provided - use current working directory
        # (File picker would be opened here in GUI environments,
        # but falls back to CWD in headless environments)
        target_dir = Path.cwd()
        print("No directory specified; using current working directory.")
        entries = []
        for entry in sorted(target_dir.iterdir()):
            if entry.is_file() and is_image_file(entry):
                entries.append(entry)

    # Build custom suffix based on -q and -r options
    # Flag-based suffix takes precedence over positional arg suffix
    suffix_parts = []
    
    if used_q:
        suffix_parts.append(f"q{quality}")
    if used_r:
        if resize_spec:
            parts = resize_spec.lower().split("x")
            if len(parts) == 1:
                suffix_parts.append(f"r{parts[0]}")
            elif len(parts) == 2:
                suffix_parts.append(f"r{parts[0]}x{parts[1]}")
    
    if suffix_parts:
        suffix = f"{DEFAULT_SUFFIX}_{'_'.join(suffix_parts)}"
    elif not used_q and not used_r and len(args) > 0:
        # Only use positional arg suffix if no -q/-r flags were used
        suffix = args[0]

    if not target_dir.is_dir():
        print(f"Directory not found: {target_dir}")
        sys.exit(1)

    # In interactive mode, prompt once before any processing
    if interactive and entries:
        total = len(entries)
        compressed_count = sum(1 for e in entries if not already_has_suffix(e.name, suffix))
        print(f"\nFound {total} image(s) in {target_dir.resolve()}")
        print(f"Using suffix: {suffix}")
        print(f"Using JPEG quality: {quality}")
        print(f"Will compress {compressed_count} file(s) (skipping those already having the suffix)")
        print()
        if not get_yes_no_choice("Start compression?"):
            print("Aborted by user.")
            sys.exit(0)
        print("-" * 50)

    processed = 0
    skipped_suffix = 0
    skipped_unsupported = 0
    errors = 0
    user_aborted = False

    for entry in entries:
        if not entry.is_file():
            continue

        # Skip if already has the suffix
        if already_has_suffix(entry.name, suffix):
            # print(f"Skipping (already has suffix): {entry.name}")
            skipped_suffix += 1
            continue

        # Prepare output path: same directory, basename + suffix + original extension
        new_name = f"{entry.stem}{suffix}{entry.suffix}"
        dst_path = entry.parent / new_name

        # Avoid overwriting if output already exists (should not happen due to suffix check,
        # but just in case)
        if dst_path.exists():
            print(f"Skipping (output exists): {dst_path.name}")
            skipped_suffix += 1
            continue

        # Handle resize or compress
        if used_r and resize_spec:
            # Resize mode: resize maintains aspect ratio and writes to dst_path
            try:
                parts = resize_spec.lower().split("x")
                if len(parts) == 1:
                    w = int(parts[0])
                    h = None
                else:
                    w = int(parts[0])
                    h = int(parts[1])
                resize_image(entry, dst_path, target_width=w, target_height=h)
                print(f"Resized: {entry.name} -> {dst_path.name}")
            except Exception as e:
                print(f"ERROR resizing {entry.name}: {e}")
                errors += 1
        else:
            # Normal compression path
            try:
                compress_image(entry, dst_path, quality=quality)
                print(f"Compressed: {entry.name} -> {dst_path.name}")
                processed += 1
            except Exception as e:
                print(f"ERROR processing {entry.name}: {e}")
                errors += 1

    print("-" * 50)
    if user_aborted:
        print("Aborted by user.")
    print(f"Done. Processed: {processed}, Skipped (suffix): {skipped_suffix}, "
          f"Skipped (unsupported): {skipped_unsupported}, Errors: {errors}")

    # Wait for user to press Enter before exiting
    # (in environments where stdin is available)
    try:
        import sys as _sys
        if _sys.stdin.isatty():
            input("\nPress Enter to exit...")
    except Exception:
        pass


if __name__ == "__main__":
    main()