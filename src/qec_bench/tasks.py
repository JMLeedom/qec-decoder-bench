########################################################
# Description
########################################################
# Module for sinter tasks
########################################################

########################################################
# Imports, Settings, Constants
########################################################
import sinter

from qec_bench.circuits import RotatedSurfaceCode
from qec_bench.noise import NoiseParams, add_noise, add_si1000_noise

########################################################


def noisy_circuit(noiseless_circuit, noise: str, p: float, data_qubits: list[int]):
    """
    Apply the named noise model at strength p
    """
    if noise == "uniform":
        return add_noise(noiseless_circuit, NoiseParams.uniform(p), data_qubits)
    if noise == "si1000":
        return add_si1000_noise(noiseless_circuit, p)
    raise ValueError(f"unknown noise model {noise!r} (expected 'uniform' or 'si1000')")


def make_tasks(
    distances: list[int], ps: list[float], noise: str = "uniform"
) -> list[sinter.Task]:
    """One sinter.Task per (d, p): a noisy Z-memory circuit with d rounds."""
    tasks = []
    for d in distances:
        code = RotatedSurfaceCode(d, "stim")
        idx = code.qubit_index_maker()
        data_qubits = [idx[q] for q in code.data_qubit_coords()]
        noiseless = code.memory_circuit(
            rounds=d
        )  # built once per d, reused for every p
        for p in ps:
            tasks.append(
                sinter.Task(
                    circuit=noisy_circuit(noiseless, noise, p, data_qubits),
                    json_metadata={"d": d, "r": d, "p": p, "noise": noise},
                )
            )
    return tasks
