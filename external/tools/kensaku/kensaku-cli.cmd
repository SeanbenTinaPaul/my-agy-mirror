@echo off
setlocal
set "KENSAKU_DATA_DIR=E:\tools\kensaku\data"
set "ORT_DYLIB_PATH=E:\tools\kensaku\onnxruntime.dll"
"E:\tools\kensaku\kensaku-cli.exe" %*
