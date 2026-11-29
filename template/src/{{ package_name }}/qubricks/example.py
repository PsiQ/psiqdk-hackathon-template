"""A worked example, here to be replaced by your own qubricks.

Together these two show the pattern most PsiQDK code follows: a leaf qubrick that
lays down gates, and a composite that invokes it as a child. Both are parameterised
by register size, so the same object can be statevector-checked at three qubits and
resource-estimated at a size no simulator could reach.

Conventions worth keeping:

- Import from ``psiqdk.*``. The internal layout moves; this namespace does not.
- The constructor takes configuration and child qubricks; ``_compute`` takes the
  registers the qubrick acts on. Never pass registers to ``__init__``.
- A qubrick binds to a QPU by being applied to registers that live on that QPU.
- Gates are methods on the register (``flag.x(...)``), not on the QPU.
"""

from __future__ import annotations

from psiqdk.workbench import Qubits, Qubrick


class MarkAllOnes(Qubrick):
    """Flip ``flag`` if and only if every qubit of ``index`` is 1.

    A multi-controlled X. PsiQDK compiles the control condition into Toffolis and
    Gidney elbows, so this costs real magic states even though it reads like one
    gate: the resource estimate grows with the width of ``index``.
    """

    def _compute(self, index: Qubits, flag: Qubits) -> None:
        all_ones = (1 << index.num_qubits) - 1
        flag.x(1, cond=index.mask(all_ones))


class PhaseFlipAllOnes(Qubrick):
    """Apply a -1 phase to the all-ones basis state, leaving every other state alone.

    This is the oracle shape a Grover-style search is built from. It borrows an
    ancilla, marks it with a child qubrick, phases it, then uncomputes the mark so
    the ancilla returns clean and the net effect is a phase on ``index`` alone.

    The child is injected rather than hardcoded, so a cheaper or more specialised
    marker can be substituted without touching this class.
    """

    def __init__(self, marker: Qubrick | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.marker = marker if marker is not None else MarkAllOnes()

    def _compute(self, index: Qubits) -> None:
        flag = self.alloc_temp_qreg(1, "flag")
        self.marker.compute(index, flag)
        flag.z(1)
        self.marker.uncompute()
        self.release_temp_qubits(flag)
