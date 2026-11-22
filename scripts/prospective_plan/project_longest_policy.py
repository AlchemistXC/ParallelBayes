"""Bind the apportioned longest-budget cost model to both sealed measured forecasts."""

import argparse
import math
from pathlib import Path
import time

from audit_qualification import file_hash
from first_use_calibration import is_sha256
from first_use_policy import DISCARD
from gaussian_corner_two import calibration_binding
from gaussian_evidence import json_read
from nuts_long import save
from qualification_inventory import COMBINATIONS


MODELS = ('gaussian_d8_m256', 'gaussian_d128_m65536', 'ode_fast')
RETAINED = 16384
ARMS = ('sequential', 'first_use')


def observations_match(before, after, model, before_hash):
    if (before['revision'] != '1024_anchor' or after['revision'] != 'with_measured_4096'
            or after['prior_forecast_sha256'] != before_hash
            or any(report['target_retained'] != RETAINED or report['discard'] != DISCARD
                   or report['new_sampling_calls'] != 0 for report in (before, after))):
        raise ValueError('The longest forecast revisions or their original binding differ')
    original = before['observations']
    revised = after['observations']
    newer = [row for row in revised if row['retained'] == 4096]
    if (original != [row for row in revised if row['retained'] == 1024]
            or len(revised) != len(original) + len(newer)
            or {row['tape_sha256'] for row in original} & {row['tape_sha256'] for row in newer} or not newer
            or any(row['model'] != model or not is_sha256(row['tape_sha256']) for row in revised)):
        raise ValueError('Longest forecast anchors must preserve the 1024 evidence and add independent 4096 evidence')
    keys = {(device, kernel, arm) for device, kernel in COMBINATIONS for arm in ARMS}
    for rows in (original, newer, before['estimates'], after['estimates']):
        if {(row['device'], row['kernel'], row['arm']) for row in rows} != keys or any(row['model'] != model for row in rows):
            raise ValueError('A longest forecast revision is missing prespecified workflows')
    if len(before['estimates']) != len(keys) or len(after['estimates']) != len(keys):
        raise ValueError('Each forecast must contain one estimate per longest workflow')
    return {(row['device'], row['kernel']): row for row in after['estimates'] if row['arm'] == 'sequential'}


def cost_projection(fitted, measured, estimate, identities):
    model, device, kernel = (fitted[key] for key in ('model', 'device', 'kernel'))
    if (fitted['retained'] != 4096 or measured['retained'] != 4096 or measured['real_windows_calls'] is not True
            or (measured['model'], measured['device'], measured['kernel']) != (model, device, kernel)
            or measured['model_sha256'] != identities['measured_fit_sha256']):
        raise ValueError('The projected cost model must bind actual matching 4096-step calibration')
    cost = dict(fitted['cost'])
    delivery = estimate['clock_components']['diagnostic_delivery']['point']
    sampling = estimate['clock_components']['sampling_and_fallback']
    if not all(isinstance(value, (float, int)) and math.isfinite(value) and value > 0 for value in (delivery, sampling)):
        raise ValueError('The measured budget update did not yield finite phase costs')
    cost.update(delivery_fixed_seconds=delivery, delivery_per_step_seconds=0.,
                sequential_step_seconds=sampling / (RETAINED + DISCARD))
    fit = dict(fitted, retained=RETAINED, cost=cost, identities=identities,
               scope='descriptive longest-budget projection from measured 1024/4096')
    bound = dict(scope='projected costs with no validated simultaneous bound at 16384', model=model,
                 device=device, kernel=kernel, retained=RETAINED, real_windows_calls=False,
                 fit_input_sha256s=measured['fit_input_sha256s'],
                 calibration_input_sha256s=measured['calibration_input_sha256s'],
                 threshold=None, threshold_infinite=True, nominal_marginal_coverage=None,
                 measured_calibration_sha256=identities['measured_calibration_sha256'])
    return fit, bound


def projection(original, updated, run, output, rscript, model):
    before_hash, after_hash = file_hash(original), file_hash(updated)
    estimates = observations_match(json_read(original), json_read(updated), model, before_hash)
    calibration = calibration_binding(run, rscript, model, 4096)
    output.mkdir()
    cells = {}
    for device, kernel in COMBINATIONS:
        name = f'{device}-{kernel}'
        original_cell = run / 'campaign' / name
        fitted, calibrated = (original_cell / filename for filename in ('fit.json', 'calibration.json'))
        ids = dict(original_forecast_sha256=before_hash, updated_forecast_sha256=after_hash,
                   measured_fit_sha256=file_hash(fitted), measured_calibration_sha256=file_hash(calibrated))
        fit, bound = cost_projection(json_read(fitted), json_read(calibrated), estimates[device, kernel], ids)
        cell = output / name
        cell.mkdir()
        save(cell / 'fit.json', fit)
        bound['model_sha256'] = file_hash(cell / 'fit.json')
        save(cell / 'calibration.json', bound)
        cells[name] = {key: file_hash(cell / key) for key in ('fit.json', 'calibration.json')}
    seal = dict(model=model, retained=RETAINED, original_forecast_sha256=before_hash,
                updated_forecast_sha256=after_hash, measured_4096=calibration, cells=cells,
                native_calls=0, formal_held_out_calls=0, sealed_ns=time.time_ns())
    save(output / 'FROZEN.json', seal)


def verify(root, original, updated, model):
    path = root / 'FROZEN.json'
    seal = json_read(path)
    original_hash, updated_hash = file_hash(original), file_hash(updated)
    estimates = observations_match(json_read(original), json_read(updated), model, original_hash)
    expected = {f'{device}-{kernel}' for device, kernel in COMBINATIONS}
    if (seal['model'] != model or seal['retained'] != RETAINED or seal['native_calls'] != 0
            or seal['formal_held_out_calls'] != 0 or seal['original_forecast_sha256'] != original_hash
            or seal['updated_forecast_sha256'] != updated_hash or set(seal['cells']) != expected):
        raise ValueError('The longest policy seal differs from its prior forecasts')
    for device, kernel in COMBINATIONS:
        name = f'{device}-{kernel}'
        cell = root / name
        fit, risk = (json_read(cell / filename) for filename in ('fit.json','calibration.json'))
        files = {filename: file_hash(cell / filename) for filename in ('fit.json','calibration.json')}
        if (files != seal['cells'][name] or risk['model_sha256'] != files['fit.json']
                or (fit['model'],fit['device'],fit['kernel'],fit['retained']) != (model,device,kernel,RETAINED)
                or (risk['model'],risk['device'],risk['kernel'],risk['retained']) != (model,device,kernel,RETAINED)
                or risk['real_windows_calls'] is not False or risk['threshold_infinite'] is not True
                or risk['threshold'] is not None or risk['nominal_marginal_coverage'] is not None
                or risk['measured_calibration_sha256'] != fit['identities']['measured_calibration_sha256']
                or risk['measured_calibration_sha256'] != seal['measured_4096']['cells'][name]):
            raise ValueError('Longest policy contents or coverage claim changed')
        clock = estimates[device, kernel]['clock_components']
        if (fit['cost']['delivery_fixed_seconds'] != clock['diagnostic_delivery']['point']
                or fit['cost']['sequential_step_seconds'] != clock['sampling_and_fallback']/(RETAINED+DISCARD)
                or fit['identities']['updated_forecast_sha256'] != updated_hash
                or fit['identities']['original_forecast_sha256'] != original_hash):
            raise ValueError('The projected cost and updated anchor differ')
    return dict(seal_sha256=file_hash(path), sealed_ns=seal['sealed_ns'], native_calls=0, model=model)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'verify'))
    for name in ('output', 'original', 'updated'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--model', choices=MODELS, required=True)
    parser.add_argument('--calibration', type=Path)
    parser.add_argument('--rscript', type=Path)
    args = parser.parse_args()
    if args.action == 'prepare':
        if not args.calibration or not args.rscript:
            parser.error('--calibration and --rscript are required for preparation')
        projection(args.original,args.updated,args.calibration,args.output,args.rscript,args.model)
    print(verify(args.output,args.original,args.updated,args.model), flush=True)


if __name__ == '__main__':
    main()
