# Practice Tensor Product Project

from dataclasses import dataclass

from torch import Tensor
from jaxtyping import Float
import torch

@dataclass
class Filler:
    name: str
    vec: Float[Tensor, "f"]

@dataclass
class Role:
    name: str
    vec: Float[Tensor, "r"]

@dataclass
class TPR:
    name: str
    filler_roles: list[tuple[Filler, Role]]
    vec: Float[Tensor, "dmodel"]

# Constants
seed = 42
dmodel = 64
dfiller = 4
drole = 32
torch.manual_seed(seed)

# Part 1: Explicitly constructing activations from filler-roles
nouns = ["dog", "cat", "mouse", "sheep", "goose", "aardvark", "bird"]
filler_mapping_truth: dict[str, Filler] = {
    noun: Filler(name=noun, vec=torch.rand((dfiller))) for noun in nouns
}



