# Build the preprint PDF (needs TeX Live with XeLaTeX and the TeX Gyre fonts).
main.pdf: main.tex abstract.tex body.tex references.tex schematic.tex $(wildcard figures/*.png)
	latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex

# The version to post: no line numbers, the EarthArXiv header, and an error for any \tbc.
final: main.tex abstract.tex body.tex references.tex schematic.tex $(wildcard figures/*.png)
	latexmk -xelatex -interaction=nonstopmode -halt-on-error -jobname=main-final \
	  -usepretex='\def\finalbuild{}' main.tex

# Supplement S1, the change log, written from the site's own log.
supplement-log.tex: scripts/supplement.py ../../scenarios/iowa-aap-lead-azide/works_cited.py
	python3 scripts/supplement.py supplement-log.tex

supplement: supplement.pdf
supplement.pdf: supplement.tex supplement-log.tex
	latexmk -xelatex -interaction=nonstopmode -halt-on-error supplement.tex

clean:
	latexmk -C main.tex
	latexmk -C -jobname=main-final main.tex
	latexmk -C supplement.tex
	rm -f supplement-log.tex

.PHONY: clean final supplement
