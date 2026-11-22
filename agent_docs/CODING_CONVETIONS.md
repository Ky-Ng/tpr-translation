# Coding Convetions 

Every function has a NumPy-style docstring: one-sentence summary first, then parameters
and return values with types, then an example with input and output. Tensor arguments
use jaxtyping, e.g. `def matmul(W: Float[Tensor, "dim1 dim2"], ...)`; jaxtyping may be
used elsewhere when it helps.