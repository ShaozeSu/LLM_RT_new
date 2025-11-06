@echo off
setlocal

REM Run the end-to-end pipeline
python -m LLM_RT_new.pipeline.run_all

endlocal

