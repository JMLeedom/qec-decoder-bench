import pytest

from qec_bench.circuits import RotatedSurfaceCode


@pytest.mark.parametrize("convention", ["stim", "google"])
@pytest.mark.parametrize("d", [3, 5])
def test_noiseless_syndromes(d, convention):
    code = RotatedSurfaceCode(d, convention)
    rounds = 3
    n_x = n_z = (d * d - 1) // 2
    per_round = n_x + n_z

    samples = code.memory_circuit(rounds).compile_sampler().sample(500)
    by_round = [samples[:, k * per_round : (k + 1) * per_round] for k in range(rounds)]

    # Round 1: Z checks are deterministic (all 0), X checks are random.
    assert not by_round[0][:, n_x:].any()
    assert 0.3 < by_round[0][:, :n_x].mean() < 0.7
    # Later rounds repeat the previous round exactly (no noise).
    for k in range(1, rounds):
        assert (by_round[k] == by_round[k - 1]).all()
