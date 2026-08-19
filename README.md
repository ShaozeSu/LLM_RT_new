# LLM-based Radiology & Thyroid Analysis System

An intelligent breast and thyroid ultrasound report analysis system powered by large language models, with integrated retrieval-augmented generation (RAG).

## Features

- **Personalized RAG**: Retrieves relevant clinical guideline evidence from the original diagnosis and report text
- **Multi-model support**: Claude 3.5 Sonnet, DeepSeek-V3/R1, GPT-4o
- **Multi-organ support**: Breast and thyroid ultrasound report analysis

## Requirements

- Python 3.8+
- Dependencies listed in `requirements.txt`

## Setup

1. Set environment variables (API keys):

   ```bash
   # Windows CMD
   set ANTHROPIC_API_KEY=your_key
   set DEEPSEEK_API_KEY=your_key
   set OPENAI_API_KEY=your_key

   # Linux/Mac
   export ANTHROPIC_API_KEY=your_key
   export DEEPSEEK_API_KEY=your_key
   export OPENAI_API_KEY=your_key
   ```

2. Prepare the knowledge base: place clinical guideline files in the `guidelines/` or `knowledge_base/` directory

## Usage

### Run the full pipeline

```bash
# Windows
run_all.bat

# Linux/Mac
python pipeline/run_all.py
```

### Run prediction scripts individually

```bash
# Breast prediction
python code/code1/prediction_R.py

# Thyroid prediction
python code/code1/prediction_T.py
```

## Project structure

- `code/code1/` — Core prediction scripts (RAG integrated)
  - `prediction_R.py` — Main breast prediction script
  - `prediction_T.py` — Main thyroid prediction script
  - `prediction_*_other*.py` — Variant scripts
  - `prediction_*_onlyAUC.py` — AUC-only evaluation scripts
  - `rag_integration.py` — RAG integration module

- `pipeline/` — Unified pipeline scripts
  - `run_all.py` — Main pipeline entry point
  - `config.py` — Configuration

## Output

- Prediction results: `output/Breast/` and `output/Thyroid/`

## Notes

- All API keys are read from environment variables and are not hard-coded
- The RAG system is integrated into the main prediction workflow and automatically retrieves relevant evidence before LLM calls
- Ensure knowledge-base files are formatted correctly and support Chinese content retrieval

## License

TBD
