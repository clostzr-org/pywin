export type Category = 'AI' | 'Files' | 'Windows' | 'Build' | 'Media' | 'Cleanup'

export type Tool = {
  slug: string
  name: string
  file: string
  label: string
  category: Category
  language: 'Python' | 'PowerShell'
  blurb: string
  description: string
  command: string
  examples: Array<{ label: string; command: string }>
  abilities: string[]
  requirements: string[]
  tags: string[]
  featured?: boolean
}

export const categoryMeta: Record<
  Category,
  { label: string; descriptor: string }
> = {
  AI: { label: 'AI', descriptor: 'Keys, models & streams' },
  Files: { label: 'Files', descriptor: 'Rename, clean & sort' },
  Windows: { label: 'Windows', descriptor: 'Clipboard & PATH' },
  Build: { label: 'Build', descriptor: 'Compile & package' },
  Media: { label: 'Media', descriptor: 'Video & downloads' },
  Cleanup: { label: 'Cleanup', descriptor: 'Uninstall & purge' },
}

export const categories = Object.keys(categoryMeta) as Category[]

export const tools: Tool[] = [
  {
    slug: 'aks',
    name: 'aks',
    file: 'aks.py',
    label: 'AI key switchboard',
    category: 'AI',
    language: 'Python',
    featured: true,
    blurb:
      'Pick a provider, choose a model, check spend, and stream a chat — all from one terminal.',
    description:
      'A provider-aware command line console for working with multiple AI APIs. It detects keys from the parent environment, lets you pick a key and model interactively, and streams responses. OpenRouter keys also get live usage, limit, and remaining-credit information.',
    command: 'py scripts\\aks.py',
    examples: [
      { label: 'Open the switchboard', command: 'py scripts\\aks.py' },
      { label: 'Skip automatic dependency install', command: 'py scripts\\aks.py --no-auto-install' },
    ],
    abilities: [
      'Detects OpenAI, Groq, AIMLAPI, OpenRouter, Qwen, Gemini, DeepSeek, and Hugging Face keys',
      'Interactive API key and model selection with masked credentials',
      'Live OpenRouter key usage, limits, and remaining balance',
      'Streaming chat output with automatic provider routing',
    ],
    requirements: [
      'Python 3.10+',
      'At least one provider key in the parent .env file',
      'The openai package is installed automatically when possible',
    ],
    tags: ['openrouter', 'groq', 'streaming', 'usage'],
  },
  {
    slug: 'bren',
    name: 'bren',
    file: 'bren.py',
    label: 'Batch renamer',
    category: 'Files',
    language: 'Python',
    featured: true,
    blurb:
      'Replace words across a folder of filenames with a preview and confirmation before anything moves.',
    description:
      'A safe batch rename utility for Windows. Point it at a directory or use the native folder picker, enter the text to replace, then review every proposed rename before committing. Filenames are changed in place and no file contents are touched.',
    command: 'py scripts\\bren.py',
    examples: [
      { label: 'Choose a folder interactively', command: 'py scripts\\bren.py' },
      { label: 'Rename in the current directory', command: 'py scripts\\bren.py .' },
      { label: 'Use the Windows launcher', command: 'scripts\\bren.cmd' },
    ],
    abilities: [
      'Lists every file before asking for replacement text',
      'Shows a full old-name to new-name preview',
      'Requires explicit confirmation before renaming',
      'Skips files whose names would not change',
    ],
    requirements: ['Python 3.9+', 'Windows file system access'],
    tags: ['rename', 'batch', 'preview', 'safe'],
  },
  {
    slug: 'clpb',
    name: 'clpb',
    file: 'clpb.py',
    label: 'Clipboard bridge',
    category: 'Windows',
    language: 'Python',
    featured: true,
    blurb:
      'Read the Windows clipboard or send text to it from a script. No window, no fuss.',
    description:
      'A small clipboard utility that speaks directly to the Windows clipboard API and falls back to Tk on other platforms. Use it bare to print clipboard text, pipe text in with -s, or load a file with -f. It is useful as a glue layer between terminal commands and GUI apps.',
    command: 'py scripts\\clpb.py',
    examples: [
      { label: 'Print clipboard text', command: 'py scripts\\clpb.py' },
      { label: 'Copy text to the clipboard', command: 'py scripts\\clpb.py -s "hello from pywin"' },
      { label: 'Copy a file into the clipboard', command: 'py scripts\\clpb.py -f notes.txt' },
    ],
    abilities: [
      'Reads Unicode text from the Windows clipboard',
      'Writes strings or file contents to the clipboard',
      'Uses native ctypes calls with a Tk fallback',
      'Returns clear errors when the clipboard is locked',
    ],
    requirements: ['Python 3.9+', 'Windows (Tk fallback elsewhere)'],
    tags: ['clipboard', 'ctypes', 'automation', 'pipe'],
  },
  {
    slug: 'cppc',
    name: 'cppc',
    file: 'cppc.py',
    label: 'C++ batch compiler',
    category: 'Build',
    language: 'Python',
    featured: true,
    blurb:
      'Compile one or many .cpp files into optimized executables, then launch the result if you want.',
    description:
      'A batch build helper for small C++ projects. It resolves a native compiler from PATH, compiles each requested .cpp file, verifies the binary exists, and can launch the last successful executable. .cmd launchers are generated automatically for the Python script.',
    command: 'py scripts\\cppc.py',
    examples: [
      { label: 'Choose .cpp files interactively', command: 'py scripts\\cppc.py' },
      { label: 'Compile one file', command: 'py scripts\\cppc.py main.cpp' },
      { label: 'Compile several files', command: 'py scripts\\cppc.py main.cpp util.cpp' },
    ],
    abilities: [
      'Finds g++ or cl.exe from PATH',
      'Compiles single files or a batch in one run',
      'Reports compiler errors with the failing source name',
      'Verifies the output binary before reporting success',
    ],
    requirements: ['Python 3.9+', 'g++ or MSVC (cl.exe) on PATH'],
    tags: ['c++', 'g++', 'msvc', 'compile'],
  },
  {
    slug: 'envad',
    name: 'envad',
    file: 'envad.py',
    label: 'PATH appender',
    category: 'Windows',
    language: 'Python',
    blurb:
      'Add a folder to your user PATH with a folder picker and a registry-safe update.',
    description:
      'A focused Windows PATH tool. It prints the current user and machine PATH entries, opens a folder picker, and appends the selected folder to the user PATH only. It skips duplicates, writes to the registry, and asks Windows to broadcast the environment change to running apps.',
    command: 'py scripts\\envad.py',
    examples: [
      { label: 'Append a folder via picker', command: 'py scripts\\envad.py' },
    ],
    abilities: [
      'Shows current user and system PATH entries',
      'Appends a directory without duplicating entries',
      'Writes only to HKCU, never the machine PATH',
      'Broadcasts WM_SETTINGCHANGE after updating',
    ],
    requirements: ['Python 3.9+', 'Windows with registry access'],
    tags: ['path', 'registry', 'environment', 'hkcu'],
  },
  {
    slug: 'enve',
    name: 'enve',
    file: 'enve.py',
    label: 'Environment editor',
    category: 'Windows',
    language: 'Python',
    blurb:
      'Manage the user PATH or jump straight into the Windows environment variables dialog.',
    description:
      'An environment management companion. By default it opens the Windows Environment Variables dialog; with the a argument it appends a directory to the user PATH using the same safe registry workflow as envad. A native launcher is generated automatically.',
    command: 'py scripts\\enve.py',
    examples: [
      { label: 'Open Environment Variables', command: 'py scripts\\enve.py' },
      { label: 'Append a directory to user PATH', command: 'py scripts\\enve.py a "C:\\tools\\bin"' },
      { label: 'Use the launcher', command: 'scripts\\enve.cmd' },
    ],
    abilities: [
      'Opens the Windows environment variables UI',
      'Appends a directory to user PATH on demand',
      'Prints numbered PATH entries for review',
      'Keeps machine-level PATH untouched',
    ],
    requirements: ['Python 3.9+', 'Windows with registry access'],
    tags: ['environment', 'path', 'gui', 'registry'],
  },
  {
    slug: 'fd',
    name: 'fd',
    file: 'fd.py',
    label: 'File desymbolizer',
    category: 'Files',
    language: 'Python',
    blurb:
      'Strip spaces and special characters from filenames in a folder, with a dry-run preview.',
    description:
      'A filename cleanup utility for files that came from the web, chat apps, or other systems. It normalizes spaces and punctuation into safe separators. Use it on a folder or a single file; the interactive picker handles both. A copy of the compiled fd.exe is also present in the repository.',
    command: 'py scripts\\fd.py',
    examples: [
      { label: 'Pick a file or folder', command: 'py scripts\\fd.py' },
      { label: 'Clean a folder', command: 'py scripts\\fd.py "C:\\Users\\Admin\\Downloads"' },
      { label: 'Use the launcher', command: 'scripts\\fd.cmd' },
    ],
    abilities: [
      'Handles both single files and directories',
      'Shows the proposed names before applying them',
      'Replaces spaces and unsafe punctuation',
      'Keeps a compiled fd.exe beside the source',
    ],
    requirements: ['Python 3.9+', 'Windows file system access'],
    tags: ['filenames', 'sanitize', 'cleanup', 'batch'],
  },
  {
    slug: 'purge-google',
    name: 'purge-google',
    file: 'purge-google.ps1',
    label: 'Google app purger',
    category: 'Cleanup',
    language: 'PowerShell',
    blurb:
      'Scan installed Google applications and uninstall the ones you select. Administrator required.',
    description:
      'A PowerShell cleanup script that reads the Windows uninstall registry, finds entries published by Google, and removes the selected applications. It checks for administrator rights up front and pauses so you can review what was found before proceeding.',
    command: 'powershell -ExecutionPolicy Bypass -File scripts\\purge-google.ps1',
    examples: [
      { label: 'Run as administrator', command: 'powershell -ExecutionPolicy Bypass -File scripts\\purge-google.ps1' },
    ],
    abilities: [
      'Scans 64-bit, 32-bit, and per-user uninstall keys',
      'Matches both Google display names and publishers',
      'Requires an elevated PowerShell session',
      'Pauses for review before uninstalling',
    ],
    requirements: ['Windows PowerShell 5.1+', 'Administrator privileges'],
    tags: ['google', 'uninstall', 'registry', 'admin'],
  },
  {
    slug: 'pyins',
    name: 'pyins',
    file: 'pyins.py',
    label: 'PyInstaller packager',
    category: 'Build',
    language: 'Python',
    blurb:
      'Turn a Python script into a one-file Windows executable, installing PyInstaller if needed.',
    description:
      'A friendly wrapper around PyInstaller. Select a .py file or pass it on the command line, and pyins validates the path, installs PyInstaller if it is missing, then builds a single-file executable with the console enabled. Build artifacts land in the standard dist directory.',
    command: 'py scripts\\pyins.py',
    examples: [
      { label: 'Pick a script interactively', command: 'py scripts\\pyins.py' },
      { label: 'Build a specific script', command: 'py scripts\\pyins.py scripts\\clpb.py' },
    ],
    abilities: [
      'Installs PyInstaller on demand',
      'Validates that the target is a .py file',
      'Builds a one-file console executable',
      'Reports the final artifact location',
    ],
    requirements: ['Python 3.9+', 'PyInstaller (auto-installed)', 'Windows'],
    tags: ['pyinstaller', 'exe', 'package', 'onefile'],
  },
  {
    slug: 'tkcbget',
    name: 'tkcbget',
    file: 'tkcbget.py',
    label: 'Tk clipboard grabber',
    category: 'Windows',
    language: 'Python',
    blurb:
      'A minimal Tk-based clipboard reader for quick paste-into-terminal workflows.',
    description:
      'A tiny clipboard grabber built on Tkinter. It hides the root window, reads the current clipboard text, prints it, and cleans up. The companion .cmd launcher makes it easy to call from a Run dialog or a keyboard shortcut.',
    command: 'py scripts\\tkcbget.py',
    examples: [
      { label: 'Print the clipboard', command: 'py scripts\\tkcbget.py' },
      { label: 'Use the launcher', command: 'scripts\\tkcbget.cmd' },
    ],
    abilities: [
      'Reads text through Tkinter clipboard APIs',
      'Creates its launcher automatically',
      'Keeps the Tk root window hidden',
      'Useful for piping clipboard text into other tools',
    ],
    requirements: ['Python 3.9+', 'Tkinter'],
    tags: ['clipboard', 'tkinter', 'minimal', 'launcher'],
  },
  {
    slug: 'vnfo',
    name: 'vnfo',
    file: 'vnfo.py',
    label: 'Video file organizer',
    category: 'Media',
    language: 'Python',
    blurb:
      'Generate a clean name for a video file and file it into a matching folder in one step.',
    description:
      'A media filing assistant. Give it a video file and vnfo derives a clean folder name, shows the proposed rename, and lets you rename in place, create a folder, or move the file and its neighbors into a new folder. It uses a small interactive menu so every outcome is explicit.',
    command: 'py scripts\\vnfo.py',
    examples: [
      { label: 'Pick a video interactively', command: 'py scripts\\vnfo.py' },
      { label: 'Organize a specific file', command: 'py scripts\\vnfo.py "C:\\Videos\\clip.mp4"' },
      { label: 'Use the launcher', command: 'scripts\\vnfo.cmd' },
    ],
    abilities: [
      'Generates sanitized folder and file names',
      'Offers four explicit execution paths',
      'Can move the source file or its whole parent folder',
      'Warns before overwriting an existing filename',
    ],
    requirements: ['Python 3.9+', 'pyperclip (auto-installed)', 'Tkinter'],
    tags: ['video', 'organize', 'rename', 'folders'],
  },
  {
    slug: 'ytdlp',
    name: 'ytdlp',
    file: 'ytdlp.py',
    label: 'Video downloader',
    category: 'Media',
    language: 'Python',
    blurb:
      'Keep yt-dlp current and pull a URL from the clipboard straight into a download workflow.',
    description:
      'A convenience wrapper around yt-dlp. It upgrades yt-dlp before running, reads a URL from the clipboard when you do not pass one, and hands the download off to the standard yt-dlp CLI. The local .cmd launcher makes it a one-click desktop tool.',
    command: 'py scripts\\ytdlp.py',
    examples: [
      { label: 'Download from the clipboard', command: 'py scripts\\ytdlp.py' },
      { label: 'Use the launcher', command: 'scripts\\ytdlp.cmd' },
    ],
    abilities: [
      'Upgrades yt-dlp on every run',
      'Reads the target URL from the clipboard',
      'Delegates downloading to yt-dlp',
      'Includes a ready-to-use .cmd launcher',
    ],
    requirements: ['Python 3.9+', 'Internet access', 'Tkinter'],
    tags: ['yt-dlp', 'video', 'download', 'clipboard'],
  },
  {
    slug: 'crop-image',
    name: 'crop_image',
    file: 'crop_image.py',
    label: 'Image cropper',
    category: 'Media',
    language: 'Python',
    blurb:
      'Pick an image, drag out a crop rectangle, and save the result — all offline.',
    description:
      'A small Tkinter cropping tool. It opens a native file picker, shows the image scaled to fit your screen, and lets you drag a box over the area you want. Saving provides a normal save dialog for PNG, JPEG, or WebP. The same job runs in the browser crop studio, no install needed.',
    command: 'py scripts\\crop_image.py',
    examples: [
      { label: 'Pick an image and crop it', command: 'py scripts\\crop_image.py' },
      { label: 'Open a specific image', command: 'py scripts\\crop_image.py photo.jpg' },
      {
        label: 'Crop straight to a target file',
        command: 'py scripts\\crop_image.py photo.jpg out.png',
      },
    ],
    abilities: [
      'Opens the native Windows file picker',
      'Drag-to-select crop rectangle with live pixel size',
      'Exports PNG, JPEG, or WebP',
      'Flattens transparency when saving to JPEG',
    ],
    requirements: ['Python 3.9+', 'Tkinter', 'Pillow (pip install Pillow)'],
    tags: ['image', 'crop', 'photo', 'tkinter'],
  },
]

export const repoUrl = 'https://github.com/clostzr-org/pywin'
export const sourceUrl = (file: string) => `${repoUrl}/blob/main/scripts/${file}`
