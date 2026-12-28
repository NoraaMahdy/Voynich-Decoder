@echo off
REM Voynich Visual Language Lab: full pipeline, from a clean clone to the last comparison.
REM   scripts\run_windows.bat            full run (compare-all walks all 27761 registry records)
REM   scripts\run_windows.bat --steps 50 quick smoke test (faster)
REM Needs internet once, for "pip install". Everything after that reads files shipped in the repo.
setlocal
cd /d "%~dp0.."
set STEPS=%*

echo == [1/5] python and virtualenv ==
python -V
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat

echo == [2/5] install requirements (needs internet) ==
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 goto fail

echo == [3/5] unit tests ==
python -m unittest discover -s tests -v
if errorlevel 1 goto fail

echo == [4/5] index the shipped corpora against the language registry ==
python -m voynichlab.cli index-corpora
if errorlevel 1 goto fail

echo == [5/5] compare: one language, then every language that ships text ==
python -m voynichlab.cli compare --language-id ell %STEPS%
if errorlevel 1 goto fail
python -m voynichlab.cli compare-all %STEPS%
if errorlevel 1 goto fail

echo == done: see data\language_registry\corpus_index.csv and results\all_languages\all_language_comparison_status.csv ==
goto end

:fail
echo FAILED: see the last command above.
exit /b 1

:end
endlocal
