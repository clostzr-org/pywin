# Project conventions

## scripts/

- Every Python script in `scripts/` must have a `.cmd` wrapper with the same stem, so users can run it without typing the extension.
- Wrapper contents:

  ```bat
  @echo off
  py "%~dpn0.py" %*
  ```

- `.cmd` files use CRLF line endings (see `scripts/.gitattributes`).
