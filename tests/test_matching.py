import numpy as np
import pytest

from qec_bench.circuits import RotatedSurfaceCode
from qec_bench.decoders.matching import decode, matcher_for
from qec_bench.noise import NoiseParams, add_noise


def noisy_memory(d, rounds, p, convention="stim"):
    code = RotatedSurfaceCode(d, convention)
    idx = code.qubit_index_maker()
    data = [idx[q] for q in code.data_qubit_coords()]
    return add_noise(code.memory_circuit(rounds), NoiseParams.uniform(p), data)


@pytest.mark.parametrize("d", [3, 5])
def test_every_single_fault_is_corrected(d):
    """A distance-d code must correct any single fault: decode each one alone."""
    circuit = noisy_memory(d, rounds=d, p=0.001)
    dem = circuit.detector_error_model(decompose_errors=True).flattened()
    matcher = matcher_for(circuit)
    for inst in dem:
        if inst.type != "error":
            continue
        syndrome = np.zeros(dem.num_detectors, dtype=bool)
        flip = np.zeros(dem.num_observables, dtype=bool)
        for t in inst.targets_copy():
            if t.is_relative_detector_id():
                syndrome[t.val] ^= True
            elif t.is_logical_observable_id():
                flip[t.val] ^= True
        assert (matcher.decode(syndrome).astype(bool) == flip).all(), str(inst)


def test_decoding_beats_doing_nothing():
    result = decode(noisy_memory(3, 3, 0.005), shots=20_000, seed=0)
    assert result.logical_error_rate < result.raw_flip_rate / 2
