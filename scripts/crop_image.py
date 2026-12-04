"""crop_image.py - pick an image, crop it with the mouse, and save the result.

A small desktop companion to the web crop studio. Everything runs locally:
the file picker, the crop preview, and the export all happen on this machine.

Usage:
    py scripts\\crop_image.py                # open the file picker
    py scripts\\crop_image.py photo.jpg      # open a specific image
    py scripts\\crop_image.py photo.jpg out.png
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from PIL import Image, ImageTk
except ImportError:
    sys.exit(
        "Pillow is required for image cropping.\n"
        "Install it with: py -m pip install Pillow"
    )

IMAGE_TYPES = (
    ("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff"),
    ("All files", "*.*"),
)

MAX_PREVIEW = (1100, 720)
MIN_SELECTION = 4


def load_image(path: Path) -> Image.Image:
    image = Image.open(path)
    image.load()
    return image.convert("RGBA") if image.mode in {"P", "LA"} else image


class CropApp:
    """Tk window with a drag-to-select crop rectangle and a save button."""

    def __init__(self, root, image_path: Path, output_path: Path | None = None) -> None:
        import tkinter as tk
        from tkinter import messagebox

        self.tk = tk
        self.messagebox = messagebox
        self.root = root
        self.source_path = image_path
        self.output_path = output_path
        self.image = load_image(image_path)

        # Scale the preview so large photos still fit on screen.
        ratio = min(
            MAX_PREVIEW[0] / self.image.width,
            MAX_PREVIEW[1] / self.image.height,
            1.0,
        )
        self.scale = ratio
        preview_size = (
            max(1, int(self.image.width * ratio)),
            max(1, int(self.image.height * ratio)),
        )
        preview = self.image.resize(preview_size, Image.LANCZOS)
        self.photo = ImageTk.PhotoImage(preview)

        self.root.title(f"Crop - {image_path.name}")
        self.root.resizable(False, False)

        self.canvas = tk.Canvas(
            root,
            width=preview_size[0],
            height=preview_size[1],
            highlightthickness=0,
            cursor="crosshair",
        )
        self.canvas.pack()
        self.canvas.create_image(0, 0, anchor="nw", image=self.photo)

        self.selection: tuple[int, int, int, int] | None = None
        self.rect_id: int | None = None
        self.start: tuple[int, int] | None = None
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)

        controls = tk.Frame(root, padx=10, pady=8)
        controls.pack(fill="x")

        self.info = tk.StringVar(value="Drag to select the area to keep.")
        tk.Label(controls, textvariable=self.info, anchor="w").pack(
            side="left", fill="x", expand=True
        )

        tk.Button(controls, text="Reset", command=self.reset).pack(side="right", padx=(6, 0))
        tk.Button(controls, text="Save crop", command=self.save).pack(side="right")

        root.bind("<Escape>", lambda _event: root.destroy())
        root.bind("<Control-s>", lambda _event: self.save())

    # -- selection -------------------------------------------------------
    def _on_press(self, event) -> None:
        self.start = (event.x, event.y)
        if self.rect_id is not None:
            self.canvas.delete(self.rect_id)
            self.rect_id = None

    def _on_drag(self, event) -> None:
        if self.start is None:
            return
        x0, y0 = self._clamp(self.start[0], self.start[1])
        x1, y1 = self._clamp(event.x, event.y)
        box = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        if self.rect_id is None:
            self.rect_id = self.canvas.create_rectangle(
                *box, outline="#c9ff4d", width=2, dash=(5, 3)
            )
        else:
            self.canvas.coords(self.rect_id, *box)
        self.selection = box

    def _on_release(self, event) -> None:
        if not self.selection:
            return
        left, top, right, bottom = self.selection
        if right - left < MIN_SELECTION or bottom - top < MIN_SELECTION:
            self.selection = None
            if self.rect_id is not None:
                self.canvas.delete(self.rect_id)
                self.rect_id = None
            self.info.set("Selection too small - drag a larger box.")
            return
        width = round((right - left) / self.scale)
        height = round((bottom - top) / self.scale)
        self.info.set(f"{width} x {height}px selected. Ctrl+S to save.")

    def _clamp(self, x: int, y: int) -> tuple[int, int]:
        width = self.canvas.winfo_width() or int(self.canvas["width"])
        height = self.canvas.winfo_height() or int(self.canvas["height"])
        return max(0, min(int(x), width)), max(0, min(int(y), height))

    # -- actions ---------------------------------------------------------
    def reset(self) -> None:
        self.selection = None
        self.start = None
        if self.rect_id is not None:
            self.canvas.delete(self.rect_id)
            self.rect_id = None
        self.info.set("Drag to select the area to keep.")

    def save(self) -> None:
        if not self.selection:
            self.messagebox.showinfo("Crop", "Drag a box on the image first.")
            return

        left, top, right, bottom = self.selection
        box = (
            max(0, round(left / self.scale)),
            max(0, round(top / self.scale)),
            min(self.image.width, round(right / self.scale)),
            min(self.image.height, round(bottom / self.scale)),
        )
        if box[2] <= box[0] or box[3] <= box[1]:
            self.messagebox.showerror("Crop", "The selected area is empty.")
            return

        cropped = self.image.crop(box)
        target = self.output_path
        if target is None:
            from tkinter import filedialog

            suggested = f"{self.source_path.stem}-crop{self.source_path.suffix or '.png'}"
            chosen = filedialog.asksaveasfilename(
                title="Save cropped image",
                initialfile=suggested,
                defaultextension=".png",
                filetypes=(
                    ("PNG", "*.png"),
                    ("JPEG", "*.jpg *.jpeg"),
                    ("WebP", "*.webp"),
                    ("All files", "*.*"),
                ),
            )
            if not chosen:
                return
            target = Path(chosen)

        suffix = target.suffix.lower()
        if suffix in {".jpg", ".jpeg"} and cropped.mode in {"RGBA", "LA", "P"}:
            # JPEG has no alpha channel; flatten onto white.
            background = Image.new("RGB", cropped.size, "white")
            background.paste(cropped.convert("RGBA"), mask=cropped.convert("RGBA").split()[-1])
            cropped = background

        cropped.save(target)
        self.info.set(f"Saved {cropped.width} x {cropped.height}px to {target}")

    def show(self) -> None:
        self.root.mainloop()


def pick_file() -> Path | None:
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    chosen = filedialog.askopenfilename(title="Choose an image", filetypes=IMAGE_TYPES)
    root.destroy()
    return Path(chosen) if chosen else None


def main(argv: list[str]) -> int:
    import tkinter as tk

    if len(argv) >= 2:
        source = Path(argv[1]).expanduser()
        if not source.is_file():
            sys.exit(f"Not a file: {source}")
    else:
        source = pick_file()
        if source is None:
            print("No image selected.")
            return 1

    output = Path(argv[2]).expanduser() if len(argv) >= 3 else None

    root = tk.Tk()
    app = CropApp(root, source, output)
    app.show()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
