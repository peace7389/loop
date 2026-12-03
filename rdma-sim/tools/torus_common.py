"""Shared coordinate/id conventions for the N-dimensional-torus experiment.

Node id layout (must match what the ns-3 scratch driver expects):

  - Switch nodes: ids 0 .. N-1, where N = prod(dims), row-major / mixed-radix:
        id(c0, c1, ..., c_{D-1}) = c0 + d0*(c1 + d1*(c2 + d2*(...)))
    i.e. dimension 0 varies fastest. Each switch sits at torus coordinate
    (c0, ..., c_{D-1}).
  - Host nodes: ids N .. 2N-1. Host N+i is the single host attached to
    switch i (one host per switch, per the experiment brief).

Both the topology generator and the flow-trace generator import this
module so the two files always agree on ids without needing a side-channel
coordinate file -- the ns-3 driver only needs the dimension sizes (written
into the topology file header) to recompute the same mapping.

Direction encoding (shared with the C++ driver and SwitchNode): for a
D-dimensional torus there are 2*D "move" directions plus one host direction.
Direction 2*d means "+1 step in dimension d"; direction 2*d+1 means "-1 step
in dimension d"; direction 2*D is the host-facing port. This generalizes the
original 3D PX=0/MX=1/PY=2/MY=3/PZ=4/MZ=5/HOST=6 encoding exactly (d=0 is X,
d=1 is Y, d=2 is Z).
"""

from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class Torus:
    dims: List[int]

    def __post_init__(self):
        if len(self.dims) < 1:
            raise ValueError("a torus needs at least one dimension")
        for i, k in enumerate(self.dims):
            if k < 3:
                raise ValueError(
                    f"dims[{i}]={k}: dimensions < 3 are degenerate (the two "
                    "wraparound directions collapse onto the same neighbor "
                    "and double the link between the same pair of nodes); "
                    "this experiment only uses k=4 and k=8"
                )

    # --- 3D convenience accessors (kept so existing 3D-only call sites that
    # read .kx/.ky/.kz keep working unchanged) ---
    @property
    def kx(self) -> int:
        return self.dims[0]

    @property
    def ky(self) -> int:
        return self.dims[1] if len(self.dims) > 1 else 1

    @property
    def kz(self) -> int:
        return self.dims[2] if len(self.dims) > 2 else 1

    @property
    def d(self) -> int:
        return len(self.dims)

    @property
    def n(self) -> int:
        p = 1
        for k in self.dims:
            p *= k
        return p

    def switch_id(self, coords) -> int:
        """coords: sequence of D integer coordinates (any length == self.d)."""
        if len(coords) != self.d:
            raise ValueError(f"expected {self.d} coordinates, got {len(coords)}")
        sid = 0
        mult = 1
        for c, k in zip(coords, self.dims):
            sid += (c % k) * mult
            mult *= k
        return sid

    def switch_id_xyz(self, x: int, y: int = 0, z: int = 0) -> int:
        """Back-compat 3-arg form for existing 3D call sites."""
        coords = [x, y, z][: self.d] if self.d <= 3 else [x, y, z] + [0] * (self.d - 3)
        return self.switch_id(coords)

    def coords(self, switch_id: int) -> List[int]:
        if not (0 <= switch_id < self.n):
            raise ValueError(f"switch id {switch_id} out of range [0, {self.n})")
        out = []
        rem = switch_id
        for k in self.dims:
            out.append(rem % k)
            rem //= k
        return out

    def host_id(self, switch_id: int) -> int:
        return self.n + switch_id

    def switch_of_host(self, host_id: int) -> int:
        return host_id - self.n

    def min_offset(self, a: int, b: int, k: int) -> int:
        """Signed minimal offset to go from a to b along a ring of size k.

        Positive means "increasing" direction is shorter (or tied).
        On an even k with |delta| == k/2, both directions are minimal;
        this returns the positive one and callers are responsible for
        their own tie-break policy (flow hash, randomized, etc.) if they
        need to choose between the two.
        """
        delta = (b - a) % k
        if delta > k - delta:
            return delta - k
        return delta

    def minimal_hops(self, src_switch: int, dst_switch: int) -> int:
        sc = self.coords(src_switch)
        dc = self.coords(dst_switch)
        total = 0
        for a, b, k in zip(sc, dc, self.dims):
            total += abs(self.min_offset(a, b, k))
        return total


def recommended_flow_size_bytes(link_rate_gbps: float, rtt_ns: float, rtt_multiple: float = 50.0) -> int:
    """Smallest flow size (bytes) so that size/rate >= rtt_multiple * RTT.

    Matches the brief's "flow durations should be at least 50x RTT" rule of
    thumb. Callers may override with an explicit --size-bytes.
    """
    rate_Bps = link_rate_gbps * 1e9 / 8.0
    rtt_s = rtt_ns * 1e-9
    return int(rate_Bps * rtt_s * rtt_multiple)
