from collections import defaultdict

import pytest
import stim

from qec_bench.circuits import RotatedSurfaceCode
from qec_bench.noise import NoiseParams, add_noise

# Different value at each location, so a misplaced channel can't hide.
PARAMS = NoiseParams(
    after_clifford_depolarization=0.001,
    before_round_data_depolarization=0.002,
    before_measure_flip_probability=0.003,
    after_reset_flip_probability=0.004,
)
STIM_KWARGS = {
    "after_clifford_depolarization": PARAMS.after_clifford_depolarization,
    "before_round_data_depolarization": PARAMS.before_round_data_depolarization,
    "before_measure_flip_probability": PARAMS.before_measure_flip_probability,
    "after_reset_flip_probability": PARAMS.after_reset_flip_probability,
}


def dem_by_coords(circuit: stim.Circuit) -> dict:
    """Detector error model as {(detector coords, observables): probability}.

    Keying detectors by their (x, y, t) coordinates instead of their index lets
    us compare circuits whose detectors are declared in a different order.
    """
    dem = circuit.detector_error_model(decompose_errors=False).flattened()
    coords = {k: tuple(v) for k, v in dem.get_detector_coordinates().items()}
    errors = defaultdict(float)
    for inst in dem:
        if inst.type != "error":
            continue
        dets = frozenset(
            coords[t.val] for t in inst.targets_copy() if t.is_relative_detector_id()
        )
        obs = frozenset(
            t.val for t in inst.targets_copy() if t.is_logical_observable_id()
        )
        p = inst.args_copy()[0]
        q = errors[(dets, obs)]
        errors[(dets, obs)] = q * (1 - p) + p * (1 - q)  # combine independent errors
    return dict(errors)


def assert_dems_match(a: dict, b: dict):
    assert a.keys() == b.keys()
    for key, value in a.items():
        assert value == pytest.approx(b[key], rel=1e-9), key


def stim_data_qubits(circuit: stim.Circuit) -> list[int]:
    # In Stim's convention data qubits sit at odd-odd coordinates.
    return [
        q for q, (x, y) in circuit.get_final_qubit_coordinates().items() if x % 2 == 1
    ]


@pytest.mark.parametrize("d, rounds", [(3, 1), (3, 3), (5, 5)])
def test_transform_matches_stim_on_stims_circuit(d, rounds):
    """Our noise on Stim's noiseless circuit == Stim's own noisy circuit."""
    noiseless = stim.Circuit.generated(
        "surface_code:rotated_memory_z", distance=d, rounds=rounds
    )
    ours = add_noise(noiseless, PARAMS, stim_data_qubits(noiseless))
    theirs = stim.Circuit.generated(
        "surface_code:rotated_memory_z", distance=d, rounds=rounds, **STIM_KWARGS
    )
    assert_dems_match(dem_by_coords(ours), dem_by_coords(theirs))


@pytest.mark.parametrize("d, rounds", [(3, 1), (3, 3), (5, 5)])
def test_our_circuit_matches_stim(d, rounds):
    """Our hand-built circuit + our noise == Stim's noisy circuit (Stim convention)."""
    code = RotatedSurfaceCode(d, "stim")
    idx = code.qubit_index_maker()
    ours = add_noise(
        code.memory_circuit(rounds), PARAMS, [idx[q] for q in code.data_qubit_coords()]
    )
    theirs = stim.Circuit.generated(
        "surface_code:rotated_memory_z", distance=d, rounds=rounds, **STIM_KWARGS
    )
    assert_dems_match(dem_by_coords(ours), dem_by_coords(theirs))


def test_rejects_already_noisy_circuit():
    noisy = stim.Circuit.generated(
        "surface_code:rotated_memory_z", distance=3, rounds=1, **STIM_KWARGS
    )
    with pytest.raises(ValueError):
        add_noise(noisy, PARAMS, stim_data_qubits(noisy))
