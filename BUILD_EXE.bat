@echo off
setlocal
cd /d "%~dp0"
echo ==============================================
echo   NARAKA MIDI MASTER - WINDOWS BUILD
echo ==============================================
py -3 -m pip install --upgrade pip
if errorlevel 1 goto fail
py -3 -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
py -3 brand_assets.py
if errorlevel 1 goto fail
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name GiaCatLinh_Naraka_MIDI_Master --icon=assets\naraka.ico --add-data "assets\naraka.ico;assets" --hidden-import=brand_assets --hidden-import=mido --hidden-import=music_analysis --hidden-import=winmm_player --hidden-import=brand_assets --collect-all=mido app_favorite.py
if errorlevel 1 goto fail
echo.
echo BUILD OK: dist\GiaCatLinh_Naraka_MIDI_Master.exe
echo Playback on Windows uses the system MIDI output mapper.
echo Optional: FluidSynth + SF2/SF3 can be used as an alternate sound engine.
pause
exit /b 0
:fail
echo.
echo BUILD FAILED. Please keep the error log above.
pause
exit /b 1
