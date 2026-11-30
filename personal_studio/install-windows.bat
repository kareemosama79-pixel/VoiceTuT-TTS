@echo off
cd /d "%~dp0.."
py -3.10 -m venv .venv || goto fail
call .venv\Scripts\activate.bat || goto fail
python -m pip install --upgrade pip || goto fail
echo Select the PyTorch build appropriate for your GPU.
echo 1. CUDA 12.8 (RTX 50 series and compatible NVIDIA drivers)
echo 2. CUDA 12.1 (older NVIDIA GPUs)
echo 3. CPU (slow)
choice /C 123 /M "Select"
if errorlevel 3 goto cpu
if errorlevel 2 goto cuda121
python -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128 || goto fail
goto deps
:cuda121
python -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121 || goto fail
goto deps
:cpu
python -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu || goto fail
:deps
python -m pip install git+https://github.com/k2-fsa/OmniVoice.git || goto fail
python -m pip install -e ".[web]" || goto fail
echo Installation complete. Run start-windows.bat.
pause
exit /b 0
:fail
echo Installation failed. Check Python 3.10, Git, drivers and the errors above.
pause
exit /b 1
