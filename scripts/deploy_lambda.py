"""
deploy_lambda.py

One-shot boto3 script: creates IAM role, Lambda, API Gateway REST API,
usage plan, and API key for the Bedrock case analysis proxy.

Run from repo root:
  PowerShell: python scripts/deploy_lambda.py

Reads IAM policies from lambda/case_analysis/config/iam/
Prints CASE_ANALYSIS_API_URL and CASE_ANALYSIS_API_KEY at the end.
Add them to .env, set CASE_ANALYSIS_API_URL in n8n Settings -> Variables,
then run: python scripts/setup_n8n.py
"""

import boto3
import json
import os
import sys
import time
import zipfile
import io

LAMBDA_NAME = 'case-analysis-bedrock'
ROLE_NAME = 'case-analysis-bedrock-role'
API_NAME = 'collections-api'
STAGE_NAME = 'prod'

REPO_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), '..'))
LAMBDA_DIR = os.path.join(REPO_ROOT, 'lambda', 'case_analysis')
CONFIG_IAM = os.path.join(LAMBDA_DIR, 'config', 'iam')
HANDLER_PATH = os.path.join(LAMBDA_DIR, 'handler.py')
PROMPT_PATH = os.path.join(LAMBDA_DIR, 'config', 'prompts', 'case-analysis-prompt.json')


def load_env():
    env_path = os.path.join(REPO_ROOT, '.env')
    if not os.path.exists(env_path):
        print('ERROR: .env not found. Run from repo root.')
        sys.exit(1)
    env = {}
    with open(env_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, _, v = line.partition('=')
            env[k.strip()] = v.strip()
    return env


def load_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def zip_handler():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.write(HANDLER_PATH, 'handler.py')
        zf.write(PROMPT_PATH, 'config/prompts/case-analysis-prompt.json')
    buf.seek(0)
    return buf.read()


def get_or_create_role(iam, region):
    try:
        role = iam.get_role(RoleName=ROLE_NAME)
        print(f'  + IAM role exists: {ROLE_NAME}')
        return role['Role']['Arn']
    except iam.exceptions.NoSuchEntityException:
        pass

    trust_policy = load_json(os.path.join(CONFIG_IAM, 'trust_policy.json'))
    bedrock_policy = load_json(os.path.join(CONFIG_IAM, 'bedrock_invoke_policy.json'))
    # Resource must be "*" — global inference profiles (e.g. global.anthropic.claude-sonnet-4-6)
    # are not foundation-model ARNs and won't match a scoped resource ARN.
    bedrock_policy['Statement'][0]['Resource'] = '*'

    role = iam.create_role(
        RoleName=ROLE_NAME,
        AssumeRolePolicyDocument=json.dumps(trust_policy),
        Description='Lambda role for Bedrock case analysis'
    )
    role_arn = role['Role']['Arn']

    iam.attach_role_policy(
        RoleName=ROLE_NAME,
        PolicyArn='arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole'
    )
    iam.put_role_policy(
        RoleName=ROLE_NAME,
        PolicyName='bedrock-invoke',
        PolicyDocument=json.dumps(bedrock_policy)
    )
    print(f'  + IAM role created: {ROLE_NAME}')
    print('  Waiting 15s for IAM propagation...')
    time.sleep(15)
    return role_arn


def deploy_lambda(lam, role_arn, zip_bytes):
    try:
        lam.get_function(FunctionName=LAMBDA_NAME)
        lam.update_function_code(FunctionName=LAMBDA_NAME, ZipFile=zip_bytes)
        fn = lam.get_function_configuration(FunctionName=LAMBDA_NAME)
        print(f'  + Lambda updated: {LAMBDA_NAME}')
        return fn['FunctionArn']
    except lam.exceptions.ResourceNotFoundException:
        pass

    resp = lam.create_function(
        FunctionName=LAMBDA_NAME,
        Runtime='python3.12',
        Role=role_arn,
        Handler='handler.lambda_handler',
        Code={'ZipFile': zip_bytes},
        Timeout=30,
        MemorySize=256,
        Description='Bedrock case analysis proxy for n8n collections workflow'
    )
    print(f'  + Lambda created: {LAMBDA_NAME}')
    return resp['FunctionArn']


def setup_api_gateway(apigw, lam, account_id, lambda_arn, region):
    apis = apigw.get_rest_apis()['items']
    existing_api = next((a for a in apis if a['name'] == API_NAME), None)

    if existing_api:
        api_id = existing_api['id']
        print(f'  + API Gateway exists: {API_NAME} (id={api_id})')
    else:
        api = apigw.create_rest_api(
            name=API_NAME,
            description='Collections orchestration REST API',
            endpointConfiguration={'types': ['REGIONAL']}
        )
        api_id = api['id']
        print(f'  + API Gateway created: {API_NAME} (id={api_id})')

    resources = apigw.get_resources(restApiId=api_id)['items']
    root = next(r for r in resources if r['path'] == '/')
    analyze = next((r for r in resources if r.get('pathPart') == 'analyze'), None)

    if not analyze:
        analyze = apigw.create_resource(
            restApiId=api_id, parentId=root['id'], pathPart='analyze'
        )
        print('  + Resource /analyze created')
    else:
        print('  + Resource /analyze exists')

    try:
        apigw.get_method(restApiId=api_id, resourceId=analyze['id'], httpMethod='POST')
        print('  + POST method exists')
    except apigw.exceptions.NotFoundException:
        apigw.put_method(
            restApiId=api_id, resourceId=analyze['id'],
            httpMethod='POST', authorizationType='NONE', apiKeyRequired=True
        )
        lambda_uri = (
            f'arn:aws:apigateway:{region}:lambda:path/2015-03-31/functions/'
            f'{lambda_arn}/invocations'
        )
        apigw.put_integration(
            restApiId=api_id, resourceId=analyze['id'],
            httpMethod='POST', type='AWS_PROXY',
            integrationHttpMethod='POST', uri=lambda_uri
        )
        try:
            lam.add_permission(
                FunctionName=LAMBDA_NAME,
                StatementId='apigateway-invoke',
                Action='lambda:InvokeFunction',
                Principal='apigateway.amazonaws.com',
                SourceArn=f'arn:aws:execute-api:{region}:{account_id}:{api_id}/*/POST/analyze'
            )
        except lam.exceptions.ResourceConflictException:
            pass
        print('  + POST method + Lambda proxy integration created')

    apigw.create_deployment(restApiId=api_id, stageName=STAGE_NAME)
    print(f'  + Deployed to stage: {STAGE_NAME}')

    plans = apigw.get_usage_plans()['items']
    plan = next((p for p in plans if p['name'] == 'collections-plan'), None)
    if not plan:
        plan = apigw.create_usage_plan(
            name='collections-plan',
            apiStages=[{'apiId': api_id, 'stage': STAGE_NAME}]
        )
        print('  + Usage plan created')
    else:
        print('  + Usage plan exists')

    keys = apigw.get_api_keys(includeValues=True)['items']
    key = next((k for k in keys if k['name'] == 'collections-key'), None)
    if not key:
        key = apigw.create_api_key(name='collections-key', enabled=True)
        apigw.create_usage_plan_key(
            usagePlanId=plan['id'], keyId=key['id'], keyType='API_KEY'
        )
        print('  + API key created')
    else:
        print('  + API key exists')

    key_detail = apigw.get_api_key(apiKey=key['id'], includeValue=True)
    api_url = f'https://{api_id}.execute-api.{region}.amazonaws.com/{STAGE_NAME}/analyze'
    return api_url, key_detail['value']


def main():
    env = load_env()
    account_id = env.get('AWS_ACCOUNT_ID', '')
    region = env.get('REGION', 'ap-south-1')

    session = boto3.Session(
        aws_access_key_id=env['AWS_ACCESS_KEY_ID'],
        aws_secret_access_key=env['AWS_SECRET_ACCESS_KEY'],
        region_name=region
    )
    iam = session.client('iam')
    lam = session.client('lambda', region_name=region)
    apigw = session.client('apigateway', region_name=region)

    print('-' * 50)
    print('Step 1: IAM Role')
    print('-' * 50)
    role_arn = get_or_create_role(iam, region)

    print()
    print('-' * 50)
    print('Step 2: Lambda Function')
    print('-' * 50)
    lambda_arn = deploy_lambda(lam, role_arn, zip_handler())

    print()
    print('-' * 50)
    print('Step 3: API Gateway')
    print('-' * 50)
    api_url, api_key_value = setup_api_gateway(apigw, lam, account_id, lambda_arn, region)

    print()
    print('-' * 50)
    print('Done! Add these to .env:')
    print('-' * 50)
    print(f'CASE_ANALYSIS_API_URL={api_url}')
    print(f'CASE_ANALYSIS_API_KEY={api_key_value}')
    print()
    print('Then:')
    print('  1. Set CASE_ANALYSIS_API_URL in n8n Settings -> Variables')
    print('  2. PowerShell: python scripts/setup_n8n.py')


if __name__ == '__main__':
    main()
