########################################################
# Description
########################################################
# Module for generating quantum circuits in Stim
########################################################

########################################################
# Imports, Settings, Constants
########################################################
from typing import Literal

import stim

Convention = Literal["stim", "google"]
# CNOT order as offsets from an ancilla to its data qubits, one per layer,
# written in Stim coordinates (data at odd-odd, ancillas at even-even).
X_ORDER_STIM = ((1, 1), (-1, 1), (1, -1), (-1, -1))
Z_ORDER_STIM = ((1, 1), (1, -1), (-1, 1), (-1, -1))
########################################################


class RotatedSurfaceCode:
    """
    Class to generate a rotated surface code circuit in stim
    Input
    ---------
    distance: int, code distance of the rotated surface code
    """

    def __init__(self, distance: int, convention: Convention = "stim"):
        if distance < 3 or distance % 2 == 0:
            raise ValueError(f"distance must be an odd integer >= 3, got {distance}")
        if convention not in ("stim", "google"):
            raise ValueError(
                f"convention must be 'stim' or 'google', got {convention!r}"
            )
        self.distance = distance
        self.convention = convention

    def _convert(self, coords):
        """
        Map between conventions
        """
        if self.convention == "google":
            return coords
        d = self.distance
        return [(int(2 * d + 1 - 2 * x), int(2 * y - 1)) for x, y in coords]

    def _to_stim(self, coord):
        """
        Map (col, row) coordinates to Stim's convention:
        data at odd-odd, ancillas at even-even, mirrored left-right
        so the boundaries match stim.Circuit.generated.
        """
        x, y = coord
        return (int(2 * self.distance + 1 - 2 * x), int(2 * y - 1))

    def data_qubit_coords(self, stim_conv=True):
        """
        Generates the coordinates of the data qubits in the rotated surface code

        Output
        ---------
        coords: list of tuples, coordinates of the data qubits
        """
        coords = []
        for i in range(1, self.distance + 1):
            for j in range(1, self.distance + 1):
                coords.append((j, i))
        return self._convert(coords)

    def z_stab_coords(self, stim_conv=True):
        """
        Generates the coordinates of the anscilla qubits
        recording Z stabilizers in the rotated surface code

        Output
        ---------
        coords: list of tuples, coordinates of the Z stabilizers
        """
        coords = []
        for i in range(1, self.distance):
            for j in range(1, self.distance + 1, 2):
                if i % 2:
                    coords.append((j - 0.5, i + 0.5))
                else:
                    coords.append((j + 0.5, i + 0.5))
        return self._convert(coords)

    def x_stab_coords(self, stim_conv=True):
        """
        Generates the coordinates of the anscilla qubits
        recording X stabilizers in the rotated surface code

        Output
        ---------
        coords: list of tuples, coordinates of the X stabilizers
        """
        coords = []
        for i in range(1, self.distance + 2):
            for j in range(2, self.distance, 2):
                if i % 2:
                    coords.append((j + 0.5, i - 0.5))
                else:
                    coords.append((j - 0.5, i - 0.5))
        return self._convert(coords)

    def qubit_index_maker(self):
        """
        Generates a dictionary mapping the
        coordinates of the qubits to their
        index in the circuit

        Convention is:
        i. data qubits
        ii. X stabilizer qubits
        iii. Z stabilizer qubits

        Output
        ---------
        qubit_index_dict: dict, mapping of coordinates to qubit index
        """
        coords = self.data_qubit_coords() + self.x_stab_coords() + self.z_stab_coords()
        return {c: i for i, c in enumerate(coords)}

    def cnot_offsets(self, stabilizer_type: Literal["X", "Z"]):
        """
        Offsets from an ancilla to adjacent qubits, in CNOT-layer order,
        expressed in the chosen convention (same physical schedule in both).
        """
        stim_order = X_ORDER_STIM if stabilizer_type == "X" else Z_ORDER_STIM
        if self.convention == "stim":
            return stim_order
        # Inverse of the map in _convert: dx -> -dx/2 (mirror), dy -> dy/2.
        return tuple((-dx / 2, dy / 2) for dx, dy in stim_order)

    def rotated_surface_circuit(self):
        """
        Creates a stim circuit for the rotated surface code
        """
        coord_index_dict = self.qubit_index_maker()
        labeled_coords = ""
        for coord, index in coord_index_dict.items():
            labeled_coords += f"QUBIT_COORDS({','.join(map(str, coord))}) {index}\n"
        rotated_circuit = stim.Circuit(labeled_coords)
        return rotated_circuit

    def syndrome_round(self) -> stim.Circuit:
        """
        One round of stabilizer measurements. The order of operations is:
        1. H on X-stab anscilla
        2. 4 CNOT layers (anscilla is control for X, data is control for Z)
        3. H on X-stab anscilla

        Within a round, measurement order is X anscillas then Z anscillas
        """

        idx = self.qubit_index_maker()
        data = set(self.data_qubit_coords())
        x_coords = self.x_stab_coords()
        z_coords = self.z_stab_coords()
        x_anc = [idx[a] for a in x_coords]
        z_anc = [idx[a] for a in z_coords]
        x_off = self.cnot_offsets("X")
        z_off = self.cnot_offsets("Z")

        circuit = stim.Circuit()
        circuit.append("H", x_anc)
        circuit.append("TICK")
        for layer in range(4):
            targets = []
            # X stab checks: anscilla is control, data is target
            for a in x_coords:
                q = (a[0] + x_off[layer][0], a[1] + x_off[layer][1])
                if q in data:
                    targets += [idx[a], idx[q]]
            # Z stab checks: data is control, anscilla is target
            for a in z_coords:
                q = (a[0] + z_off[layer][0], a[1] + z_off[layer][1])
                if q in data:
                    targets += [idx[q], idx[a]]
            circuit.append("CX", targets)
            circuit.append("TICK")
        circuit.append("H", x_anc)
        circuit.append("TICK")
        circuit.append("MR", x_anc + z_anc)
        return circuit

    def logical_z_coords(self):
        """
        Data qubits whose Z operator product is a logical Z operator for the code.
        Any row works since they differ by Z stabilizers.
        We take the first row
        """
        data = self.data_qubit_coords()
        first_row = min(q[1] for q in data)
        return [q for q in data if q[1] == first_row]

    def memory_circuit(self, rounds: int) -> stim.Circuit:
        """
        Noiseless Z-basis memory experiment
        Measurements recorded per round: X ancillas, then Z ancillas
        At the very end: every data qubit, in data_qubit_coords() order, in the Z basis
        """
        idx = self.qubit_index_maker()
        data = self.data_qubit_coords()
        x_coords = self.x_stab_coords()
        z_coords = self.z_stab_coords()
        n_x, n_z, n_data = len(x_coords), len(z_coords), len(data)
        per_round = n_x + n_z
        check_coords = x_coords + z_coords

        circuit = stim.Circuit()
        for coord, i in idx.items():
            circuit.append("QUBIT_COORDS", [i], coord)
        circuit.append("R", sorted(idx.values()))
        circuit.append("TICK")

        one_round = self.syndrome_round()
        for r in range(rounds):
            if r > 0:
                # new time step: keeps MR and next round's H apart
                circuit.append("TICK")
            circuit += one_round
            for k, (x, y) in enumerate(check_coords):
                is_z_check = k >= n_x
                this = stim.target_rec(-per_round + k)
                if r == 0:
                    # Round 1 is sepcial: only Z checks are deterministic
                    # data starts in |00000..0>, this round instantiates code
                    if is_z_check:
                        circuit.append("DETECTOR", [this], (x, y, r))
                else:
                    # Later rounds: compare with the same check one roudn earlier
                    previous = stim.target_rec(-2 * per_round + k)
                    circuit.append("DETECTOR", [this, previous], (x, y, r))
        # final Z-basis measurement of all data qubits
        circuit.append("M", [idx[q] for q in data])
        data_rec = {q: stim.target_rec(-n_data + i) for i, q in enumerate(data)}

        # final detectors: rebuild each Z stab from data measurements.
        # compare with that Z ancilla's last measurement
        data_set = set(data)
        z_off = self.cnot_offsets("Z")
        for k, a in enumerate(z_coords):
            support = [(a[0] + dx, a[1] + dy) for dx, dy in z_off]
            recs = [data_rec[q] for q in support if q in data_set]
            last_amcilla = stim.target_rec(-n_data - n_z + k)
            circuit.append("DETECTOR", recs + [last_amcilla], (a[0], a[1], rounds))
        circuit.append(
            "OBSERVABLE_INCLUDE", [data_rec[q] for q in self.logical_z_coords()], 0
        )
        return circuit
