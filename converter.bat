@echo off
REM Arraste um ou mais CSVs (ou uma pasta) para cima deste arquivo.
python "%~dp0csv_para_parquet.py" %*
pause
