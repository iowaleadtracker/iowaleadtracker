# Build the preprint PDF (needs TeX Live with XeLaTeX and the TeX Gyre fonts).
main.pdf: main.tex abstract.tex body.tex references.tex schematic.tex $(wildcard figures/*.png)
	latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex

# The version to post on ESS Open Archive: no line numbers, that server's header, the
# change log linked rather than appended, and an error for any \tbc.
final: main-final.pdf
main-final.pdf: main.tex abstract.tex body.tex references.tex schematic.tex $(wildcard figures/*.png)
	latexmk -xelatex -interaction=nonstopmode -halt-on-error -jobname=main-final \
	  -usepretex='\def\finalbuild{}' main.tex

# The same file under the name to upload.
essoar: iapuff-essoar.pdf
iapuff-essoar.pdf: main-final.pdf
	cp main-final.pdf $@

# Supplement S1, the change log as a separate PDF, written from the site's own log.
supplement-log.tex: scripts/supplement.py ../../scenarios/iowa-aap-lead-azide/works_cited.py
	python3 scripts/supplement.py supplement-log.tex

supplement: supplement.pdf
supplement.pdf: supplement.tex supplement-log.tex
	latexmk -xelatex -interaction=nonstopmode -halt-on-error supplement.tex

# arXiv takes LaTeX source, not a PDF made from it, and compiles it with pdfLaTeX:
# iapuff-arxiv-src.tar.gz is the file to upload, and iapuff-arxiv.pdf is the test
# compile of that same bundle, to check before uploading.
arxiv: iapuff-arxiv-src.tar.gz iapuff-arxiv.pdf
iapuff-arxiv-src.tar.gz: main.tex abstract.tex body.tex references.tex schematic.tex \
  scripts/arxiv.py $(wildcard figures/*.png)
	python3 scripts/arxiv.py arxiv-src
	tar -czf $@ -C arxiv-src .
iapuff-arxiv.pdf: iapuff-arxiv-src.tar.gz
	rm -rf arxiv-test && mkdir arxiv-test && tar -xzf $< -C arxiv-test
	cd arxiv-test && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
	cp arxiv-test/main.pdf $@

clean:
	latexmk -C main.tex
	latexmk -C -jobname=main-final main.tex
	latexmk -C supplement.tex
	rm -rf supplement-log.tex iapuff-essoar.pdf arxiv-src arxiv-test \
	  iapuff-arxiv-src.tar.gz iapuff-arxiv.pdf

.PHONY: clean final essoar supplement arxiv
