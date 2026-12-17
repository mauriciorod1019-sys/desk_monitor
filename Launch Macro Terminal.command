#!/bin/zsh
cd ~/Documents/Projects/macro_terminal || exit 1
source .venv/bin/activate
python -m streamlit run app.py
