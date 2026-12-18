# qec-decoder-bench
 
[![CI](https://github.com/JMLeedom/qec-decoder-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/JMLeedom/qec-decoder-bench/actions/workflows/ci.yml)

This repository contains a reproducible benchmark of the rotated surface code under circuit-level noise. Memory circuits are built by hand in [Stim](https://github.com/quantumlib/Stim), noise is added as a separate circuit transform, decoding uses [PyMatching](https://github.com/oscarhiggott/PyMatching), and threshold sweeps run with [Sinter](https://github.com/quantumlib/Stim/tree/main/glue/sample).

The hand-built circuits reproduce Stim's reference circuits exactly: their detector error models (every error mechanism and its probability) match for d=3 and 5. The repo then compares a uniform depolarizing noise model with SI1000, a noise model inspired by superconducting hardware.

## Results

![Threshold plot, uniform depolarizing noise](figures/uniform_depolarizing.png)

Z-basis memory experiment, d rounds, minimum-weight perfect matching (MWPM), uniform depolarizing noise:

- **Threshold $\approx 1.1\%$ per round**
- **Error suppression $\Lambda\approx 5$ at $p = 0.2\%$.** Each increase of the distance by 2 divides the logical error rate per round by about 5 (about 3.4 at p = 0.3%).
- **Slopes match the code distance.** On log–log axes the logical error rate scales roughly as p^((d+1)/2): about 2 for d = 3, about 4 for d = 7. So each code corrects errors up to its full distance.


![Uniform depolarizing vs SI1000](figures/noise_comparison.png)
 
Under SI1000 noise:
- **The threshold drops to $\sim 0.8\%$.**
- **At the same p, logical error rates are 3–6x higher**(at $p = 0.2–0.3\%$, about 3x at $d = 3$ to about 6x at $d = 7$), and the gap grows with distance.
- **The slopes are unchanged.** The code still corrects to its full distance; what changes is how much noise there is and where it sits.
 
The main cost comes from measurement (5p) and from data qubits idling while ancillas are measured (2p). A single "physical error rate" doesn't describe a device well: it matters *which* operations are noisy.


## How it works
 
```
RotatedSurfaceCode ──► memory_circuit(rounds) ──► noise transform ──► detector error model ──► PyMatching
   (layout)              (noiseless Stim circuit)    (uniform / SI1000)      (Stim)                  (MWPM)
                                                                                   └──── Sinter sweeps over (d, p) ──► data/*.csv ──► figures/*.png
```


### Circuit (`src/qec_bench/circuits.py`)
 
- **Layout.** A d × d grid of data qubits with (d² − 1)/2 X-type and (d² − 1)/2 Z-type checks, including the weight-2 checks on the boundary. Coordinates follow Stim's convention: data qubits at odd–odd points, ancillas at even–even. The Google Quantum AI course layout is available as an option (`convention="google"`).
- **Syndrome extraction.** Each round applies H on the X ancillas, then four CNOT layers, then H again, then measure-and-reset. X checks use an "N"-shaped CNOT order and Z checks a "Z"-shaped one. That ordering does two things:
  - every X/Z pair that shares data qubits measures validly
  - hook errors (one ancilla fault spreading to two data qubits) lie perpendicular to the logical operator of the same type, so they don't reduce the circuit-level distance
- **Detectors.**
  - Round 1: Z checks only, since the data starts in |0…0⟩.
  - Later rounds: each check compared with its value in the previous round.
  - End: each Z check rebuilt from the final data measurement and compared with its last ancilla outcome.
 
  That gives r(d² − 1) detectors in total.
- **Logical observable.** Logical Z, a row of data qubits.


### Noise models (`src/qec_bench/noise.py`)
 
Noise is a transform from a noiseless circuit to a noisy one; the circuit itself never contains noise. That means the same circuit can be reused for every noise model and every p, and each model can be checked on its own.
 
| Location | Uniform depolarizing | SI1000 |
|---|---|---|
| Two-qubit gate | DEPOLARIZE2(p) | DEPOLARIZE2(p) |
| Single-qubit gate | DEPOLARIZE1(p) | DEPOLARIZE1(p/10) |
| Reset | X_ERROR(p) | X_ERROR(2p) |
| Measurement | X_ERROR(p) before | X_ERROR(5p) before |
| Data qubits, start of each round | DEPOLARIZE1(p) | — |
| Idle qubit in a time step | — | DEPOLARIZE1(p/10) |
| Idle while others are measured/reset | — | + DEPOLARIZE1(2p) |
 
- **Uniform depolarizing** puts noise in the same places as `stim.Circuit.generated(...)`, so it can be tested against Stim exactly.
- **SI1000** follows Tables 1 and 2 of Gidney, Newman, Fowler and Broughton ([arXiv:2108.10457](https://arxiv.org/abs/2108.10457)). It works time step by time step (`TICK` to `TICK`) to find idle qubits.
 
**Approximation:** SI1000 assumes CZ as the native two-qubit gate. These circuits use CX, and each CX is charged at the CZ rate. That leaves out the two Hadamards (p/10 each) that turning a CX into a CZ would add, which is small next to the 2p and 5p terms.
 
### Decoding and sweeps
 
- **Decoder.** `decoders/matching.py` builds a PyMatching graph from the circuit's detector error model (with `decompose_errors=True`, so errors that flip more than two detectors are split into edges).
- **Sweep tasks.** `tasks.py` turns a sweep configuration into one `sinter.Task` per (d, p).
- **Running a sweep.** `scripts/collect.py` runs it with Sinter, stopping each point after a set number of logical errors or shots. Results go to `data/<name>.csv`, and an interrupted run resumes from that file.
- **Plotting.** `scripts/plot.py` converts per-shot rates to per-round rates, since a distance-d shot runs d rounds, and draws one panel per noise model.
 
## Validation
 
The test suite (`tests/`) runs in CI on every push. Its main checks:
 
- **Matches Stim exactly.** For d = 3 and 5, the hand-built circuit plus the uniform noise transform has the same detector error model as Stim's built-in noisy circuit: every error mechanism with the same probability. Detectors are matched by their (x, y, t) coordinates.
- **The noise transform alone matches Stim.** Applied to Stim's own noiseless circuit, it reproduces Stim's noisy circuit. Each noise location gets a different probability in this test, so a misplaced channel can't hide.
- **Detectors are deterministic.** Without noise, no detector or observable ever fires, and the detector count is r(d² − 1).
- **Every single fault is corrected.** Each error mechanism, decoded on its own, gives the right logical outcome (d = 3 and 5).
- **SI1000 keeps the circuit distance at d**, only adds noise (stripping it gives back the original circuit), and puts the 2p ResonatorIdle on exactly the data qubits during measurement.
 
## Reproduce
 
Requires [uv](https://docs.astral.sh/uv/).
 
```bash
git clone https://github.com/JMLeedom/qec-decoder-bench.git
cd qec-decoder-bench
uv sync
uv run pytest
 
# Re-plot from the committed data (no sampling needed)
uv run python scripts/plot.py data/uniform_depolarizing.csv data/si1000.csv --out figures/noise_comparison.png
 
# Or re-collect from scratch (a few minutes per sweep)
uv run python scripts/collect.py configs/uniform_depolarizing.toml
uv run python scripts/collect.py configs/si1000.toml
```
 
Each sweep (distances, physical error rates, noise model, decoder, stopping rules) is defined in a file in `configs/`.
 
## Repository layout
 
```
configs/            sweep definitions (.toml)
data/               Sinter results (.csv), committed so figures can be regenerated
figures/            plots
notebooks/          exploration only; never the source of truth
scripts/            collect.py, plot.py: the reproducible entry points
src/qec_bench/
    circuits.py     RotatedSurfaceCode: layout, syndrome round, memory circuit
    noise.py        uniform depolarizing and SI1000 transforms
    tasks.py        config → sinter.Task list
    decoders/       PyMatching adapter
tests/              pytest suite (run in CI)
```
 
## Limitations and next steps
 
- Only Z-basis memory experiments. X-basis memory is the mirror image and isn't implemented yet.
- Distances up to 7. Larger d would allow proper fits of Λ and threshold, with uncertainties.
- One decoder. Next: compare MWPM with other decoders, such as BP-OSD or belief-matching, and decoders that adapt to leakage, together with a leakage noise model.
- SI1000 uses CX charged at the CZ rate (see above). A version compiled to CZ would follow the paper exactly.
- Planned: an animation of syndromes, errors and matching corrections on the lattice, driven by sampled shots.