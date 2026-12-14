########################################################
# Description
########################################################
# Module for generating noise for surface code in Stim
# Our noise models are circuit -> circruit transformations
# The transform(s) walks a noiseless circuit step by step and inserts
# noise channels around each operation. The circuit itself
# is ignorant of the noise
########################################################


########################################################
# Imports, Settings, Constants
########################################################
from collections.abc import Iterable
from dataclasses import dataclass

import stim

SINGLE_QUBIT_CLIFFORDS = {"H", "S", "S_DAG", "SQRT_X", "SQRT_X_DAG", "X", "Y", "Z", "I"}
TWO_QUBIT_CLIFFORDS = {"CX", "CZ"}
RESETS = {"R"}
MEASUREMENTS = {"M"}
MEASURE_RESETS = {"MR"}
ANNOTATIONS = {"TICK", "DETECTOR", "OBSERVABLE_INCLUDE", "QUBIT_COORDS", "SHIFT_COORDS"}
########################################################


@dataclass(frozen=True)
class NoiseParams:
    """
    Error probabilities, labeled after the matching arguments of stim.Circuit.generated
    """

    after_clifford_depolarization: float
    before_round_data_depolarization: float
    before_measure_flip_probability: float
    after_reset_flip_probability: float = 0.0

    @classmethod
    def uniform(cls, p: float) -> "NoiseParams":
        """
        Uniform depolarizing noise. Every location gets the same probability p
        """
        return cls(p, p, p, p)


def add_noise(
    circuit: stim.Circuit, params: NoiseParams, data_qubits: Iterable[int]
) -> stim.Circuit:
    """
    Return a noisy copt of a noiseless circuit

    Noise locations are same as stim.Circuit.generated:
    - after each single-/two-qubit Clifford: DEPOLARIZE1 / DEPOLARIZE2
    - after each reset (including reset part of MR): X_ERROR
    - before each measurement (M or MR): X_Error
    - at the start of each round (right after first TICK following reset layer): DEPOLARIZE1 on data qubits
    """
    data_qubits = sorted(data_qubits)
    noisy = stim.Circuit()
    reset_since_last_tick = False

    for inst in circuit.flattened():
        name, targets = inst.name, inst.targets_copy()

        if name == "TICK":
            noisy.append(inst)
            if reset_since_last_tick:
                noisy.append(
                    "DEPOLARIZE1", data_qubits, params.before_round_data_depolarization
                )
                reset_since_last_tick = False
        elif name in SINGLE_QUBIT_CLIFFORDS:
            noisy.append(inst)
            noisy.append("DEPOLARIZE1", targets, params.after_clifford_depolarization)
        elif name in TWO_QUBIT_CLIFFORDS:
            noisy.append(inst)
            noisy.append("DEPOLARIZE2", targets, params.after_clifford_depolarization)
        elif name in RESETS:
            noisy.append(inst)
            noisy.append("X_ERROR", targets, params.after_reset_flip_probability)
            reset_since_last_tick = True
        elif name in MEASUREMENTS:
            noisy.append("X_ERROR", targets, params.before_measure_flip_probability)
            noisy.append(inst)
        elif name in MEASURE_RESETS:
            noisy.append("X_ERROR", targets, params.before_measure_flip_probability)
            noisy.append(inst)
            noisy.append("X_ERROR", targets, params.after_reset_flip_probability)
            reset_since_last_tick = True
        elif name in ANNOTATIONS:
            noisy.append(inst)
        else:
            # raise error rather than silently leave an operation noiseless
            raise ValueError(f"add_noise does not know how to handle {name!r}")
    return noisy
