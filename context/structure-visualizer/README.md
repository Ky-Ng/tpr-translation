# Structure Visualizer
In order to stay in tune with how the codebase is structured, the structure-visualizer.html shows each file as nodes and the relationship between files as edges.

Specifically, we think of each file in this codebase as a producer and consumer.

Clicking into each file shows each function and its classes, functions, and constants. Each function's signature is also shown for easy understanding of the contract between each of functions input/output mapping.

We use the structure visualization only for code within `src/` and `slurm/`

## How to update
Run the generator after any change to `src/` or `slurm/`, then reload `codebase-structure.html` (open it straight from disk; no server is needed):

```bash
python3 context/structure-visualizer/generate_structure.py
```

`structure.js` is generated; do not edit it by hand. The viewer, `codebase-structure.html`, reads it and needs no changes.

What the generator reads from the code: for every file listed in its `FILES` table that exists, the signatures, docstring summaries, docstring examples and imports. A listed file that does not exist yet is drawn as planned (dashed border), with the signatures given in the table; once the file is written, re-running the generator makes its box solid and uses its real signatures and imports.

What is maintained by hand, all inside `generate_structure.py`:

- `FILES`: one entry per file, with its column, its kind (`code`, `data` for data-only files such as the grammar and lexicon, `config`) and a one-paragraph description. Add an entry when you add a file.
- `GLOSSES`: a romanization and English gloss for every function or constant that shows Japanese. The generator stops and names the item if one is missing.
- `CONSTANT_NOTES`: a one-line note for module constants that have no docstring of their own.
- `ROWS` and `GROUPS`: the layout. Rows are stacked top to bottom; each group is a column in its row.

Status values: `exists` (the file is written), `stub` (the file or folder exists but is empty or unfinished), `planned` (designed in the "Code layout" section of `context/experiments/experiment_logs/exp01_olmo_en_ja_translation_baseline.md`, not written yet).

An edge `{from, to, kind}` means `from` imports (`import`) or reads (`reads`) `to`.

## Skill for agents
The project skill `.claude/skills/update-structure-visualizer/SKILL.md` describes how an agent refreshes this page: run the generator, fix the errors it names, update `FILES` and the other hand-kept tables when files change. It is the documented way for an agent to update the page.
