#!/usr/bin/env python3
"""Convert fonts to TTF/WOFF2 and make a browsable font gallery. Python 3.9+."""

import argparse
import atexit
import base64
import html
import importlib
import importlib.util
import io
import shutil
import subprocess
import sys
import tarfile
import tempfile
import webbrowser
import zipfile

from pathlib import Path

EXTS = {
    '.ttf', '.otf', '.woff', '.woff2',
    '.eot', '.ttc', '.otc'
}

ARCHIVE_EXTS = {
    '.zip', '.tar', '.gz', '.tgz',
    '.bz2', '.tbz2', '.xz', '.txz'
}

_archive_root = None
_origins = {}


def archive_root():
    global _archive_root

    if _archive_root is None:
        _archive_root = Path(
            tempfile.mkdtemp(prefix='fontconv-')
        )

        atexit.register(shutil.rmtree, _archive_root, True)

    return _archive_root


def is_archive(path):
    return path.suffix.lower() in ARCHIVE_EXTS


def extract(path):
    target = Path(
        tempfile.mkdtemp(
            dir=archive_root(),
            prefix=f'{path.stem}-'
        )
    )

    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            archive.extractall(target)

    elif tarfile.is_tarfile(path):
        with tarfile.open(path) as archive:
            try:
                archive.extractall(target, filter='data')
            except TypeError:
                archive.extractall(target)

    else:
        raise RuntimeError(f'Unsupported archive: {path}')

    return target


def ensure(eot=False):
    requirements = [
        ('fontTools', 'fonttools'),
        ('brotli', 'brotli')
    ]

    if eot:
        requirements.append(('eot_tools', 'eot_tools'))

    missing = [
        pkg for mod, pkg in requirements
        if importlib.util.find_spec(mod) is None
    ]

    if missing:
        print(
            'Installing dependencies:',
            ', '.join(missing),
            flush=True
        )

        try:
            subprocess.check_call([
                sys.executable,
                '-m',
                'pip',
                'install',
                *missing
            ])

        except subprocess.CalledProcessError as e:
            raise RuntimeError(
                'pip install failed. Check internet and permissions.'
            ) from e

        importlib.invalidate_caches()

    from fontTools.ttLib import TTFont, TTCollection

    return TTFont, TTCollection


def origin(path):
    best = None

    for root, archive in _origins.items():
        try:
            rel = path.relative_to(root)
        except ValueError:
            continue

        if best is None or len(root.parts) > len(best[0].parts):
            best = (root, archive, rel)

    if best is None:
        return path

    _, archive, rel = best

    return archive / rel


def find_fonts(path, recursive, depth=0):
    path = Path(path).expanduser().resolve()

    if path.is_file():
        if path.suffix.lower() in EXTS:
            return [path]

        if is_archive(path) and depth < 5:
            root = extract(path)
            _origins[root] = path

            return find_fonts(root, True, depth + 1)

        return []

    if not path.is_dir():
        raise FileNotFoundError(path)

    iterator = (
        path.rglob('*')
        if recursive
        else path.glob('*')
    )

    found = []

    for entry in iterator:
        if not entry.is_file():
            continue

        if entry.suffix.lower() in EXTS:
            found.append(entry)

        elif recursive and is_archive(entry) and depth < 5:
            try:
                root = extract(entry)
                _origins[root] = entry

                found.extend(
                    find_fonts(root, True, depth + 1)
                )
            except Exception as e:
                print(
                    f'Skipping archive {entry}: {e}',
                    file=sys.stderr
                )

    return sorted(found, key=lambda p: str(p).lower())


def load(path, index=0):
    TTFont, _ = ensure(path.suffix.lower() == '.eot')

    if path.suffix.lower() == '.eot':
        from eot_tools import EOTFile

        return TTFont(
            io.BytesIO(EOTFile(str(path)).font_data)
        )

    if path.suffix.lower() in {'.ttc', '.otc'}:
        return TTFont(str(path), fontNumber=index)

    return TTFont(str(path))


def count(path):
    if path.suffix.lower() not in {'.ttc', '.otc'}:
        return 1

    _, Collection = ensure()

    collection = Collection(str(path), lazy=True)

    try:
        return len(collection.fonts)
    finally:
        collection.close()


def font_name(font, fallback):
    if 'name' in font:
        for nid in (4, 1, 6):
            for record in font['name'].names:
                if record.nameID == nid:
                    try:
                        name = record.toUnicode().strip()

                        if name:
                            return name

                    except Exception:
                        pass

    return fallback


def forge(source, target):
    exe = shutil.which('fontforge')

    if not exe:
        raise RuntimeError(
            'FontForge needs to be installed and on PATH '
            'for CFF/PostScript to real TTF conversion'
        )

    program = (
        'import fontforge,sys\n'
        'f=fontforge.open(sys.argv[1])\n'
        'try:\n'
        ' f.generate(sys.argv[2])\n'
        'finally:\n'
        ' f.close()\n'
    )

    with tempfile.TemporaryDirectory() as d:
        script = Path(d) / 'build.py'

        script.write_text(program, encoding='utf-8')

        subprocess.check_call([
            exe,
            '-script',
            str(script),
            str(source),
            str(target)
        ])


def safe_name(name):
    cleaned = ''.join(
        c if c.isalnum() or c in '._-' else '_'
        for c in name
    ).strip('._')

    while '__' in cleaned:
        cleaned = cleaned.replace('__', '_')

    return cleaned or 'font'


def convert(path, out_dir, woff2=True):
    out_dir.mkdir(parents=True, exist_ok=True)

    made = []
    total = count(path)
    suffix = path.suffix.lower()

    for index in range(total):
        font = load(path, index)

        fallback = path.stem if total == 1 else f'{path.stem}-{index}'
        stem = safe_name(font_name(font, fallback))

        cff = 'CFF ' in font

        wants_ttf = suffix != '.ttf'
        wants_woff2 = woff2 and suffix != '.woff2'

        if not wants_ttf and not wants_woff2:
            font.close()
            made.append(path)
            continue

        if (
            wants_ttf
            and cff
            and total == 1
            and suffix not in {'.ttc', '.otc'}
        ):
            font.close()

            target = out_dir / f'{stem}.ttf'

            forge(path, target)
            made.append(target)
            continue

        try:
            if wants_ttf:
                target = out_dir / f'{stem}.ttf'

                font.flavor = None
                font.save(str(target))
                made.append(target)

            if wants_woff2:
                compressed = out_dir / f'{stem}.woff2'

                font.flavor = 'woff2'
                font.save(str(compressed))
                made.append(compressed)

        finally:
            font.close()

    return made


def convert_all(fonts, out_dir, woff2=True):
    made = []

    for path in fonts:
        print(f'Converting {path}')

        try:
            made.extend(convert(path, out_dir, woff2))
        except Exception as e:
            print(f'  failed: {e}', file=sys.stderr)

    return made


def gallery(fonts, out_dir, text='The quick brown fox jumps over the lazy dog.'):
    out_dir.mkdir(parents=True, exist_ok=True)

    formats = {
        '.ttf': 'truetype',
        '.otf': 'opentype',
        '.woff': 'woff',
        '.woff2': 'woff2'
    }

    faces = []
    samples = []

    for index, path in enumerate(fonts):
        fmt = formats.get(path.suffix.lower())

        if not fmt:
            continue

        family = f'font-{index}'
        data = base64.b64encode(path.read_bytes()).decode('ascii')

        faces.append(
            '@font-face {'
            f" font-family: '{family}';"
            f' src: url(data:font/{fmt};base64,{data})'
            f" format('{fmt}');"
            ' }'
        )

        samples.append(
            '<section>'
            f'<h2>{html.escape(path.name)}</h2>'
            f'<p class="path">{html.escape(str(origin(path)))}</p>'
            f'<p style="font-family: \'{family}\'">{html.escape(text)}</p>'
            f'<p class="small" style="font-family: \'{family}\'">'
            '0123456789 ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz'
            '</p>'
            '</section>'
        )

    if not samples:
        raise RuntimeError('Nothing to show: no TTF/OTF/WOFF/WOFF2 fonts')

    page = (
        '<!doctype html><meta charset="utf-8">'
        '<title>Font gallery</title>'
        '<style>'
        + '\n'.join(faces)
        + '\nbody { font-family: sans-serif; margin: 2rem; }'
        'section { margin-bottom: 3rem; }'
        'h2 { font-size: 1rem; }'
        'p.path { font-size: .8rem; color: #666; margin: 0;'
        ' font-family: monospace; word-break: break-all; }'
        'p { font-size: 2rem; margin: .5rem 0; }'
        'p.small { font-size: 1.2rem; }'
        '</style>'
        + '\n'.join(samples)
    )

    target = out_dir / 'gallery.html'

    target.write_text(page, encoding='utf-8')

    return target


def view(fonts, out_dir):
    page = gallery(fonts, out_dir)

    print(f'Opening {page}')
    webbrowser.open(page.as_uri())

    return page


def pause():
    if sys.stdin.isatty():
        try:
            input('Press Enter to exit...')
        except EOFError:
            pass


def finish(code, interactive):
    if interactive:
        pause()

    return code


def pick(kind):
    try:
        from tkinter import Tk, filedialog
    except ImportError as e:
        raise RuntimeError(
            'Tkinter is required for the file picker. '
            'Pass font files or directories as arguments instead.'
        ) from e

    root = Tk()
    root.withdraw()

    try:
        if kind == 'file':
            selected = filedialog.askopenfilenames(
                title='Select font or archive files',
                filetypes=[
                    ('Fonts', ' '.join(f'*{e}' for e in sorted(EXTS))),
                    (
                        'Archives',
                        ' '.join(
                            f'*{e}'
                            for e in sorted(ARCHIVE_EXTS)
                        )
                    ),
                    ('All files', '*.*')
                ]
            )
        else:
            selected = filedialog.askdirectory(
                title='Select a font directory'
            )

            selected = [selected] if selected else []

    finally:
        root.destroy()

    return [Path(p) for p in selected]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        'paths',
        nargs='*',
        help='font files or directories'
    )
    parser.add_argument(
        '-f',
        '--file',
        action='store_true',
        help='pick font files in a file dialog'
    )
    parser.add_argument(
        '-d',
        '--dir',
        action='store_true',
        help='pick a font directory (default)'
    )
    parser.add_argument(
        '-r',
        '--recursive',
        action='store_true',
        help='search directories recursively'
    )
    parser.add_argument(
        '-o',
        '--output',
        default='font-output',
        help='output directory (default: %(default)s)'
    )
    parser.add_argument(
        '--no-woff2',
        action='store_true',
        help='only write TTF files'
    )

    args = parser.parse_args(argv)

    interactive = not args.paths

    if interactive:
        try:
            paths = pick('file' if args.file else 'dir')
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return finish(1, interactive)

        if not paths:
            print('Nothing selected.')
            return finish(1, interactive)
    else:
        paths = [Path(p) for p in args.paths]

    fonts = []

    for path in paths:
        try:
            fonts.extend(find_fonts(path, args.recursive))
        except FileNotFoundError:
            print(f'Skipping missing path: {path}', file=sys.stderr)

    if not fonts:
        print('No fonts found.')
        return finish(1, interactive)

    out_dir = Path(args.output).expanduser().resolve()
    woff2 = not args.no_woff2

    if not interactive:
        made = convert_all(fonts, out_dir, woff2)

        if made:
            view(made, out_dir)

        return 0 if made else 1

    print(f'{len(fonts)} font(s) selected:')

    for path in fonts:
        print(' ', path)

    try:
        answer = input('Convert or view? [c/v/q] ')
    except EOFError:
        answer = 'q'

    answer = answer.strip().lower()

    if answer.startswith('c'):
        made = convert_all(fonts, out_dir, woff2)

        if made:
            view(made, out_dir)
    elif answer.startswith('v'):
        try:
            view(fonts, out_dir)
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return finish(1, interactive)
    else:
        print('Nothing to do.')

    return finish(0, interactive)


if __name__ == '__main__':
    sys.exit(main())