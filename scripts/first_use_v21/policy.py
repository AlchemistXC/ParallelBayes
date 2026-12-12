"""Pure v2.1 first-use arithmetic. No calls to a target, timer, or sampler.

Use one device and kernel at a time. Keys are v2.1 inventory names. Durations
are synchronized seconds for all four chains together, including the five
single-round microbenchmarks. The caller binds evidence to code, device,
kernel, input digests and budget before invoking these functions. Only 1024-step
development cells calibrate the rule. Reusing their penalties elsewhere has
no coverage guarantee. Forced calibration uses predict(), bypassing screening.
"""

from dataclasses import dataclass
import math
from statistics import median

if __package__:
    from .inventory import CORNERS, GAUSSIAN, WINDOWS
else:
    from inventory import CORNERS, GAUSSIAN, WINDOWS

THRESHOLD = 1.10
RACE = ("sequential", "w8", "w32")


def _number(x, *, positive=False):
    if type(x) not in (int, float) or not math.isfinite(x) or x < 0 or (positive and x == 0):
        raise ValueError("invalid nonnegative number")
    return float(x)


def _cells(model):
    if model in GAUSSIAN:
        return CORNERS
    if model in ("logistic", "logistic_check", "logistic_formal"):
        return ("logistic",)
    if model in ("wells_proxy", "wells_check", "w1"):
        return ("wells_proxy",)
    raise ValueError("no calibration domain for model")


@dataclass(frozen=True)
class Costs:
    """A_N includes common startup and delivery. B is extra window setup."""

    retained: int
    shared_seconds: float
    setup_seconds: float
    sequential_step_seconds: float

    def __post_init__(self):
        if type(self.retained) is not int or self.retained not in (256, 1024, 4096):
            raise ValueError("invalid retention budget")
        _number(self.shared_seconds)
        _number(self.setup_seconds)
        _number(self.sequential_step_seconds, positive=True)
        _number(self.baseline, positive=True)

    @property
    def baseline(self):
        return self.shared_seconds + (self.retained + 512) * self.sequential_step_seconds

    @property
    def needs_probe(self):
        fixed = self.shared_seconds + self.setup_seconds
        return fixed == 0 or self.baseline / fixed > THRESHOLD


def fit_costs(model, retained, cells):
    """Per-cell medians of three (startup, delivery, extra setup, step) pairs.

    The budget is fixed across all cells. Gaussian interpolation uses raw
    dimension and row count. None means the policy must execute sequentially.
    """
    if model not in GAUSSIAN:
        if model in ("w1", "wells_check", "wells_proxy") and retained != 1024:
            return None
        if model in ("logistic", "logistic_check", "logistic_formal") and retained == 256:
            return None
        try:
            required = _cells(model)
        except ValueError:
            return None
        weights = {required[0]: 1.0}
    else:
        d, m = GAUSSIAN[model]
        x, y = (d - 8) / 120, (m - 256) / 65280
        if not 0 <= x <= 1 or not 0 <= y <= 1:
            return None
        weights = {
            name: (x if i == 128 else 1 - x) * (y if j == 65536 else 1 - y)
            for name in CORNERS
            for i, j in (GAUSSIAN[name],)
        }
    if set(cells) != set(weights):
        raise ValueError("missing or unexpected development cell")
    fit = {}
    for key, rows in cells.items():
        if len(rows) != 3 or any(len(row) != 4 for row in rows):
            raise ValueError("three paired costs required")
        fit[key] = [median(_number(x, positive=i == 3) for x in col) for i, col in enumerate(zip(*rows))]
    startup, delivery, extra, step = [
        math.fsum(weights[k] * fit[k][i] for k in weights) for i in range(4)
    ]
    return Costs(retained, startup + delivery, extra, step)


def calibrate(model, cells, *, fit_input_sha256s):
    """Return max(0, ninth of nine worst-window log errors) across required cells.

    Each cell is a sequence of nine (input_sha256, predicted, observed) records.
    The last two fields are complete five-arm dictionaries of positive speed
    ratios, with None for each failed prediction or delivery. Observed ratios
    use direct sequential time divided by the corresponding *preprobed* arm
    time. A failure yields +infinity. An absent arm or row is a protocol error.
    """
    required = _cells(model)
    if set(cells) != set(required):
        raise ValueError("calibrate all and only this family's development cells")
    seen = set()

    def register(identity):
        if (
            not isinstance(identity, str)
            or len(identity) != 64
            or identity in seen
            or any(c not in "0123456789abcdef" for c in identity)
        ):
            raise ValueError("invalid, reused or overlapping input digest")
        seen.add(identity)

    if len(fit_input_sha256s) != 3 * len(required):
        raise ValueError("three independent fitting inputs per cell required")
    for key in fit_input_sha256s:
        register(key)
    penalty = 0.0
    for records in cells.values():
        if len(records) != 9:
            raise ValueError("exactly nine calibration vectors required per cell")
        for identity, pred, obs in records:
            register(identity)
            if set(pred) != set(WINDOWS) or set(obs) != set(WINDOWS):
                raise ValueError("each input must account for all five windows")
            for w in WINDOWS:
                if pred[w] is None or obs[w] is None:
                    penalty = math.inf
                else:
                    penalty = max(
                        penalty,
                        math.log(_number(pred[w], positive=True))
                        - math.log(_number(obs[w], positive=True)),
                    )
    return penalty


def predict(costs, *, paid_seconds, sequential_64_seconds, rounds, round_seconds):
    """Predict all five speed ratios even during forced calibration.

    rounds contains the total iteration counts on the complete 64-step
    four-chain W8/W32 probes. round_seconds maps every arm to its measured
    one-round cost. paid_seconds covers the entire incremental measurement
    and selection expense once. Never supply the independent prediction run.
    """
    if set(rounds) != {"w8", "w32"} or set(round_seconds) != set(WINDOWS):
        raise ValueError("incomplete probe")
    paid = _number(paid_seconds, positive=True)
    length = costs.retained + 512
    seq = costs.shared_seconds + length * _number(sequential_64_seconds, positive=True) / 64
    anchors = []
    for w in ("w8", "w32"):
        if type(rounds[w]) is not int or rounds[w] < 64 // int(w[1:]):
            raise ValueError("invalid complete 64-step iteration count")
        anchors.append(math.log(64 / rounds[w]))
    results = {}
    for w in WINDOWS:
        width = int(w[1:])
        t = (math.log2(width) - 3) / 2
        p = min(width, math.exp((1 - t) * anchors[0] + t * anchors[1]))
        seconds = (
            costs.shared_seconds
            + costs.setup_seconds
            + paid
            + length / p * _number(round_seconds[w], positive=True)
        )
        results[w] = dict(
            progress=p,
            seconds=_number(seconds, positive=True),
            speedup=_number(seq / seconds, positive=True),
        )
    return seq, results


def first_use(costs, penalty, *, paid_seconds=None, **probe):
    """Screen before probing. If choice is None, measure and call again.

    For failed probes supply actual paid_seconds even if all other fields are
    missing. Failed attempts keep their expenses. This function predicts a
    single call, never replaces a measured end-to-end time with its prediction.
    """
    if costs is None:
        if paid_seconds is not None:
            raise ValueError("out-of-domain probes are not authorized")
        return dict(choice="sequential", reason="out_of_domain", paid_seconds=0.0)
    if paid_seconds is None:
        if probe:
            raise ValueError("probe measurements require paid_seconds")
        if costs.needs_probe:
            return dict(choice=None, reason="probe_required", paid_seconds=0.0)
        return dict(
            choice="sequential", reason="skip", paid_seconds=0.0, strategy_seconds=costs.baseline
        )
    paid = _number(paid_seconds, positive=True)
    try:
        seq, rows = predict(costs, paid_seconds=paid, **probe)
    except (ValueError, TypeError, OverflowError, ZeroDivisionError):
        return dict(
            choice="sequential",
            reason="failed_probe",
            paid_seconds=paid,
            strategy_seconds=costs.baseline + paid,
        )
    discount = 0.0 if penalty == math.inf else math.exp(-_number(penalty))
    for row in rows.values():
        row["score"] = row["speedup"] * discount
    best = max(WINDOWS, key=lambda w: rows[w]["score"])  # increasing widths break ties
    eligible = rows[best]["score"] > THRESHOLD
    return dict(
        choice=best if eligible else "sequential",
        reason="eligible" if eligible else "low_score",
        paid_seconds=paid,
        baseline_seconds=seq,
        windows=rows,
        strategy_seconds=rows[best]["seconds"] if eligible else seq + paid,
    )


def short_race(sample_seconds, *, paid_seconds):
    """Choose the shortest synchronized 64-step sample. Any failure falls back."""
    paid = _number(paid_seconds, positive=True)
    try:
        if set(sample_seconds) != set(RACE):
            raise ValueError("incomplete race")
        choice = min(RACE, key=lambda w: _number(sample_seconds[w], positive=True))
    except (ValueError, TypeError):
        return dict(choice="sequential", reason="failed_probe", paid_seconds=paid)
    return dict(choice=choice, reason="shortest_sample", paid_seconds=paid)
