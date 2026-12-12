#!/bin/sh
# Build report.pdf. Uses TeX Live from lab1/toolchain if no pdflatex is on PATH.
cd "$(dirname "$0")"
TL=../../lab1/toolchain/texlive/bin/x86_64-linux
command -v pdflatex >/dev/null || PATH=$TL:$PATH
mkdir -p figs && cp ../results/figs/*.pdf figs/
pdflatex -interaction=nonstopmode report.tex >/dev/null
bibtex report >/dev/null
pdflatex -interaction=nonstopmode report.tex >/dev/null
pdflatex -interaction=nonstopmode report.tex | grep -E "Output written|Error|Warning: (Citation|Reference)" 
