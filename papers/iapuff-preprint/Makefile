# Build the preprint PDF (needs TeX Live with XeLaTeX and the TeX Gyre fonts).
main.pdf: main.tex abstract.tex body.tex references.tex $(wildcard figures/*.png)
	latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex

clean:
	latexmk -C main.tex

.PHONY: clean
