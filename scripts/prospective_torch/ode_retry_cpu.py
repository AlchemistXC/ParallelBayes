"""CPU ODE feasibility: bounded adaptive solves with audited retry outcomes."""
from dataclasses import dataclass
import time

import numpy as np
from scipy.integrate import solve_ivp


@dataclass(frozen=True)
class SolveAttempt:
    method: str
    max_rhs: int


# Tolerances stay identical across the primary, larger-budget retry and fallback.
ATTEMPTS = (SolveAttempt('DOP853', 1024), SolveAttempt('DOP853', 8192), SolveAttempt('RK45', 16384))
RTOL, ATOL = 2e-11, 2e-13
TIMES = np.arange(21, dtype=np.float64)


class OdeFailure(FloatingPointError):
    def __init__(self, attempts):
        self.attempts = attempts
        super().__init__('All bounded ODE attempts failed')


class BudgetExhausted(FloatingPointError):
    pass


def rhs_factory(q, limit):
    with np.errstate(over='raise', invalid='raise'):
        alpha,beta,gamma,delta = np.exp(q[:4])
    if np.any(np.array([alpha,beta,gamma,delta])==0):
        raise FloatingPointError('rate underflow in log coordinates')
    calls = 0

    def rhs(_, y):
        nonlocal calls
        if calls == limit:
            raise BudgetExhausted('RHS evaluation allowance exhausted')
        calls += 1
        # Sensitivities are w.r.t. the four log rates and two initial log populations.
        prey = delta*np.exp(y[0])
        predator = beta*np.exp(y[1])
        out = np.empty(14,dtype=np.float64)
        out[0], out[1] = alpha-predator, prey-gamma
        out[2:8] = -predator*y[8:14]
        out[8:14] = prey*y[2:8]
        out[2] += alpha
        out[3] -= predator
        out[10] -= gamma
        out[11] += prey
        return out

    return rhs, lambda:calls


def solve(q, attempts=ATTEMPTS):
    q = np.asarray(q,dtype=np.float64)
    if q.shape!=(8,) or not np.isfinite(q).all():
        raise ValueError('ODE coordinates must be eight finite log values')
    if not attempts or any(p.method not in ('DOP853','RK45') or p.max_rhs<1 for p in attempts):
        raise ValueError('Invalid bounded solver attempts')
    initial = np.zeros(14,dtype=np.float64)
    initial[:2] = q[4:6]
    initial[6],initial[13] = 1.,1.
    evidence = []
    for spec in attempts:
        started = time.perf_counter()
        row = dict(method=spec.method,max_rhs=spec.max_rhs,rtol=RTOL,atol=ATOL)
        count = lambda:0
        try:
            rhs,count = rhs_factory(q,spec.max_rhs)
            with np.errstate(over='raise',invalid='raise',divide='raise'):
                result = solve_ivp(rhs,(0.,20.),initial,method=spec.method,t_eval=TIMES,rtol=RTOL,atol=ATOL)
            if not result.success or result.y.shape!=(14,21) or not np.isfinite(result.y).all():
                raise FloatingPointError(result.message)
            evidence.append(dict(row,status='completed',rhs=count(),seconds=time.perf_counter()-started))
            return result.y[:2].T,result.y[2:].T.reshape(21,2,6),evidence
        except (ValueError,FloatingPointError) as error:
            evidence.append(dict(row,status='failed',error_type=type(error).__name__,reason=str(error),
                                 rhs=count(),seconds=time.perf_counter()-started))
    raise OdeFailure(evidence)


def value_gradient(q, observations, center, prior_scale, attempts=ATTEMPTS):
    states,sensitivities,rows = solve(q,attempts)
    with np.errstate(over='raise', invalid='raise',divide='raise'):
        residual = observations-states
        weight = np.exp(-2*q[6:])
        if (weight==0).any():
            raise FloatingPointError('likelihood precision underflow')
        squares = residual**2*weight
        prior = (q-center)/prior_scale
        value = -.5*squares.sum()-21*q[6:].sum()-.5*(prior@prior)
        gradient = np.empty(8,dtype=np.float64)
        gradient[:6] = np.einsum('ij,ijk->k',residual*weight,sensitivities)
        gradient[6:] = squares.sum(0)-21
        gradient -= prior/prior_scale
    if not np.isfinite(value) or not np.isfinite(gradient).all():
        raise FloatingPointError('Undefined ODE density or gradient')
    return float(value),gradient,states,rows


def proposal_result(current, noise, logu, scale, kernel, evaluate, *, zero_density=None):
    """Scalar check of support, forward/reverse MALA, and numerical isolation."""
    if kernel not in ('rwm','mala') or not np.isfinite(scale) or scale<=0:
        raise ValueError('Kernel/scale differ')
    started = time.perf_counter()
    if not np.isfinite(current).all() or (zero_density and zero_density(current)):
        raise ValueError('Invalid current state')
    records = []
    try:
        lp,gradient,_,rows = evaluate(current)
        records.append(dict(location='current',attempts=rows))
        proposed = (current+scale*noise if kernel=='rwm'
                    else current+scale*gradient+np.sqrt(2*scale)*noise)
        if not np.isfinite(proposed).all():
            raise FloatingPointError('Nonfinite proposal is a numerical failure')
        if zero_density and zero_density(proposed):
            return dict(status='completed',reason='strict_zero_density',accept=False,
                        state=current.copy(),proposed=proposed,records=records,seconds=time.perf_counter()-started)
        lp2,gradient2,_,rows = evaluate(proposed)
        records.append(dict(location='proposal',attempts=rows))
        ratio = lp2-lp
        if kernel=='mala':
            forward = proposed-current-scale*gradient
            reverse = current-proposed-scale*gradient2
            ratio -= (reverse@reverse-forward@forward)/(4*scale)
        if not np.isfinite(ratio):
            raise FloatingPointError('Nonfinite MH ratio')
        accept = bool(logu<ratio)
        return dict(status='completed',reason='mh_ratio',accept=accept,state=proposed if accept else current.copy(),
                    proposed=proposed,ratio=ratio,records=records,seconds=time.perf_counter()-started)
    except (OdeFailure,FloatingPointError,ValueError) as error:
        return dict(status='failed',reason=str(error),state=None,accept=None,records=records,
                    failed_attempts=getattr(error,'attempts',[]),seconds=time.perf_counter()-started)
