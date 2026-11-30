
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%I in ("%~dp0.") do set "ROOT=%%~fI"

set "VS=%ROOT%\VapourSyth"
set "SITE=%VS%\Lib\site-packages"
set "MPV=%ROOT%\mpv.exe"
set "LOGS=%ROOT%\logs"

if not exist "%LOGS%" mkdir "%LOGS%"

set "VSSCRIPT_PATH=%SITE%\vapoursynth\vsscript.dll"

set "PYTHONHOME="
set "PYTHONPATH="

REM Portable Python and TensorRT DLL paths
set "PATH=%VS%;%VS%\Scripts;%SITE%;%SITE%\tensorrt_libs;%SITE%\nvidia\cuda_runtime\bin;%SITE%\nvidia\cublas\bin;%SITE%\nvidia\cudnn\bin;%SITE%\nvidia\nvjitlink\bin;%SITE%\vapoursynth\plugins\trt;%PATH%"

REM API4 plugins load from VapourSynth plugin directory.
REM Do not add old API3 vs-plugins folder.

if not exist "%VSSCRIPT_PATH%" (
    echo VSScript.dll not found
    pause
    exit /b 1
)

>"%LOGS%\launcher.log" echo VSSCRIPT_PATH=%VSSCRIPT_PATH%
>>"%LOGS%\launcher.log" echo PATH=%PATH%

echo Starting MPV with VapourSynth R82...
echo Logs: %LOGS%

if "%~1"=="" (
    "%MPV%" --idle=yes --force-window=yes --msg-level=all=debug --log-file="%LOGS%\mpv.log" >>"%LOGS%\console.log" 2>&1
) else (
    "%MPV%" --msg-level=all=debug --log-file="%LOGS%\mpv.log" %* >>"%LOGS%\console.log" 2>&1
)

echo MPV exit code: %ERRORLEVEL%
pause
