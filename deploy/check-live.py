"""Read-only Backsy checks. Print only aggregate status and no request contents."""
from pathlib import Path
from os import getenv
import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
API = 'https://refundradar-api-utjy.onrender.com'
SITE = 'https://backsy-refunds.vercel.app'


def check(ok, label):
    if not ok:
        raise SystemExit('FAILED ' + label)
    print('OK', label)


def main():
    key = getenv('OPS_METRICS_TOKEN') or dotenv_values(ROOT / '.env').get('OPS_METRICS_TOKEN')
    check(bool(key), 'Monitoring configured')
    with httpx.Client(timeout=90, follow_redirects=False) as client:
        ready = client.get(API + '/ready')
        check(ready.status_code == 200 and ready.json().get('auth_configured'), 'Database and login')
        schemas = client.get(API + '/openapi.json').raise_for_status().json()['components']['schemas']
        check('platform' in schemas.get('Connect', {}).get('properties', {}), 'Gmail handoff')
        check(client.get(API + '/api/v1/gmail/activity').status_code == 401, 'Activity access control')
        check(client.get(API + '/ops/metrics').status_code == 404, 'Private monitoring')
        metrics = client.get(API + '/ops/metrics', headers={'Authorization': 'Bearer ' + key})
        check(metrics.status_code == 200, 'Operator access')
        queue = metrics.json()['queue']
        for route in ('/app', '/privacy', '/gmail-return', '/reset'):
            check(client.get(SITE + route).status_code == 200, route)
        check(client.get(SITE + '/').text.count('google-site-verification') >= 2, 'Ownership tags')
        check(not queue['expired_leases'] and not queue['push_overdue'], 'Worker backlog')


if __name__ == '__main__':
    main()
