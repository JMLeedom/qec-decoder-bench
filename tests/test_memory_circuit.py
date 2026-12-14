import pytest
import stim

from qec_bench.circuits import RotatedSurfaceCode


@pytest.mark.parametrize("convention", ["stim", "google"])
@pytest.mark.parametrize("d", [3, 5])
@pytest.mark.parametrize("rounds", [1, 3, 5])
def test_detector_count_matches_stim(d, rounds, convention):
    ours = RotatedSurfaceCode(d, convention).memory_circuit(rounds)
    theirs = stim.Circuit.generated(
        "surface_code:rotated_memory_z", distance=d, rounds=rounds
    )
    assert ours.num_detectors == theirs.num_detectors == rounds * (d * d - 1)
    assert ours.num_observables == 1


@pytest.mark.parametrize("convention", ["stim", "google"])
@pytest.mark.parametrize("d", [3, 5])
def test_noiseless_detectors_and_observable_never_fire(d, convention):
    circuit = RotatedSurfaceCode(d, convention).memory_circuit(rounds=3)
    # Raises if any detector or the observable is not deterministic.
    circuit.detector_error_model()
    dets, obs = circuit.compile_detector_sampler().sample(
        200, separate_observables=True
    )
    assert not dets.any()
    assert not obs.any()
