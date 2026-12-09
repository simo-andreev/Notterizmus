# Custom test fixtures

The golden files of the custom test formats
([docs/formats/custom-tests.md](../../../docs/formats/custom-tests.md)): the contract
between the app and the two Claude skills
([R37](../../../docs/requirements/R37-custom-tests.md), F6). Written 2026-12-09.

| Files | What they are |
|---|---|
| `replication.test.txt`, `replication.answers.txt`, `replication.results.txt` | The format doc's three examples, written out in full: one test, one attempt at it, and its rating |
| `mini.test.txt`, `mini.answers.txt`, `mini.results.txt` | A small test, attempt and rating. Every invalid file is one of them with one thing broken |
| `invalid/*.txt` | One file for each rule a reader checks |
| `invalid/expected.json` | The error each invalid file must raise |

All six valid files are in the form writers use: LF line endings, a line break at the
end, the parts in the documented order. The writer must reproduce
`replication.answers.txt` byte for byte from its attempt (R37, E3).

## expected.json

`cases` lists the invalid files:
- `file`: its name in `invalid/`;
- `line` and `question`: where the error points, or `null`;
- `reason`: the words of `TestFileError(reason, line, question)`;
- `message`: the error as shown, `Line 12, question 1: …`;
- `against`: for a results file that is valid on its own, the answers file it fails
  against, as `ntest.py check FILE --against mini.answers.txt` checks it.

`made_by_the_test` lists two errors whose files are too big to keep here: one over 5 MB,
and one with 201 questions. The tests build them as `make` describes.

Each file breaks one rule. Where that also stops a later check (a total can't be added up
without every score), the error is the first one met, in the order the format doc's
[Errors](../../../docs/formats/custom-tests.md#errors) gives.

The files were made with a one-off script from the format doc's examples. To add a rule,
add a file that breaks only that rule, and its entry in `expected.json`.
