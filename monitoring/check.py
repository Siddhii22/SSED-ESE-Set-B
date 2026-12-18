"""Verify live Grafana and Prometheus or exercise a temporary alert clone."""
import base64
import datetime
import json
import math
import pathlib
import subprocess
import sys
import time
import urllib.parse
import urllib.request

here = pathlib.Path(__file__).resolve().parent
secret = subprocess.check_output([
    'kubectl', '--context', 'minikube', '-n', 'food-ordering', 'get',
    'secret', 'food-grafana', '-o', 'jsonpath={.data.password}'])
auth = base64.b64encode(b'admin:' + base64.b64decode(secret)).decode()


def call(path, method='GET', body=None, prom=False):
    url = ('http://127.0.0.1:9090' if prom else 'http://127.0.0.1:3000') + path
    headers = {'Content-Type': 'application/json'}
    if not prom:
        headers['Authorization'] = 'Basic ' + auth
    req = urllib.request.Request(url, headers=headers, method=method,
                                 data=json.dumps(body).encode() if body else None)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read() or 'null')


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def status():
    groups = call('/api/prometheus/grafana/api/v1/rules')['data']['groups']
    states = {}
    for group in groups:
        for rule in group['rules']:
            if rule['name'].startswith('Food API'):
                states[rule['name']] = rule['state']
                if rule.get('uid') == 'food-p95':
                    assert group['interval'] == 30 and rule['duration'] == 120
                    assert rule['health'] == 'ok' and not rule.get('isPaused')
                print(now(), rule['name'], rule['health'], rule['state'],
                      rule.get('lastEvaluation'), 'interval', group.get('interval'),
                      'hold', rule.get('duration'), rule.get('lastError') or 'OK', flush=True)
    return states


rules = '/api/v1/provisioning/alert-rules'
live = call(rules + '/food-p95')


def simulate():
    # Clone the deployed rule with fixed synthetic P95 and throughput inputs.
    demo = {k: live[k] for k in ('folderUID', 'condition', 'data', 'for',
                               'noDataState', 'execErrState')}
    demo.update(uid='food-p95-demo', title='Food API SIMULATION 1.25s',
                ruleGroup='Food simulation', labels={'simulation': 'true'})
    demo['data'][0]['model']['expr'] = 'vector(1.25) and (vector(2) >= 1)'
    call(rules, 'POST', demo)
    try:
        seen = set()
        for _ in range(28):
            time.sleep(15)
            state = status().get(demo['title'])
            seen.add(state)
            if state in ('firing', 'alerting'):
                print('Observed states:', sorted(str(s) for s in seen), flush=True)
                time.sleep(45)
                return
        raise RuntimeError('Simulation did not fire')
    finally:
        call(rules + '/food-p95-demo', 'DELETE')
        print(now(), 'Removed temporary simulation only')


def verify():
    print(now())
    targets = call('/api/v1/targets', prom=True)['data']['activeTargets']
    target = next(t for t in targets if t['labels']['job'] == 'food-ordering-spring')
    assert target['scrapeUrl'] == 'http://backend.food-ordering.svc.cluster.local:8080/actuator/prometheus'
    print(target['scrapeUrl'], target['health'], target['lastScrape'])
    assert target['health'] == 'up'
    dashboard = call('/api/dashboards/uid/food-performance')['dashboard']
    print(dashboard['title'])
    assert dashboard['title'] == 'Food Ordering Application Performance'
    assert len(dashboard['panels']) == 4
    for filename in ['dashboard.json', 'dashboard-export.json']:
        if filename == 'dashboard-export.json' and '--export' in sys.argv:
            continue
        saved = json.loads((here / filename).read_text())
        for key in ['title', 'uid', 'panels']:
            assert saved[key] == dashboard[key], f'{filename} differs from deployed {key}'
    print('Provisioned dashboard and panel definitions match Grafana')
    end = int(time.time())
    for i, panel in enumerate(dashboard['panels']):
        model = panel['targets'][0]
        expr = model['expr']
        raw = 'sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))' if i == 2 else expr
        query = urllib.parse.urlencode({'query': raw})
        result = call('/api/v1/query?' + query, prom=True)['data']['result']
        print(raw, result[0]['value'] if result else 'empty vector')
        if i != 2:
            assert result and math.isfinite(float(result[0]['value'][1]))
        print('http://localhost:9090/query?' + urllib.parse.urlencode(
            {'g0.expr': raw, 'g0.tab': '1', 'g0.range_input': '30m'}))
        # Execute the exported panel through Grafana's actual datasource.
        req = {'from': str((end-1800)*1000), 'to': str(end*1000),
               'queries': [dict(model, intervalMs=15000, maxDataPoints=120)]}
        frames = call('/api/ds/query', 'POST', req)['results']['A']['frames']
        values = [v for f in frames for v in f['data']['values'][1]
                  if v is not None and math.isfinite(v)]
        assert values, panel['title'] + ' returned no numeric data'
        print(panel['title'], len(values), 'samples, latest', values[-1])
    print('Live alert:', live['title'], live['for'], live['data'][0]['model']['expr'])
    assert live['for'] == '2m'
    assert live['condition'] == 'B' and live['noDataState'] == 'OK'
    inputs = {d['refId']: d['model'] for d in live['data']}
    assert inputs['B']['expression'] == 'A'
    threshold = inputs['B']['conditions'][0]['evaluator']
    assert threshold['type'] == 'gt' and threshold['params'] == [1]
    rate, p95 = [p['targets'][0]['expr'] for p in dashboard['panels'][:2]]
    assert inputs['A']['expr'] == f'({p95}) and ({rate} >= 1)'
    states = status()
    assert live['title'] in states
    if '--export' in sys.argv:
        (here / 'dashboard-export.json').write_text(json.dumps(dashboard, indent=2) + '\n')


if '--simulate' in sys.argv:
    simulate()
elif '--status' in sys.argv:
    status()
else:
    verify()
