# PDF Reader

A simple PDF viewer built with PyQt6 and PyMuPDF. Open a PDF, browse pages via a thumbnail sidebar, navigate with Prev/Next or by typing a page number, and zoom in/out.

## Requirements

- Python 3.10+
- Dependencies in `requirements.txt` (PyQt6, PyMuPDF)

## Run from source

```
pip install -r requirements.txt
python main.py
```

## Features

- Open any PDF via file dialog (Ctrl+O)
- Thumbnail sidebar — click a page to jump to it
- Prev/Next navigation (Page Up/Down) and jump-to-page box
- Zoom in/out (Ctrl+/-)
- Exit from the toolbar or with Ctrl+Q

## Building a standalone executable

Executables are built with [PyInstaller](https://pyinstaller.org/) using the shared `pdfreader.spec`. PyInstaller cannot cross-compile, so build on the target OS (or under WSL for Linux).

**Windows:**
```
.\build.ps1
```
Produces `dist\PdfReader.exe`.

**Linux (or WSL):**
```
./build.sh
```
Produces `dist/PdfReader`.

The spec file excludes several heavy dependencies (pandas, matplotlib, onnxruntime, pygame, pyarrow, etc.) that PyMuPDF pulls in transitively but this app doesn't use, to keep the build size down.

## Project structure

```
main.py            Application source
requirements.txt   Runtime dependencies
pdfreader.spec      PyInstaller build spec
build.ps1           Windows build script
build.sh            Linux build script
dist/               Windows executable (after building)
dist-linux/         Linux executable (after building on WSL)
```

## License

The [MITNC-1.0 (MIT + NO CLAUDE)](LICENSE) license (`LicenseRef-MITNC-1.0`) applies only to original copyrightable material that flybfree owns or has authority to license. Third-party material, public-domain material, existing third-party license terms, attribution notices, and previously granted rights remain unaffected.

PyQt6, PyMuPDF, and other dependencies retain their own licenses; this license does not authorize distribution of a combined work contrary to those terms. Review dependency licensing before distributing bundled executables.
