@echo off
setlocal
set "KENSAKU_DATA_DIR=E:\tools\kensaku\data"
set "WEBVIEW2_USER_DATA_FOLDER=E:\tools\kensaku\webview2-data"
set "ORT_DYLIB_PATH=E:\tools\kensaku\onnxruntime.dll"
start "" "E:\tools\kensaku\kensaku.exe" %*
