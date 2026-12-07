"""
Practice Tensor Product Representation hand written code

Part 1: Create TPRs through binding filler-role pairs and projecting into dmodel via W and b
Part 2: Write gradient descent loop to learn filler-roles (note: out of distribution filler-roles not generalized)
Part 3: Edit sentences filler-role pairs and find new closest TPR to be the edited pair!
"""

from dataclasses import dataclass
from itertools import combinations, product
from pprint import pp
import random

from torch import Tensor
from jaxtyping import Float
import torch
import torch.nn.functional as F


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
dfiller = 32
drole = 16
VERBOSE = True
# Setup
# Q is (drole, drole) with orthonormal rows and columns
torch.manual_seed(seed)
Q, _ = torch.linalg.qr(torch.randn(drole, drole))

# Part 1: Explicitly constructing activations from filler-roles
nouns = ["dog", "cat", "mouse", "sheep", "goose", "aardvark", "bird"]
theta_roles = ["agent", "patient"]

assert len(
    theta_roles) <= drole, "Roles must be <= drole so that the roles are orthonormal"

filler_mapping_truth: dict[str, Filler] = {
    noun: Filler(name=noun, vec=torch.randn((dfiller))) for noun in nouns
}

role_mapping_truth: dict[str, Role] = {
    t_role: Role(name=t_role, vec=Q[i]) for i, t_role in enumerate(theta_roles)
}

if VERBOSE:
    print("cosine similarity of roles:", [
        f"<{role1}, {role2}> = {torch.dot(F.normalize(role_mapping_truth[role1].vec, dim=0), F.normalize(role_mapping_truth[role2].vec, dim=0))}"
        for role1, role2 in combinations(theta_roles, 2)
    ])

W_truth = torch.randn((dmodel, drole*dfiller)) / (drole*dfiller)**0.5
b_truth = torch.randn((dmodel))


# Mapping filler role strings into TPR embeddings in dmodel
def make_tpr(
    filler_mapping: dict[str, Filler],
    role_mapping: dict[str, Role],
    W: Float[Tensor, "d_model fxr"],
    b: Float[Tensor, "d_model"],
    agent_name: str,
    patient_name: str,
) -> TPR:
    # Float[Tensor, "d_model"]:
    """
    Given an agent (e.g. "dog") and patient (e.g. "cat"), return the tpr embedding in d_model
    """
    def bind(filler: Filler, role: Role):
        return torch.outer(filler.vec, role.vec)

    agent_role = role_mapping["agent"]
    agent_filler = filler_mapping[agent_name]
    agent_tpr = bind(agent_filler, agent_role)

    patient_role = role_mapping["patient"]
    patient_filler = filler_mapping[patient_name]
    patient_tpr = bind(patient_filler, patient_role)

    sentence_embedding = W @ torch.flatten((agent_tpr + patient_tpr)) + b
    return TPR(
        name=f"{agent_name}_{patient_name}",
        filler_roles=[(agent_filler, agent_role),
                      (patient_filler, patient_role)],
        vec=sentence_embedding
    )


if VERBOSE:
    cat_chase_dog_tpr = make_tpr(
        filler_mapping=filler_mapping_truth,
        role_mapping=role_mapping_truth,
        W=W_truth,
        b=b_truth,
        agent_name="cat",
        patient_name="dog"
    )

    print("Made TPR embedding of AGENT: cat, PATIENT:dog")
    pp(cat_chase_dog_tpr)

# Decode TPR embedding into its symbolic filler roles and pairs

# def decode_tpr(
#     embedding: Float[Tensor, "d_model"],
#     role_name: str
# ) -> Filler:
#     """
#     Given an embedding in d_model and a role_name (e.g. "agent")
#     return the nearest Filler (e.g. "cat")
#     """

# Part 2: Learning TPRs
STEPS = 500
EVAL_STEPS = 50
PROPORTION_TRAINING_PAIRS = 0.8
TRAINING_SEED = seed + 1  # Make training seed different than ground truth seed
torch.manual_seed(TRAINING_SEED)
random.seed(TRAINING_SEED)

all_filler_role_pairs = [(role, noun)
                         for noun in nouns for role in theta_roles]
num_total_pairs = len(all_filler_role_pairs)
num_training_pairs = int(PROPORTION_TRAINING_PAIRS * num_total_pairs)
num_eval_pairs = num_total_pairs - num_training_pairs

# Generate train and eval guaranteeing that every filler is seen once in training and both roles are in eval
# The checks are a bit brittle for this type of setup but good enough for intuitions
while True:
    training_filler_role_pairs = random.sample(
        all_filler_role_pairs,
        k=num_training_pairs
    )

    eval_filler_role_pairs = list(
        filter(
            lambda pair: pair not in training_filler_role_pairs,
            all_filler_role_pairs
        )
    )

    training_filler_nouns = [noun for _, noun in training_filler_role_pairs]
    eval_roles = [role for role, _ in eval_filler_role_pairs]
    if set(nouns) == set(training_filler_nouns) and set(theta_roles) == set(eval_roles):
        print("Every noun must appear at least once as a filler")
        print("Withhold set must contain at both roles")
        break

filler_mapping_learn: dict[str, Filler] = {
    noun: Filler(name=noun, vec=torch.randn((dfiller))) for noun in nouns
}

role_mapping_learn: dict[str, Role] = {
    role: Role(name=role, vec=torch.randn(drole)) for role in theta_roles
}

W_learn = torch.randn((dmodel, drole*dfiller)) / (drole*dfiller)**0.5
b_learn = torch.randn((dmodel))

# Separate agent and patients to train
training_agent_filler_role_pairs = [
    (role, noun) for role, noun in training_filler_role_pairs if role == "agent"]
training_patient_filler_role_pairs = [
    (role, noun) for role, noun in training_filler_role_pairs if role == "patient"]

all_training_examples = [(agent_noun, patient_noun) for _, agent_noun in training_agent_filler_role_pairs for _,
                         patient_noun in training_patient_filler_role_pairs]

# Separate agents and patients to eval
all_agent_filler_role_pairs = [
    (role, noun) for role, noun in product(theta_roles, nouns) if role == "agent"]
all_patient_filler_role_pairs = [
    (role, noun) for role, noun in product(theta_roles, nouns) if role == "patient"]

all_examples = [(agent_noun, patient_noun) for _, agent_noun in all_agent_filler_role_pairs for _,
                patient_noun in all_patient_filler_role_pairs]

all_eval_examples = list(
    set(all_examples) - set(all_training_examples)
)

# Training loop
trainable_params = (
    [W_learn, b_learn]
    + [f.vec for f in filler_mapping_learn.values()]
    + [r.vec for r in role_mapping_learn.values()]
)

for p in trainable_params:
    p.requires_grad_()

optimizer = torch.optim.Adam(trainable_params, lr=1e-3)

for step in range(STEPS):
    # inference with Adam (batch_sz=1) for simplicity
    # _, agent_noun = random.choice(training_agent_filler_role_pairs)
    # _, patient_noun = random.choice(training_patient_filler_role_pairs)
    agent_noun, patient_noun = random.choice(all_training_examples)

    with torch.no_grad():
        target = make_tpr(
            filler_mapping_truth,
            role_mapping_truth,
            W_truth,
            b_truth,
            agent_name=agent_noun,
            patient_name=patient_noun
        ).vec

    pred = make_tpr(
        filler_mapping_learn,
        role_mapping_learn,
        W_learn,
        b_learn,
        agent_name=agent_noun,
        patient_name=patient_noun
    ).vec

    # Calculate Loss
    loss = ((pred-target) ** 2).mean()

    # Update parames
    optimizer.zero_grad()
    loss.backward()
    optimizer.step()

    # Print Evaluation
    if step % EVAL_STEPS == 0:
        train_loss = 0
        with torch.no_grad():
            for agent_noun, patient_noun in all_training_examples:
                target = make_tpr(
                    filler_mapping_truth,
                    role_mapping_truth,
                    W_truth,
                    b_truth,
                    agent_name=agent_noun,
                    patient_name=patient_noun
                ).vec

                pred = make_tpr(
                    filler_mapping_learn,
                    role_mapping_learn,
                    W_learn,
                    b_learn,
                    agent_name=agent_noun,
                    patient_name=patient_noun
                ).vec

                train_loss += ((pred-target) ** 2).mean()
        train_loss /= len(all_training_examples)
        print("Training loss: ", train_loss)

        eval_loss = 0
        with torch.no_grad():
            for agent_noun, patient_noun in all_eval_examples:
                target = make_tpr(
                    filler_mapping_truth,
                    role_mapping_truth,
                    W_truth,
                    b_truth,
                    agent_name=agent_noun,
                    patient_name=patient_noun
                ).vec

                pred = make_tpr(
                    filler_mapping_learn,
                    role_mapping_learn,
                    W_learn,
                    b_learn,
                    agent_name=agent_noun,
                    patient_name=patient_noun
                ).vec

                eval_loss += ((pred-target) ** 2).mean()

        eval_loss /= len(all_eval_examples)
        print("Eval loss: ", eval_loss)
        print("#" * 30)


# Part 3: Filler Replacement
def filler_replacement(
    W: Float[Tensor, "d_model fxr"],
    b: Float[Tensor, "d_model"],
    original_act: TPR,
    old: Filler,
    new: Filler,
    role: Role
) -> TPR:
    old_filler_role = W @ torch.flatten(torch.outer(old.vec, role.vec)) + b
    new_filler_role = W @ torch.flatten(torch.outer(new.vec, role.vec)) + b

    new_act = original_act.vec - old_filler_role + new_filler_role

    return TPR(
        name=f"{original_act.name} - <{role.name},{old.name}> + <{role.name},{new.name}>",
        filler_roles=original_act.filler_roles,
        vec=new_act
    )


if VERBOSE:
    print("New Filler Replacement with truth: expecting cat chase mouse to be the top")
    new_filler = filler_mapping_truth["mouse"]
    old_filler = filler_mapping_truth["dog"]
    role_to_edit = role_mapping_truth["patient"]

    edited = filler_replacement(
        W_truth, b_truth,
        original_act=cat_chase_dog_tpr,
        old=old_filler,
        new=new_filler, role=role_to_edit
    )
    # Find closest match

    dists = sorted(
        (
            torch.dist(edited.vec, make_tpr(filler_mapping_truth, role_mapping_truth,
                       W_truth, b_truth, agent_name=agent_noun, patient_name=patient_noun).vec),
            agent_noun,
            patient_noun
        ) for agent_noun, patient_noun in all_examples
    )

    pp(dists)

if VERBOSE:
    print("New Filler Replacement with learn: expecting bird chase dog to be top")
    new_filler = filler_mapping_learn["dog"]
    old_filler = filler_mapping_learn["mouse"]
    role_to_edit = role_mapping_learn["patient"]

    bird_chase_mouse_tpr = make_tpr(filler_mapping_learn, role_mapping_learn,
                       W_learn, b_learn, agent_name="bird", patient_name="mouse")

    edited = filler_replacement(
        W_learn, b_learn,
        original_act=bird_chase_mouse_tpr,
        old=old_filler,
        new=new_filler, role=role_to_edit
    )
    # Find closest match

    dists = sorted(
        (
            torch.dist(edited.vec, make_tpr(filler_mapping_learn, role_mapping_learn,
                       W_learn, b_learn, agent_name=agent_noun, patient_name=patient_noun).vec),
            agent_noun,
            patient_noun
        ) for agent_noun, patient_noun in all_examples
    )

    pp(dists)