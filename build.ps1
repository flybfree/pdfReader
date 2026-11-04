# Builds the Windows executable: dist\PdfReader.exe
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm pdfreader.spec
