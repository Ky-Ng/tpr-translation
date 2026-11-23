# Practice: hand-coding a TPR, a TPDN and constituent surgery

Implement everything in `src/intuition/practice_tpr.py`.

## Motivation
- Most of the code that will be written to run the TPR experiments will be written by coding agents
- What I would like is to gain an intuition of how to hand code an end to end TPDN
- The end goal is to reproduce the causal interventions on period encodings (Section 7.2 of `papers/EmergentSymbolicStructure2026.pdf`) and run follow-up experiments. The paper calls the TPDN "DISCOVER"; it is the same model.

## Task
The idea is to learn how to (1) create activations using a Tensor Product filler-role representation, (2) make the TPDN which learns filler and role vectors that reconstruct those activations, and (3) edit an activation by swapping one filler-role pair for another (constituent surgery).

The hidden state vector encodes a sentence "X chases Y". There are two roles (`agent`, `patient`) and three fillers (`dog`, `cat`, `bird`). Any filler can sit in either role, so there are 9 sentences:

|                  | patient: dog     | patient: cat     | patient: bird     |
| ---------------- | ---------------- | ---------------- | ----------------- |
| **agent: dog**   | dog chases dog   | dog chases cat   | dog chases bird   |
| **agent: cat**   | cat chases dog   | cat chases cat   | cat chases bird   |
| **agent: bird**  | bird chases dog  | bird chases cat  | bird chases bird  |

### Conventions
- A pair is always written filler first: `("dog", "agent")`, matching `filler_roles: list[tuple[Filler, Role]]` in the `TPR` dataclass and the order of $f_i \otimes r_i$.
- Symbolic structure is stored as names (`str`). Vectors live in the `Filler` and `Role` dataclasses. There will be two sets of vectors for the same names: the ground truth (Part 1) and the learned set (Part 2).
- Dimensions: `f = 8`, `r = 4`, `dmodel = 16`. `W` therefore compresses a 32-dimensional tensor product into 16 dimensions, as in the paper (400 into 64).

### Setup
- `torch` and `jaxtyping` are imported by `practice_tpr.py` but are not in `pyproject.toml` yet: `uv add torch jaxtyping`
- Run with `uv run python src/intuition/practice_tpr.py`
- Set `torch.manual_seed(0)` at the top so every run gives the same vectors

### Part 1: Explicitly Constructing Activations
1. explicitly set 5 vectors random but fixed, one for each filler and role
	1. `filler_mapping: dict[str, Filler]` where each `Filler.vec` is a `Float[Tensor, "f"]`
		1. e.g. `filler_mapping = {"dog": Filler("dog", torch.randn(f)), ...}`
	2. `role_mapping: dict[str, Role]` where each `Role.vec` is a `Float[Tensor, "r"]`
		1. e.g. `role_mapping = {"agent": Role("agent", torch.randn(r)), ...}`
2. explicitly set the projection matrix `W` size `[dmodel, f*r]`, and `b` size `[dmodel]`
	1. Scale `W` by `1 / sqrt(f*r)` so the activations are order 1
3. make a dictionary `sentences_to_filler_role_pairs` which is a map `str -> list[tuple[str,str]]` with all 9 sentences
	1. e.g. `sentences_to_filler_role_pairs = {"dog chases cat": [("dog", "agent"), ("cat", "patient")], ...}`
4. Write a function `lookup(filler_role_pairs: list[tuple[str,str]], filler_mapping, role_mapping) -> list[tuple[Filler, Role]]`
	1. This turns names into vectors. Part 2 calls it with the learned mappings instead.
5. Write a function `bind(filler: Filler, role: Role, W) -> Float[Tensor, "dmodel"]`
	1. The formula is $W vec(f \otimes r)$, with no bias
	2. `torch.outer(f, r)` has shape `[f, r]`. Any flattening order works as long as it is the same everywhere.
6. Write a function `make_tpr(filler_roles: list[tuple[Filler, Role]], W, b) -> Float[Tensor, "dmodel"]`
	1. The formula is $h = W vec(\sum_i f_i \otimes r_i) + b$
	2. Equivalently, $h = \sum_i$ `bind(f_i, r_i, W)` $+ b$. Check that both give the same vector.
7. Build `activations: dict[str, TPR]` holding the ground-truth `TPR` for all 9 sentences
8. Write a function `decode(h, filler_mapping, role_mapping, W, b) -> list[tuple[str,str]]`, the backwards problem
	1. Build a dictionary matrix `D` of shape `[dmodel, 6]` whose columns are `bind(filler, role, W)` for every one of the 3 x 2 bindings
	2. Solve `c = torch.linalg.pinv(D) @ (h - b)`. `c` is 1 for each binding used and 0 otherwise.
	3. Return the bindings where `c > 0.5`

#### Checks for Part 1
Write these as `assert`s.
1. Every activation has shape `[dmodel]`
2. Order matters: `dog chases cat` and `cat chases dog` are different vectors
3. Additivity: `dog chases bird == dog chases cat + bird chases bird - bird chases cat` (use `torch.allclose` with `atol=1e-4`)
4. Round trip: `decode(make_tpr(...))` returns the original pairs for all 9 sentences

### Part 2: Tensor Product Decomposition Networks
1. Let `training_activations: list[TPR]` = 6 of the 9 sentences
	1. Use `dog chases dog`, `dog chases cat`, `cat chases dog`, `cat chases bird`, `bird chases cat`, `bird chases bird`
	2. `assert` that every one of the 6 (filler, role) bindings appears in training. A random choice of 6 sentences fails this for 6 of the 84 possible splits.
2. Let `eval_activations: list[TPR]` = the remaining 3 sentences (`dog chases bird`, `cat chases cat`, `bird chases dog`)
3. Initialize random filler and role vectors; `filler_mapping_learned: dict[str, Filler]` and `role_mapping_learned: dict[str, Role]`, plus `W_learned` and `b_learned`
	1. Use a different seed from Part 1 so the learned vectors do not start at the answer
	2. Every learned tensor needs `requires_grad=True` and must be a leaf tensor (set `requires_grad_` after any scaling)
	3. Start with `f_learned = f` and `r_learned = r`
4. Use Stochastic Gradient Descent to learn the `fillers`, `roles`, `W`, and `b`
	1. The prediction for a training item is `make_tpr(lookup(pairs, filler_mapping_learned, role_mapping_learned), W_learned, b_learned)`
	2. The loss is the mean squared error between the prediction and the ground-truth `TPR.vec`, averaged over the training items
	3. Use `torch.optim.SGD` with `lr = 0.03` for 5000 steps, all 6 training items in every step
	4. Every 500 steps print the train MSE and the eval MSE (compute eval under `torch.no_grad()`)
	5. Every 500 steps also print the difference between the learned and true parameters: the norm of `learned - true` for the `dog` filler, the `agent` role, `W`, and `b`
5. After training, print one contrast in activation space, learned against true:
	1. `bind(dog, agent) - bind(bird, agent)` with the true parameters
	2. the same expression with the learned parameters
	3. the norm of their difference

#### Checks for Part 2
Numbers are from a reference run in float32 with the settings above. Yours will differ in detail but not in order of magnitude.
1. Train MSE falls from about 10 to about 1e-9 by step 1000 and levels off near 1e-12 (the float32 floor)
2. Eval MSE follows it down to the same order, although the TPDN never saw those 3 sentences
3. The parameter differences in step 4.5 do not go to zero. They end between about 3 and 6.
4. The contrast in step 5 matches: the difference has norm about 1e-6 while the contrast itself has norm about 6

#### Experiments for Part 2
Rerun training with one change at a time and record the final train and eval MSE.
1. `r_learned = 1`
	1. Reference run: train MSE stalls at about 0.35. `r_learned = 2` fits to about 1e-11.
2. Bag-of-words role scheme: give every filler the same single role `present`, so `dog chases cat` becomes `[("dog", "present"), ("cat", "present")]`
	1. Reference run: train MSE stalls at about 0.63
3. An unlinked training set: train on `dog chases dog`, `dog chases cat`, `cat chases dog`, `cat chases cat`, `bird chases bird` and evaluate on the other 4
	1. This set still contains all 6 bindings
	2. Reference run: train MSE reaches about 1e-13 while eval MSE stays at about 2.3

### Part 3: Constituent Surgery
This is Equation 3 of the paper: take an activation from the target, subtract the TPDN's vector for one filler-role pair, and add its vector for another. Here the ground truth from Part 1 plays the target model, and the learned parameters from Part 2 make the edits. Do all of Part 3 under `torch.no_grad()`.

1. Write a function `surgery(h, old: Filler, new: Filler, role: Role, W) -> Float[Tensor, "dmodel"]`
	1. The formula is $h' = h -$ `bind(old, role, W)` $+$ `bind(new, role, W)`
	2. Call it with the learned fillers, the learned roles and `W_learned`, never the true ones
2. Filler edits: for every sentence, every role and every replacement filler (36 edits in total)
	1. Take the ground-truth activation, e.g. `dog chases cat`
	2. Edit it, e.g. replace `dog` with `bird` in the `agent` role
	3. Compare to the ground-truth activation of the edited sentence, `bird chases cat`. Print the largest norm of the difference over all 36 edits.
	4. Check that `decode(h_edited, filler_mapping_learned, role_mapping_learned, W_learned, b_learned)` returns the edited pairs
3. Role edit: turn `dog chases cat` into `cat chases dog`
	1. Subtract `bind(dog, agent)` and `bind(cat, patient)`, add `bind(cat, agent)` and `bind(dog, patient)`
	2. Compare to the ground-truth `cat chases dog`
4. A target that is not an exact TPR: add noise `eps = 0.5 * torch.randn(dmodel)` to the ground-truth `dog chases cat` and repeat the edit from step 2
	1. Compute the residual `h_edited - (ground-truth bird chases cat)`
	2. Compare the residual to `eps`

#### Checks for Part 3
1. Filler edits: the largest error is about 1e-5, against distances of 4 to 9 between different sentences. `decode` is correct for all 36.
2. Role edit: the error is about 1e-5. Before the edit the two activations are about 7 apart.
3. Noise: the residual equals `eps` to about 1e-6

#### How Part 3 maps onto Section 7.2
| Toy | Paper |
| --- | --- |
| Ground-truth activations from Part 1 | z-scored LLM period encodings |
| Role scheme in `sentences_to_filler_role_pairs` | The hypothesized role scheme (bidirectional for lists, six clause roles for sentences) |
| Part 2 training | Training DISCOVER by MSE |
| `surgery` with learned parameters | Equation 3 |
| `decode`, or comparing to the true edited activation | The period-unpacking model, a trained Transformer that reads the sentence back out |
| Noise in step 4 | The part of the LLM encoding that the TPR does not explain |

The toy can compare against the true edited activation because it owns the generator. The paper cannot, so it measures whether the period-unpacking model outputs the edited sentence.

## Extra
- Near-orthogonality: draw 5 random unit vectors at dimension 4, 64 and 1024 and print the mean absolute cosine similarity between different vectors. The seed only makes this repeatable; the dimension is what makes the vectors nearly orthogonal. Reference run: 0.42, 0.10, 0.03, shrinking like $1/\sqrt{d}$.
- Unbinding: build the tensor before `W`, $T = f_{dog} \otimes r_{agent} + f_{cat} \otimes r_{patient}$, and ask what fills `agent`.
	- Self-unbinding: `T @ (r_agent / r_agent.dot(r_agent))`. Print its cosine similarity to `f_dog` for role dimension 2, 8, 64 and 512, averaged over many random draws. Reference run: 0.74, 0.95, 0.99, 1.00.
	- Dual unbinding: stack the roles as the columns of `R` and use the first row of `torch.linalg.pinv(R)` in place of `r_agent`. This returns `f_dog` exactly at every dimension.

## Questions
Answer these before opening the answers.
1. Part 1, check 3: why does additivity hold for any `W` and `b`?
2. Part 2, check 2: why does zero train loss force zero eval loss on this split?
3. Part 2, check 3: why do the learned parameters not converge to the true ones when the loss is zero?
4. Part 2, experiment 1: why can `r_learned = 1` not fit?
5. Part 2, experiment 2: which pairs of sentences can the bag-of-words scheme not tell apart?
6. Part 2, experiment 3: all 6 bindings are in training, so why does eval fail?
7. Part 3: why does surgery work with learned parameters that differ from the true ones?
8. Part 3, step 4: what does the noise result say about editing a real LLM activation, compared with replacing it by its TPR approximation?

<details>
<summary>Answers</summary>

1. `h = A(agent filler) + B(patient filler) + b`, where `A(x) = bind(x, agent)` and `B(y) = bind(y, patient)`. In `dog chases cat + bird chases bird - bird chases cat` the terms `A(bird)`, `B(cat)` and one `b` cancel, leaving `A(dog) + B(bird) + b`.
2. Any TPDN output is also of the form `A'(x) + B'(y) + b'`. Each eval sentence can be written as a sum and difference of training sentences as in answer 1, so if the TPDN matches the training activations it matches those combinations too.
3. For any invertible matrices `M` and `N`, replacing every filler `f` by `M f`, every role `r` by `N r` and `W` by `W (M ⊗ N)^-1` gives identical activations. A constant vector can also move between `b` and the bindings, because every sentence has exactly one agent and one patient. Only quantities that survive these changes are determined by the data, such as the contrast in step 5.
4. With one role dimension the roles are scalars `ρ_agent` and `ρ_patient`, so `A'(x) = ρ_agent W f_x` and `B'(x) = ρ_patient W f_x`. The two tables are forced to be multiples of each other, and the true `A` and `B` are not.
5. Swapped sentences: `dog chases cat` and `cat chases dog` get the same sum of bindings, so the same vector. That is three pairs out of the nine sentences.
6. The training sentences split into two groups that share no binding: the four `{dog, cat}` sentences and `bird chases bird`. Only `A(bird) + B(bird)` is pinned down, not `A(bird)` and `B(bird)` separately, so `dog chases bird` cannot be predicted. Covering every binding is enough only when the training sentences link all the bindings together.
7. The edit vector is `bind(new, role) - bind(old, role)`, a contrast of the kind in answer 3, so it is the same for every parameter set that fits the data. The bias never enters.
8. Surgery changes only the two bindings and leaves everything else in the vector untouched, including whatever the TPR does not model. Replacing the whole activation with the TPR approximation, as in Sections 5 and 6 of the paper, discards that remainder.

</details>
