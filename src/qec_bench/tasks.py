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
from qec_bench.noise import NoiseParams, add_noise

########################################################


def make_tasks(distances: list[int], ps: list[float]) -> list[sinter.Task]:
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
                    circuit=add_noise(noiseless, NoiseParams.uniform(p), data_qubits),
                    json_metadata={"d": d, "r": d, "p": p},
                )
            )
    return tasks
