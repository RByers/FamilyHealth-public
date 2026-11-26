Offline tests for the scripts in `.agents/skills/` and `tools/fh.py`, and the synthetic genotype files and lab exports they use.

Run from the repo root: `nice -n 5 python3 -m unittest discover -s tests`. The tests make no
network requests. Every file in `fixtures/` is invented test data in a vendor's format, not a real
person's genotypes or results; never add real data here.
