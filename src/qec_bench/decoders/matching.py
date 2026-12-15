########################################################
# Description
########################################################
# Module for minimum-weight perfect matching decoder (PyMatching)
# decoding by hand without Sinter
########################################################


########################################################
# Imports, Settings, Constants
########################################################
from dataclasses import dataclass

import numpy as np
import pymatching
import stim

########################################################


@dataclass(frozen=True)
class DecodingResult:
    shots: int
    logical_errors: int  # decoder's prediction was wrong
    raw_flips: int  # observable flipped before any corrections

    @property
    def logical_error_rate(self) -> float:
        return self.logical_errors / self.shots

    @property
    def raw_flip_rate(self) -> float:
        return self.raw_flips / self.shots


def matcher_for(circuit: stim.Circuit) -> pymatching.Matching:
    """
    Build the matching graph from the circuit's detector error model.

    decompose_errors=True splits errors that flip more than two detectors
    (e.g. a Y error, which flips X and Z checks) into graph-like pieces,
    """
    dem = circuit.detector_error_model(decompose_errors=True)
    return pymatching.Matching.from_detector_error_model(dem)


def decode(
    circuit: stim.Circuit, shots: int, seed: int | None = None
) -> DecodingResult:
    """
    Sample shots noisy runs, decode each with PyMatching, count logical errors
    """
    matcher = matcher_for(circuit)
    sampler = circuit.compile_detector_sampler(seed=seed)
    detection_events, observable_flips = sampler.sample(
        shots, separate_observables=True
    )
    predictions = matcher.decode_batch(detection_events)
    wrong = np.any(predictions != observable_flips, axis=1)
    return DecodingResult(
        shots=shots,
        logical_errors=int(wrong.sum()),
        raw_flips=int(observable_flips.any(axis=1).sum()),
    )
