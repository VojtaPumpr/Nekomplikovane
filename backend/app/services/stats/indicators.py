"""Pure computation of the indicator table (no I/O, no FHIR).

Methodology of KZP / AHRQ (documentation/statistiky_vedeni.md, chapter 5):

* O_h  = observed rate of the group
* E_h  = mean predicted probability (logistic regression on age and sex)
* R_h  = O_h / E_h * alpha
* var(R_h) = (alpha / E_h)^2 * (1 / n_h)^2 * sum(p_j * (1 - p_j))
* 95 % CI = R_h +- 1.96 * sqrt(var(R_h))
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Sequence

Z95 = 1.96


# ---------------------------------------------------------------- logistic regression


@dataclass(slots=True)
class LogisticModel:
    """Logistic regression on (age, male) with standardized age. ``fitted`` False -> constant."""

    beta: list[float]
    age_mean: float
    age_sd: float
    fitted: bool

    def predict(self, age: float | None, male: bool | None) -> float:
        x = self._x(age, male)
        z = sum(b * v for b, v in zip(self.beta, x))
        return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))

    def _x(self, age: float | None, male: bool | None) -> list[float]:
        a = 0.0 if age is None or self.age_sd == 0 else (age - self.age_mean) / self.age_sd
        m = 0.5 if male is None else (1.0 if male else 0.0)
        return [1.0, a, m]


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting (tiny systems only)."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-12:
            raise ValueError("singular matrix")
        m[col], m[piv] = m[piv], m[col]
        for r in range(n):
            if r != col:
                f = m[r][col] / m[col][col]
                for c in range(col, n + 1):
                    m[r][c] -= f * m[col][c]
    return [m[i][n] / m[i][i] for i in range(n)]


def fit_logistic(
    ages: Sequence[float | None], males: Sequence[bool | None], y: Sequence[int], l2: float = 1.0, iters: int = 50
) -> LogisticModel:
    """Newton–Raphson (IRLS) with a small L2 penalty on the slopes (stable with few events).

    With no event or no survivor the model cannot be fitted: a constant model with the
    observed rate is returned (``fitted=False``) – E_h then equals alpha, i.e. no adjustment.
    """
    n = len(y)
    known = [a for a in ages if a is not None]
    mean = sum(known) / len(known) if known else 0.0
    sd = math.sqrt(sum((a - mean) ** 2 for a in known) / len(known)) if len(known) > 1 else 0.0
    events = sum(y)
    rate = events / n if n else 0.0
    if n == 0 or events == 0 or events == n:
        z = math.log(rate / (1 - rate)) if 0 < rate < 1 else (-30.0 if rate == 0 else 30.0)
        return LogisticModel([z, 0.0, 0.0], mean, sd, fitted=False)
    model = LogisticModel([math.log(rate / (1 - rate)), 0.0, 0.0], mean, sd, fitted=True)
    xs = [model._x(a, m) for a, m in zip(ages, males)]
    beta = model.beta
    for _ in range(iters):
        grad = [0.0, 0.0, 0.0]
        hess = [[0.0] * 3 for _ in range(3)]
        for x, yi in zip(xs, y):
            z = sum(b * v for b, v in zip(beta, x))
            p = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))
            w = p * (1 - p)
            for i in range(3):
                grad[i] += (yi - p) * x[i]
                for j in range(3):
                    hess[i][j] += w * x[i] * x[j]
        for i in (1, 2):  # penalty on slopes only
            grad[i] -= l2 * beta[i]
            hess[i][i] += l2
        try:
            step = _solve(hess, grad)
        except ValueError:
            break
        beta = [b + s for b, s in zip(beta, step)]
        if max(abs(s) for s in step) < 1e-8:
            break
    model.beta = beta
    return model


# ---------------------------------------------------------------- standardized rate


@dataclass(slots=True)
class StdRate:
    n: int
    observed: int
    crude: float | None
    expected: float | None
    value: float | None  # R_h
    ci_low: float | None
    ci_high: float | None


def standardized_rate(y: Sequence[int], p: Sequence[float], alpha: float) -> StdRate:
    """R_h = O_h / E_h * alpha with the KZP confidence interval."""
    n = len(y)
    if n == 0:
        return StdRate(0, 0, None, None, None, None, None)
    observed = sum(y)
    o = observed / n
    e = sum(p) / n
    if e <= 0:
        return StdRate(n, observed, o, e, None, None, None)
    r = o / e * alpha
    var = (alpha / e) ** 2 * (1 / n) ** 2 * sum(pj * (1 - pj) for pj in p)
    half = Z95 * math.sqrt(var)
    return StdRate(n, observed, o, e, r, r - half, r + half)


def signal(ci_low: float | None, ci_high: float | None, reference: float | None) -> str | None:
    """Traffic light of the portal: whole CI above reference red, below green, else orange."""
    if ci_low is None or ci_high is None or reference is None:
        return None
    if ci_low > reference:
        return "red"
    if ci_high < reference:
        return "green"
    return "orange"


# ---------------------------------------------------------------- Czech formatting


def fmt_num(x: float | None, digits: int = 2) -> str:
    if x is None:
        return "-"
    return f"{x:.{digits}f}".replace(".", ",")


def fmt_pct(x: float | None, count: int | None = None, digits: int = 2) -> str:
    if x is None:
        return "-"
    s = f"{fmt_num(x * 100, digits)} %"
    return f"{s} ({count})" if count is not None else s


def fmt_ci(lo: float | None, hi: float | None) -> str:
    if lo is None or hi is None:
        return "-"
    return f"{fmt_pct(max(lo, 0.0))}; {fmt_pct(hi)}"


def share(flags: Iterable[bool]) -> tuple[float | None, int, int]:
    """(rate, count, n) of True values."""
    values = list(flags)
    n = len(values)
    k = sum(1 for v in values if v)
    return (k / n if n else None), k, n


@dataclass(slots=True)
class Cell:
    text: str
    value: float | None = None
    count: int | None = None
    signal: str | None = None
    note: str | None = None

    def as_dict(self) -> dict:
        return {"text": self.text, "value": self.value, "count": self.count, "signal": self.signal, "note": self.note}


@dataclass(slots=True)
class Row:
    label: str
    kind: str  # reference | group | total
    n: int
    cells: dict[str, Cell] = field(default_factory=dict)
