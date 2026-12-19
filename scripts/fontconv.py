#!/usr/bin/env python3
"""Convert fonts and font archives to TTF/WOFF2 and build a font gallery. Python 3.9+."""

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
_sources = {}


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


def source_label(path):
    path = Path(path).expanduser().resolve()

    if path.is_file():
        path = path.parent

    return path.name or 'font'


def make_monospace(font):
    if 'glyf' not in font or 'hmtx' not in font:
        return False

    cmap = font.getBestCmap() or {}
    hmtx = font['hmtx']
    glyf = font['glyf']

    widths = []

    for code in range(0x21, 0x7F):
        name = cmap.get(code)

        if name and name in hmtx.metrics:
            widths.append(hmtx.metrics[name][0])

    if not widths:
        widths = [
            advance for advance, _ in hmtx.metrics.values()
        ]

    target = max(widths)

    for name in font.getGlyphOrder():
        if name not in hmtx.metrics:
            continue

        glyph = glyf[name]

        if glyph.numberOfContours == 0:
            hmtx.metrics[name] = (target, hmtx.metrics[name][1])
            continue

        glyph.recalcBounds(glyf)

        dx = (target - (glyph.xMax - glyph.xMin)) // 2 - glyph.xMin

        if dx:
            if glyph.isComposite():
                for component in glyph.components:
                    component.x += dx
            else:
                glyph.coordinates.translate((dx, 0))

        glyph.recalcBounds(glyf)
        hmtx.metrics[name] = (target, glyph.xMin)

    if 'post' in font:
        font['post'].isFixedPitch = 1

    if 'name' in font:
        for record in font['name'].names:
            if record.nameID not in (1, 4, 6, 16):
                continue

            try:
                value = record.toUnicode()
            except Exception:
                continue

            if value.endswith('-monospace'):
                continue

            value = f'{value}-monospace'

            if record.nameID == 6:
                value = value.replace(' ', '')[:63]

            try:
                record.string = value.encode(record.getEncoding())
            except Exception:
                pass

    return True


def monospace_file(path):
    TTFont, _ = ensure()

    font = TTFont(str(path))

    try:
        if not make_monospace(font):
            return None

        stem = safe_name(font_name(font, path.stem))

        font.save(str(path))
    finally:
        font.close()

    if stem != path.stem:
        target = path.with_name(f'{stem}{path.suffix}')

        index = 1

        while target.exists():
            target = path.with_name(
                f'{stem}-{index}{path.suffix}'
            )
            index += 1

        shutil.move(str(path), str(target))
        path = target

    return path


def relocate(path, target_dir, suffix, stem):
    target_dir.mkdir(parents=True, exist_ok=True)

    target = target_dir / f'{stem}{suffix}'

    index = 1

    while target.exists():
        target = target_dir / f'{stem}-{index}{suffix}'
        index += 1

    try:
        shutil.move(str(path), str(target))
    except OSError as e:
        print(f'  could not rename {path.name}: {e}', file=sys.stderr)
        return path

    print(f'  renamed: {path.name} -> {target}')

    return target


def convert(path, out_dir, woff2=True, monospaced=False):
    out_dir.mkdir(parents=True, exist_ok=True)

    ttf_dir = out_dir / 'ttf'
    ttf_dir.mkdir(exist_ok=True)

    woff2_dir = out_dir / 'woff2'

    if woff2:
        woff2_dir.mkdir(exist_ok=True)

    made = []
    total = count(path)
    suffix = path.suffix.lower()

    for index in range(total):
        font = load(path, index)

        fallback = path.stem if total == 1 else f'{path.stem}-{index}'
        stem = safe_name(font_name(font, fallback))

        cff = 'CFF ' in font

        placeholders = placeholder_groups(font)
        codes = set(font.getBestCmap() or {})

        if incomplete(codes) or placeholders:
            font.close()
            detail = ''

            if placeholders:
                detail = f'; placeholder {", ".join(placeholders)}'

            print(
                f'  skipping incomplete font: {path.name} ({stem}{detail})',
                file=sys.stderr
            )

            if should_remove(codes, placeholders):
                remove_font(path)

            continue

        wants_ttf = suffix != '.ttf' or monospaced
        wants_woff2 = woff2 and (suffix != '.woff2' or monospaced)

        if monospaced and (wants_ttf or wants_woff2):
            if make_monospace(font):
                stem = safe_name(font_name(font, fallback))
            else:
                print(
                    '  monospace: TrueType outlines required, '
                    'converted as-is',
                    file=sys.stderr
                )

        written_same = (
            (suffix == '.ttf' and wants_ttf)
            or (suffix == '.woff2' and wants_woff2)
        )

        if not wants_ttf and not wants_woff2:
            font.close()

            if (
                suffix in {'.ttf', '.woff2'}
                and path.stem != stem
                and not written_same
            ):
                target_dir = ttf_dir if suffix == '.ttf' else woff2_dir

                target = relocate(path, target_dir, suffix, stem)

                made.append(target)
                _sources[target] = path
            else:
                made.append(path)

            continue

        if (
            wants_ttf
            and cff
            and total == 1
            and suffix not in {'.ttc', '.otc'}
        ):
            font.close()

            target = ttf_dir / f'{stem}.ttf'

            forge(path, target)

            if monospaced:
                renamed = monospace_file(target)

                if renamed is None:
                    print(
                        '  monospace: TrueType outlines required, '
                        'converted as-is',
                        file=sys.stderr
                    )
                else:
                    target = renamed

            made.append(target)
            _sources[target] = path
            continue

        try:
            if wants_ttf:
                target = ttf_dir / f'{stem}.ttf'

                font.flavor = None
                font.save(str(target))
                made.append(target)
                _sources[target] = path

            if wants_woff2:
                compressed = woff2_dir / f'{stem}.woff2'

                font.flavor = 'woff2'
                font.save(str(compressed))
                made.append(compressed)
                _sources[compressed] = path

        finally:
            font.close()

        if (
            suffix in {'.ttf', '.woff2'}
            and path.stem != stem
            and not written_same
        ):
            target_dir = ttf_dir if suffix == '.ttf' else woff2_dir

            target = relocate(path, target_dir, suffix, stem)

            made.append(target)
            _sources[target] = path

    return made


def convert_all(fonts, out_dir, woff2=True, monospaced=False):
    made = []

    for path in fonts:
        print(f'Converting {path}')

        try:
            made.extend(
                convert(path, out_dir, woff2, monospaced)
            )
        except Exception as e:
            print(f'  failed: {e}', file=sys.stderr)

    return made


DEMO_PUNCTUATION = '!"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~'


def charset(path):
    font = load(path)

    try:
        return set(font.getBestCmap() or {})
    finally:
        font.close()


def coverage_notes(codes):
    notes = []

    checks = [
        ('no digits', '0123456789'),
        ('no punctuation/symbols', DEMO_PUNCTUATION),
        ('no uppercase', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'),
        ('no lowercase', 'abcdefghijklmnopqrstuvwxyz')
    ]

    for label, chars in checks:
        if not set(map(ord, chars)) <= codes:
            notes.append(label)

    return notes


def snippet(text, codes):
    return ''.join(
        c for c in text
        if c.isspace() or ord(c) in codes
    )


def placeholder_groups(font):
    from fontTools.pens.recordingPen import RecordingPen

    cmap = font.getBestCmap() or {}
    glyphset = font.getGlyphSet()

    groups = {
        'digits': '0123456789',
        'uppercase': 'ABCDEFGHIJKLMNOPQRSTUVWXYZ',
        'lowercase': 'abcdefghijklmnopqrstuvwxyz',
        'punctuation': DEMO_PUNCTUATION
    }

    flagged = []

    for label, chars in groups.items():
        outlines = []

        for c in chars:
            name = cmap.get(ord(c))

            if name is None:
                outlines = None
                break

            try:
                pen = RecordingPen()
                glyphset[name].draw(pen)
                outlines.append(tuple(pen.value))
            except Exception:
                outlines = None
                break

        if outlines and len(set(outlines)) == 1:
            flagged.append(label)

    return flagged


def incomplete(codes):
    if not any(ord(c) in codes for c in '0123456789'):
        return True

    if not any(ord(c) in codes for c in DEMO_PUNCTUATION):
        return True

    return False


def should_remove(codes, placeholders):
    if incomplete(codes):
        return True

    flagged = set(placeholders)

    if flagged & {'digits', 'punctuation'}:
        return True

    return {'uppercase', 'lowercase'} <= flagged


def remove_font(path):
    if path.suffix.lower() in {'.ttc', '.otc'}:
        print(f'  kept font collection: {path}')
        return

    if _archive_root is not None:
        try:
            path.relative_to(_archive_root)
        except ValueError:
            pass
        else:
            print(f'  kept archive member: {path}')
            return

    try:
        path.unlink()
        print(f'  removed incomplete font: {path}')
    except OSError as e:
        print(f'  could not remove {path}: {e}', file=sys.stderr)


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

        codes = charset(path)
        notes = coverage_notes(codes)

        font = load(path)

        try:
            notes += [
                f'placeholder {label}'
                for label in placeholder_groups(font)
            ]
        finally:
            font.close()

        note = (
            f'<p class="note">Limited font: {", ".join(notes)}</p>'
            if notes
            else ''
        )

        big = snippet(text, codes)

        if not big.strip():
            big = snippet('AaBbCc 123', codes) or '(no Latin sample)'

        small = snippet(
            '0123456789 ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz',
            codes
        )

        source = _sources.get(path)

        if source is None:
            paths = (
                f'<p class="path">{html.escape(str(origin(path)))}</p>'
            )
        else:
            paths = (
                f'<p class="path">source: '
                f'{html.escape(str(origin(source)))}</p>'
                f'<p class="path">output: '
                f'{html.escape(str(path))}</p>'
            )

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
            f'{paths}'
            f'{note}'
            f'<p style="font-family: \'{family}\'">{html.escape(big)}</p>'
            f'<p class="small" style="font-family: \'{family}\'">'
            f'{html.escape(small)}'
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
        'p.note { font-size: .9rem; color: #b45309; margin: .3rem 0 0; }'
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
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            'examples:\n'
            '  fontconv -d -r            pick a directory, search it recursively\n'
            '  fontconv -f               pick font or archive files\n'
            '  fontconv fonts.zip -o out convert an archive into out/\n'
            '  fontconv -d               pick a directory (non-recursive)\n'
            '\n'
            'archives: .zip, .tar, .tar.gz/.tgz, .tar.bz2/.tbz2, .tar.xz/.txz\n'
            '\n'
            'converted files are written to <output>/ttf and <output>/woff2.\n'
            'fonts whose file name differs from their internal name are\n'
            'renamed to the internal name and moved into the matching folder.\n'
            '\n'
            'incomplete fonts (missing digits/punctuation or placeholder\n'
            'glyphs) are skipped and deleted when converting; fonts with only\n'
            'lowercase or only uppercase letters are kept, as are archive\n'
            'members and .ttc/.otc collections.\n'
            '\n'
            'with no paths the script is interactive: after picking it asks\n'
            'whether to convert or view the selected fonts.'
        )
    )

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
        default=None,
        help=(
            'output directory '
            '(default: font-output-<source dir name>)'
        )
    )
    parser.add_argument(
        '--no-woff2',
        action='store_true',
        help='only write TTF files'
    )
    parser.add_argument(
        '--monospace',
        action='store_true',
        help='force a uniform advance width (TrueType outlines)'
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

    if args.output:
        out_dir = Path(args.output).expanduser().resolve()
    else:
        out_dir = Path(
            f'font-output-{source_label(paths[0])}'
        ).resolve()

    woff2 = not args.no_woff2

    ask = interactive or sys.stdin.isatty()

    if not ask:
        made = convert_all(fonts, out_dir, woff2, args.monospace)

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
        made = convert_all(fonts, out_dir, woff2, args.monospace)

        if made:
            view(made, out_dir)
    elif answer.startswith('v'):
        try:
            view(fonts, out_dir)
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return finish(1, ask)
    else:
        print('Nothing to do.')

    return finish(0, ask)


if __name__ == '__main__':
    sys.exit(main())
