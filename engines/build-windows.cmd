@echo off
rem Builds the two speech engines with Vulkan, at the commits the measurements were made with.
rem   engines\build-windows.cmd <folder>
rem Needs: Git, CMake, Ninja, the Vulkan SDK, and Visual Studio 2022 (or its Build Tools) with the C++ workload.
setlocal
set ROOT=%~1
if "%ROOT%"=="" (echo usage: build-windows.cmd ^<folder^> & exit /b 1)
set TRANSCRIBE_COMMIT=adfc50210a3f026a655a3e19937d90ef2bf0728c
set NEMO_COMMIT=e790e463b2913cff9f989a3df224c587f14b4c5c

for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -property installationPath`) do set VS=%%i
if not defined VS (echo Visual Studio with C++ not found & exit /b 1)
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1

if not exist "%ROOT%" mkdir "%ROOT%"
cd /d "%ROOT%" || exit /b 1
if not exist transcribe.cpp git clone https://github.com/handy-computer/transcribe.cpp.git || exit /b 1
git -C transcribe.cpp fetch -q origin && git -C transcribe.cpp checkout -q %TRANSCRIBE_COMMIT% || exit /b 1
if not exist NeMo-Speech.cpp git clone https://github.com/NVIDIA/NeMo-Speech.cpp.git || exit /b 1
git -C NeMo-Speech.cpp fetch -q origin && git -C NeMo-Speech.cpp checkout -q %NEMO_COMMIT% || exit /b 1

cd /d "%ROOT%\transcribe.cpp"
cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DTRANSCRIBE_VULKAN=ON || exit /b 1
cmake --build build --config Release || exit /b 1

cd /d "%ROOT%\NeMo-Speech.cpp"
rem its own build script; output goes to build-vulkan\
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\build.ps1 -Backend vulkan -Speechlm -Http || exit /b 1

echo Built: %ROOT%\transcribe.cpp\build\bin\transcribe-cli.exe and %ROOT%\NeMo-Speech.cpp\build-vulkan\bin\nemo-speech.exe
