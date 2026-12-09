# Chapter fixtures

`05 Replication.notz` is a small chapter for `notz_text.py`, the generator skill's script
that turns a chapter into a plain-text outline ([R37](../../../docs/requirements/R37-custom-tests.md),
S3). It has numbered items four levels deep, a bullet of each marker and one whose marker
this version doesn't know, nested bullets, bold and italic text, a table with a header, a
drawing with text in it (one piece deleted, one inside a shape), a drawing with none, an
empty bullet, and a block of a kind from a newer version.

`05 Replication.txt` is the outline `notz_text.py` must print for it, byte for byte.
