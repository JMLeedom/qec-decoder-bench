import pytest

from qec_bench.circuits import RotatedSurfaceCode
from qec_bench.noise import add_si1000_noise, qubits_used, split_into_moments


def si1000_memory(d, rounds, p, convention="stim"):
    return add_si1000_noise(RotatedSurfaceCode(d, convention).memory_circuit(rounds), p)


@pytest.mark.parametrize("convention", ["stim", "google"])
@pytest.mark.parametrize("d", [3, 5])
def test_circuit_distance_is_d(d, convention):
    """Extra noise locations must not create a shorter undetectable error."""
    circuit = si1000_memory(d, rounds=d, p=0.001, convention=convention)
    assert len(circuit.shortest_graphlike_error()) == d


def test_noiseless_structure_is_unchanged():
    """Removing the noise gives back the original circuit."""
    original = RotatedSurfaceCode(3, "stim").memory_circuit(3)
    assert add_si1000_noise(original, 0.001).without_noise() == original.flattened()


def test_no_qubit_is_used_twice_in_one_time_step():
    circuit = RotatedSurfaceCode(5, "stim").memory_circuit(3)
    for moment in split_into_moments(circuit):
        touched = []
        for inst in moment:
            if inst.name in {"DETECTOR", "OBSERVABLE_INCLUDE", "QUBIT_COORDS"}:
                continue
            touched += [t.value for t in inst.targets_copy() if t.is_qubit_target]
        # The last step holds the final MR (ancillas) and M (data): different qubits.
        assert len(touched) == len(set(touched)) == len(qubits_used(moment))


def test_data_qubits_get_resonator_idle_during_measurement():
    code = RotatedSurfaceCode(3, "stim")
    idx = code.qubit_index_maker()
    data = {idx[q] for q in code.data_qubit_coords()}
    p = 0.001
    noisy = add_si1000_noise(code.memory_circuit(2), p)
    moment = next(
        m
        for m in split_into_moments(noisy)
        if any(i.name == "MR" for i in m) and not any(i.name == "M" for i in m)
    )
    hit = {
        t.value
        for i in moment
        if i.name == "DEPOLARIZE1" and i.gate_args_copy() == [2 * p]
        for t in i.targets_copy()
    }
    assert hit == data
