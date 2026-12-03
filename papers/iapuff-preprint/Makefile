# Build the preprint PDF (needs TeX Live with XeLaTeX and the TeX Gyre fonts).
main.pdf: main.tex abstract.tex body.tex references.tex schematic.tex $(wildcard figures/*.png)
	latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex

# The version to post: no line numbers, the EarthArXiv header, and an error for any \tbc.
final: main.tex abstract.tex body.tex references.tex schematic.tex $(wildcard figures/*.png)
	latexmk -xelatex -interaction=nonstopmode -halt-on-error -jobname=main-final \
	  -usepretex='\def\finalbuild{}' main.tex

clean:
	latexmk -C main.tex
	latexmk -C -jobname=main-final main.tex

.PHONY: clean final
