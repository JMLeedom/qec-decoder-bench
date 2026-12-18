########################################################
# Description
########################################################
# Module for generating noise for surface code in Stim
# Noise models are circuit -> circruit transformations
# The transforms walk a noiseless circuit step by step and insert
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


# ---------------------------------------------------------------------------
# SI1000 ("superconducting-inspired") noise
# Gidney, Newman, Fowler, Broughton, arXiv:2108.10457, Tables 1 and 2.
# Approximation: each CX is charged at the CZ rate (the paper's native gate is CZ).
# ---------------------------------------------------------------------------


def split_into_moments(circuit: stim.Circuit) -> list[stim.Circuit]:
    """
    Split a circuit at its TICKS
    """
    moments, current = [], stim.Circuit()
    for inst in circuit.flattened():
        if inst.name == "TICK":
            moments.append(current)
            current = stim.Circuit()
        else:
            current.append(inst)
    moments.append(current)
    return moments


def qubits_used(
    moment: stim.Circuit,
) -> set[int]:
    """
    determines qubits acted on by an operator (not identity) in this time set
    annotations omitted
    """
    used = set()
    for inst in moment:
        if inst.name in ANNOTATIONS:
            continue
        used |= {t.value for t in inst.targets_copy() if t.is_qubit_target}
    return used


def add_si1000_noise(circuit: stim.Circuit, p: float) -> stim.Circuit:
    """
    Returns a copy of a noiseless circuit with "SI1000 noise"
    of strength p, see arXiv:2108.10457
    Here though we charge CX with the CZ rate of that paper

    Details:
        Per operation:
            single-qubit Clifford -> DEPOLARIZE1(p/10) after
            two-qubit clifford -> DEPOLARIZE2(p) after
            reset (R, and R half of MR) -> X_ERROR(2P) after
            measurement (M,MR) -> X_ERROR(5p) before
        Per time step, on every wubit that does nothing:
            Idle -> DEPOLARIZE1(p/10)
            ResonatorIdle -> an extra DEPOLARIZE1(2p) if other qubits are measured or reset in that step
    """
    all_qubits = set(circuit.get_final_qubit_coordinates()) or set(
        range(circuit.num_qubits)
    )
    noisy = stim.Circuit()

    for k, moment in enumerate(split_into_moments(circuit)):
        if k > 0:
            noisy.append("TICK")
        measures_or_resets = False

        for inst in moment:
            name, targets = inst.name, inst.targets_copy()
            if name in SINGLE_QUBIT_CLIFFORDS:
                noisy.append(inst)
                noisy.append("DEPOLARIZE1", targets, p / 10)
            elif name in TWO_QUBIT_CLIFFORDS:
                noisy.append(inst)
                noisy.append("DEPOLARIZE2", targets, p)
            elif name in RESETS:
                noisy.append(inst)
                noisy.append("X_ERROR", targets, 2 * p)
                measures_or_resets = True
            elif name in MEASUREMENTS:
                noisy.append("X_ERROR", targets, 5 * p)
                noisy.append(inst)
                measures_or_resets = True
            elif name in MEASURE_RESETS:
                noisy.append("X_ERROR", targets, 5 * p)
                noisy.append(inst)
                noisy.append("X_ERROR", targets, 2 * p)
                measures_or_resets = True
            elif name in ANNOTATIONS:
                noisy.append(inst)
            else:
                raise ValueError(
                    f"add_si1000_noise does not know how to handle {name!r}"
                )

        idle = sorted(all_qubits - qubits_used(moment))
        if idle:
            noisy.append("DEPOLARIZE1", idle, p / 10)
            if measures_or_resets:
                noisy.append("DEPOLARIZE1", idle, 2 * p)
    return noisy
