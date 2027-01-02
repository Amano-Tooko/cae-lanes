"""Authenticated, optional Pocket v1 adapter. No upstream transport in the app."""
from hashlib import sha256
import math
from pathlib import Path

from .channel import key
from .workstation import parameters, refinement, LEVELS

OPS = {
    'capabilities': set(),
    'submit': {'projectId', 'revision', 'requestId', 'caseId', 'params'},
    'list': {'projectId', 'revision'},
    'get': {'projectId', 'revision', 'jobId'},
    'result': {'projectId', 'revision', 'jobId', 'resultRef'},
}
ERRORS = {'forbidden', 'invalid-request', 'not-found', 'request-conflict',
          'unavailable', 'not-ready', 'integrity-error'}
REASONS = {'not-converged', 'check-failed', 'insufficient-evidence', 'solver-failed',
           'approval-required', 'job-changed', 'missing-result', 'request-uncertain',
           'interrupted', 'timeout', 'cancelled', 'dispatch-failed', 'invalid-result',
           'verification-failed', 'dispatch-unknown', 'job-failed', 'service-unavailable'} | ERRORS


def error(code):
    return dict(v=1, ok=False, error=code)


def require(condition):
    if not condition:
        raise ValueError()


def validate(op, p):
    require(type(p) is dict and p.keys() == OPS[op])
    if op == 'capabilities':
        return
    key(p['projectId'])
    require(type(p['revision']) is int and 0 < p['revision'] < 2**53)
    for name in ('requestId', 'jobId', 'resultRef'):
        if name in p:
            key(p[name])
    if op == 'submit':
        require(p['caseId'] == 'plate-hole')
        spec = p['params']
        require(type(spec) is dict and spec.keys() == {'p', 'refine', 'load'})
        plate = parameters(spec['p'])
        refinement(spec['refine'])
        load = spec['load']
        require(type(load) is dict and load.keys() == {'kind', 'value'})
        require(load['kind'] in ('traction', 'force') and type(load['value']) in (float, int))
        expected = plate.traction if load['kind'] == 'traction' else plate.force * 2
        require(math.isclose(load['value'], expected, rel_tol=1e-10))


def report(data, verdict):
    # Never relay runner files, paths, raw output, secrets or arbitrary diagnostic strings.
    require(type(data) is dict and data['tolerance'] == .003)
    parameters(data['plate'])
    refinement(data.get('refine', 0))
    checks = data['checks']
    required = {'mesh', 'ccx_equilibrium', 'ccx_converged', 'ccx_finite_width', 'ccx_edge_strain'}
    require(required <= checks.keys() <= required | {'ccx_wide_kirsch'})
    require(all(type(v) is bool or v is None for v in checks.values()))
    require(type(data['passed']) is bool and data['passed'] == (verdict == 'passed'))
    require(not data['passed'] or all(checks.values()))
    require(type(data['levels']) is list and len(data['levels']) == len(LEVELS))
    def numbers(source, names):
        result = {k:source[k] for k in names if k in source}
        require(all(v is None or type(v) in (int, float) and math.isfinite(v) for v in result.values()))
        return result
    clean = numbers(data, ['finite_gross','kirsch_gross','tolerance','refine'])
    rows = []
    for n, row in zip(LEVELS, data['levels']):
        require(row['arc'] == n)
        value = numbers(row, ['arc','nodes','elements','arc_step_mm','min_det'])
        ccx = numbers(row['ccx'], ['kt_gross','kt_net','crown_s11_MPa','peak_ip_s11_MPa',
                      'edge_strain_MPa','reaction_x_N','force_error','symmetry_mm',
                      'edge_error','finite_error','kirsch_error','change'])
        require(ccx['kt_gross'] > 0 and math.isclose(ccx['crown_s11_MPa'],
                ccx['kt_gross'] * data['plate']['traction'], rel_tol=1e-9))
        rows.append(dict(value, ccx=ccx))
    return dict(clean, plate=data['plate'], levels=rows, checks=checks, passed=data['passed'])


def job(data, p):
    require(data['caseId'] == 'plate-hole' and type(data['revision']) is int)
    fields = ('projectId','requestId','jobId','revision','caseId','state','verdict','resultRef')
    result = {k:data[k] for k in fields}
    for name in ('projectId', 'requestId', 'jobId', 'resultRef'):
        if name != 'resultRef' or data[name] is not None:
            key(data[name])
    require(all(result[k] == p[k] for k in p.keys() & result.keys()))
    require(data['state'] in ('queued','running','completed','failed','unknown'))
    require(data['verdict'] in ('pending','passed','failed','unverified'))
    require(len(data['steps']) == 3)
    steps = []
    for step, name in zip(data['steps'], ('submit','solve','verify')):
        require(step['id'] == name and step['state'] in ('pending','running','completed','failed','unknown'))
        steps.append(dict(id=name, state=step['state']))
    if data['verdict'] == 'passed':
        require(data['state'] == 'completed' and data['resultRef'] and data['reason'] is None
                and all(step['state'] == 'completed' for step in steps))
    reason = data.get('reason')
    return dict(result, v=1, ok=True, steps=steps,
                reason=reason if reason is None or reason in REASONS else 'unverified')


class Bridge:
    def __init__(self, link, home, port, *, factory=None):
        if factory is None:
            from pocket_quest import PocketQuest
            factory = PocketQuest
        self.link = link
        self.adapter = factory((link.host.root/'quest-v1').resolve(), home, port,
                               Path(__file__).resolve().with_name('workstation.py'), link.permission)

    def call(self, headers, message):
        try:
            require(type(message) is dict and message.keys() == {'op', 'payload'})
            op, p = message['op'], message['payload']
            validate(op, p)
        except (ValueError, TypeError, KeyError, OverflowError):
            return error('invalid-request')
        project, revision = p.get('projectId'), p.get('revision')
        binding = self.link.context(headers, project, revision, op == 'submit')
        if not binding:
            return error('forbidden')
        try:
            reply = self.adapter.handle(binding, op, p)
        except Exception:
            return error('unavailable')
        if not self.link.permission(binding, project, revision):
            return error('forbidden')
        try:
            require(reply['v'] == 1)
            if reply['ok'] is not True:
                return error(reply['error'] if reply['error'] in ERRORS else 'unavailable')
            if op == 'capabilities':
                available = reply['available'] is True and 'plate-hole' in reply['cases']
                return dict(v=1, ok=True, available=available, cases=['plate-hole'] if available else [],
                            scope=sha256(binding.encode()).hexdigest()[:32])
            if op == 'list':
                return dict(v=1, ok=True, jobs=[job(row,p) for row in reply['jobs'][:50]])
            result = job(reply,p)
            if op == 'result':
                require(result['state'] == 'completed' and result['verdict'] != 'pending')
                result['report'] = report(reply['report'], result['verdict'])
            return result
        except (ValueError, TypeError, KeyError, OverflowError, AttributeError):
            return error('integrity-error')
