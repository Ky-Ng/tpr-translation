# Publishing conventions: datasets, checkpoints, wandb, reports

Moved out of CLAUDE.md; CLAUDE.md links here. Everything on HuggingFace is public.

## HuggingFace account
Datasets and models go to the account `kylelovesllms`. Use `./data` and `./artifacts`
as staging before uploading.

## Datasets
- Stage under `./data`.
- Dataset collection name: `translation-syntax-datasets-<folder-name>`,
  e.g. `translation-syntax-datasets-en-ja-instructionfirst-capital`.

## Model checkpoints
- Stage under the experiment's `./artifacts` folder.
- Model collection name: `translation-syntax-<folder-name>-<STEPS>`,
  e.g. `translation-syntax-01_grammar_v1-gpt2-2l2h128d10ep256bsz3lr01drop-1000`.
- The JSON launch config of each run is saved in `./artifacts` and in the wandb config;
  the wandb config also carries the path to that file.

## Wandb
- Ask which Project a run goes into. One Project per experiment and step budget, named
  `<Experiment>-<Steps>`.
- `group` = model slug (e.g. `gpt2-2l4h256d`), `job_type` = `seed<N>`.
- The run config carries `n_layer`, `n_head`, `d_model`, `seed` so the UI can group by
  any combination (e.g. heads x seed).

## Reports
A finished run gets `Report-<Model>-<Dataset>-<Steps>.md` in the experiment's results
folder.
