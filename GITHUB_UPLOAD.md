# GitHub Upload Notes

This folder is ready to become a GitHub repository, but this computer currently
does not have the GitHub CLI (`gh`) installed.

## One-Time Setup

Install GitHub CLI:

```bash
brew install gh
```

Log in:

```bash
gh auth login
```

Choose:

- GitHub.com
- HTTPS
- Authenticate with browser

## Create A Private GitHub Repository

From this project folder:

```bash
git init
git add .gitignore README.md LAB_DISTRIBUTION.md GITHUB_UPLOAD.md requirements.txt \
  linkam_t95_gui.py linkam_t95_rs232.py start_linkam_gui.bat \
  ETC-Linkam-T95-FTIR600-windows.spec ETC-Linkam-T95-FTIR600-macos.spec \
  build_macos_dmg.sh build_windows_exe.ps1 \
  etc_lab_icon.ico etc_lab_icon.icns etc_lab_logo_display.png \
  Flush-ETC-Lab-Logo-Transparent-Background-1024x242.png \
  "T95 Linkam Temperature Controller, hasbw5, hasgksspp07eh2a.html" \
  "T95 Linkam Temperature Controller, hasbw5, hasgksspp07eh2a_files"
git commit -m "Initial Linkam T95 FTIR600 controller"
gh repo create etc-linkam-t95-ftir600 --private --source . --remote origin --push
```

## Upload Packaged Apps As A Release

After building the current packages:

```bash
gh release create v2026.05.04-ftir600 \
  dist/ETC-Linkam-T95-FTIR600-macOS-arm64.dmg \
  --title "Internal FTIR600 build 2026-05-04" \
  --notes-file LAB_DISTRIBUTION.md
```

Add the Windows EXE only after rebuilding it on Windows from the current source:

```bash
gh release upload v2026.05.04-ftir600 dist/ETC-Linkam-T95-FTIR600.exe
```

Do not commit `dist/`, `build/`, `.venv-macos-build/`, generated `.csv` logs,
or packaged `.exe`/`.dmg` files to the repository.
