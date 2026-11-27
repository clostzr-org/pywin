import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog
from pathlib import Path

# 1. Dynamic Path Setup & Dependency Resolution
SCRIPT_PATH = Path(__file__).resolve()
SCRIPT_DIR = SCRIPT_PATH.parent

if str(SCRIPT_DIR) not in sys.path:
    sys.path.append(str(SCRIPT_DIR))

try:
    import pyperclip
except ImportError:
    print("Installing missing dependency: pyperclip...")
    subprocess.run([sys.executable, "-m", "pip", "install", "pyperclip"], check=True)
    import pyperclip


# 2. Automated Generation of Windows Launcher
def generate_cmd_wrapper() -> None:
    """Creates a Windows shell wrapper matching the Python file configuration."""
    if len(sys.argv) == 0:
        return
    launch_path = Path(sys.argv[0]).resolve()
    cmd_file = launch_path.with_suffix(".cmd")

    cmd_content = inspect.cleandoc(f"""
        @echo off
        @py "{launch_path}" %*
    """)
    try:
        cmd_file.write_text(cmd_content, encoding="utf-8")
    except IOError as e:
        print(f"Warning: Could not create shell script wrapper -> {e}")


generate_cmd_wrapper()


# 3. Native File Picker
def pick_file_dialog(initial_dir: Path | None = None) -> str:
    """Opens a native Windows file picker and returns the selected file path."""
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    selected_path = filedialog.askopenfilename(
        title="Select target executable or file",
        initialdir=str(initial_dir) if initial_dir and initial_dir.exists() else None,
        filetypes=[
            ("Executable & Installer files", "*.exe *.msi *.bat *.cmd"),
            ("All files", "*.*"),
        ],
    )
    root.destroy()
    return selected_path.strip()


# 4. Target Isolation
arg1 = sys.argv[1].strip('"\'') if len(sys.argv) > 1 else ""

if arg1:
    exe_target = arg1
else:
    print("No argument provided. Opening file picker...")
    exe_target = pick_file_dialog(initial_dir=SCRIPT_DIR)

if not exe_target:
    print("No file selected. Exiting.")
    sys.exit(0)

target_file = Path(exe_target).resolve()

if not target_file.is_file():
    print(f"Error: Target path is not a file -> {target_file}")
    input("Press ENTER to exit...")
    sys.exit(1)

# 5. Extract File Version Info via Windows PowerShell JSON
powershell_cmd = [
    "powershell", "-NoProfile", "-Command",
    f"(Get-Item '{target_file}').VersionInfo | ConvertTo-Json"
]

try:
    process_run = subprocess.run(powershell_cmd, capture_output=True, text=True, check=True)
    version_data = json.loads(process_run.stdout)

    product_version = str(version_data.get("ProductVersion", "unknown")).strip()
    file_version = str(version_data.get("FileVersion", "unknown")).strip()

except (subprocess.CalledProcessError, json.JSONDecodeError, KeyError):
    product_version = "unknown"
    file_version = "1.0.0.0"

# 6. Smart Version Formatting (Preserves Dots and Leading Zeros)
raw_version = file_version if product_version.lower() == "unknown" else product_version
clean_version = raw_version.split('\n')[0].strip()

# Force commas into dots:
clean_version = clean_version.replace(',', '.')

clean_version = re.sub(r'\s+', '-', clean_version)
clean_version = re.sub(r'[\\/:*?"<>|]', '', clean_version)

# Build generated string identities
source_dir = target_file.parent
base_filename = target_file.stem
file_ext = target_file.suffix

generated_name = f"{base_filename}-{clean_version}"
new_destination_path = source_dir / generated_name

# ==============================================================================
# 7. Menu Interface
# ==============================================================================
print(f"\n✨ Generated Name Identifiers:")
print(f"  Folder String    : {generated_name}")
print(f"  Renamed File     : {generated_name}{file_ext}")
print(f"  Target Local File: {target_file.name}")

print("\nPlease choose an execution path:")
print(" [1] Rename the source file directly")
print(" [2] Only make a directory with the generated name")
print(" [3] Make the directory and move ONLY the source file into it")
print(" [4] Make the directory and move ALL files/folders inside parent folder into it")

while True:
    choice = input("\nEnter choice (1-4): ").strip()
    if choice in ("1", "2", "3", "4"):
        break
    print("Invalid selection. Please choose a number from 1 to 4.")
# ==============================================================================

# Push generated name string into system clipboard registers
try:
    pyperclip.copy(generated_name)
except Exception:
    pass

print("\nExecuting choice pipeline...")
move_success = 0
moved_items_summary = []

# Choice 1: Rename the source file directly (With Overwrite Protection)
if choice == "1":
    renamed_file_path = source_dir / f"{generated_name}{file_ext}"

    if renamed_file_path.exists():
        print(f"⚠️  Warning: A file named '{renamed_file_path.name}' already exists.")
        counter = 1
        while True:
            candidate_path = source_dir / f"{generated_name} ({counter}){file_ext}"
            if not candidate_path.exists():
                renamed_file_path = candidate_path
                break
            counter += 1

    target_file.rename(renamed_file_path)
    print(f"📄 Successfully renamed target file to: {renamed_file_path.name}")

# Choice 2: Only make a directory with the generated name
elif choice == "2":
    new_destination_path.mkdir(parents=True, exist_ok=True)
    print(f"📁 Successfully created directory: {new_destination_path.name}")

# Choice 3 & 4: Make directory and move files
elif choice in ("3", "4"):
    new_destination_path.mkdir(parents=True, exist_ok=True)

    items_to_process = [target_file] if choice == "3" else list(source_dir.iterdir())

    for item in items_to_process:
        if item == new_destination_path or item == SCRIPT_PATH or item == SCRIPT_PATH.with_suffix(".cmd"):
            continue

        try:
            icon = "📁" if item.is_dir() else "📄"
            shutil.move(str(item), str(new_destination_path / item.name))
            move_success += 1
            moved_items_summary.append(f" ├── {icon} {item.name}")
        except Exception as err:
            print(f"  ![ERROR] Failed to move {item.name}: {err}")

    print(f"📁 Target Directory Structure Map:")
    print(f" └── 📁 {generated_name}")
    for tree_line in moved_items_summary:
        print(f"    {tree_line}")
    if not moved_items_summary:
        print("        (No items were moved)")
    print(f"\nSuccessfully moved {move_success} item(s).")

# 8. Windows System Integration Response Actions (Notifications / Shell opening)
if choice in ("2", "3", "4"):
    toast_text = f"Action finished successfully!" if choice == "2" else f"Moved {move_success} items into folder successfully!"
    toast_script = f"""
    [void][System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms')
    $toast = New-Object System.Windows.Forms.NotifyIcon
    $toast.Icon = [System.Drawing.SystemIcons]::Information
    $toast.BalloonTipTitle = 'Folder Workspace Complete'
    $toast.BalloonTipText = '{toast_text}'
    $toast.Visible = $true
    $toast.ShowBalloonTip(3000)
    """
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", toast_script], capture_output=True)
    except Exception:
        pass

    print(f"Opening folder path inside Windows Explorer...")
    try:
        os.startfile(new_destination_path)
    except AttributeError:
        if sys.platform == "darwin":
            subprocess.run(["open", str(new_destination_path)])
        else:
            subprocess.run(["xdg-open", str(new_destination_path)])

print("All tasks completed successfully.")
