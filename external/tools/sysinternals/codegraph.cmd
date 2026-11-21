@echo off
setlocal
set "CODEGRAPH_TELEMETRY=0"
set "CODEGRAPH_NO_UPDATE_CHECK=1"
set "CODEGRAPH_NO_DOWNLOAD=1"
"E:\tools\codegraph\current\node.exe" --liftoff-only --disable-warning=ExperimentalWarning --max-semi-space-size=16 "E:\tools\codegraph\current\lib\dist\bin\codegraph.js" %*
exit /b %ERRORLEVEL%
