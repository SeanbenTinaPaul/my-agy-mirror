@echo off
:: === READY-TO-USE HANDOFF (Zero-Disk HF -> Google Drive) ===
:: 1) Coupled arrays  : hf-to-gdrive.cmd --models "org/repo" "hf download hf://org/repo-GGUF/file.gguf" --targets "gdrive:models/a" "gdrive:models/b"
:: 2) JSON manifest   : hf-to-gdrive.cmd --manifest couples.json [--dry-run | --verify-only]
:: 3) Interactive     : hf-to-gdrive.cmd -i --save-manifest couples.json
:: Cross-Rig / Secrets: Set HF_TOKEN for gated repos; never share rclone.conf or hf_to_gdrive_state.json; Desktop sync: sync-agy-harness.ps1 -Drive D:
setlocal
set "PY=C:\Python314\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -X utf8 -u "%~dp0hf_to_gdrive.py" %*
