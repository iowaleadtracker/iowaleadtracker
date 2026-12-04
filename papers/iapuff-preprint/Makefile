# Build the preprint PDF (needs TeX Live with XeLaTeX and the TeX Gyre fonts).
main.pdf: main.tex abstract.tex body.tex references.tex schematic.tex $(wildcard figures/*.png)
	latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex

# The version to post: no line numbers, the EarthArXiv header, and an error for any \tbc.
final: main-final.pdf
main-final.pdf: main.tex abstract.tex body.tex references.tex schematic.tex $(wildcard figures/*.png)
	latexmk -xelatex -interaction=nonstopmode -halt-on-error -jobname=main-final \
	  -usepretex='\def\finalbuild{}' main.tex

# Supplement S1, the change log, written from the site's own log.
supplement-log.tex: scripts/supplement.py ../../scenarios/iowa-aap-lead-azide/works_cited.py
	python3 scripts/supplement.py supplement-log.tex

supplement: supplement.pdf
supplement.pdf: supplement.tex supplement-log.tex
	latexmk -xelatex -interaction=nonstopmode -halt-on-error supplement.tex

# The file to post: the final paper with Supplement S1 after it, in one PDF (needs
# PyMuPDF: pip install pymupdf; it keeps the paper's links, which pdfunite drops).
eartharxiv: iapuff-eartharxiv.pdf
iapuff-eartharxiv.pdf: main-final.pdf supplement.pdf
	python3 -c 'import sys, pymupdf; d = pymupdf.open(sys.argv[1]); d.insert_pdf(pymupdf.open(sys.argv[2])); d.save(sys.argv[3], garbage=3, deflate=True)' main-final.pdf supplement.pdf $@

clean:
	latexmk -C main.tex
	latexmk -C -jobname=main-final main.tex
	latexmk -C supplement.tex
	latexmk -C -jobname=main-essoar main.tex
	rm -f supplement-log.tex iapuff-eartharxiv.pdf iapuff-essoar.pdf

# The file to post on ESS Open Archive: the final paper alone, naming that server, with
# the change log linked rather than appended.
essoar: iapuff-essoar.pdf
iapuff-essoar.pdf: main.tex abstract.tex body.tex references.tex schematic.tex $(wildcard figures/*.png)
	latexmk -xelatex -interaction=nonstopmode -halt-on-error -jobname=main-essoar \
	  -usepretex='\def\finalbuild{}\def\essoarbuild{}' main.tex
	cp main-essoar.pdf $@

.PHONY: clean final supplement eartharxiv essoar
