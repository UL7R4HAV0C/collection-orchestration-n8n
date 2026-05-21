"""
check_lambda_logs.py — fetch recent case-analysis-bedrock Lambda logs
PowerShell: python scripts/check_lambda_logs.py
"""
import boto3
import os
import sys
import time

REPO_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), '..'))


def load_env():
    env = {}
    with open(os.path.join(REPO_ROOT, '.env'), encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, _, v = line.partition('=')
            env[k.strip()] = v.strip()
    return env


def main():
    env = load_env()
    session = boto3.Session(
        aws_access_key_id=env['AWS_ACCESS_KEY_ID'],
        aws_secret_access_key=env['AWS_SECRET_ACCESS_KEY'],
        region_name=env.get('REGION', 'ap-south-1')
    )
    logs = session.client('logs')
    log_group = '/aws/lambda/case-analysis-bedrock'

    # Get latest log stream
    streams = logs.describe_log_streams(
        logGroupName=log_group,
        orderBy='LastEventTime',
        descending=True,
        limit=3
    )['logStreams']

    if not streams:
        print('No log streams found.')
        return

    # Show last 50 events from the most recent stream
    stream = streams[0]['logStreamName']
    print(f'Log stream: {stream}\n')

    events = logs.get_log_events(
        logGroupName=log_group,
        logStreamName=stream,
        limit=60,
        startFromHead=False
    )['events']

    for e in events:
        ts = time.strftime('%H:%M:%S', time.localtime(e['timestamp'] / 1000))
        msg = e['message'].rstrip()
        if msg:
            print(f'[{ts}] {msg}')


if __name__ == '__main__':
    main()
