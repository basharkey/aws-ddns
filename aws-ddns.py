#!/usr/bin/env python3
import requests
import boto3
import argparse
import re

parser = argparse.ArgumentParser(description="AWS DDNS record updater")
parser.add_argument('-a', action='append', default=[], help="A record name")
parser.add_argument('-p', action='append', default=[], help="PTR record value")
parser.add_argument('-z', '--hosted-zone-id', required=True, help="AWS hosted zone id")
args = parser.parse_args()

r = requests.get('https://checkip.amazonaws.com')
if r.status_code != 200:
    raise Exception("Unable to retrieve public IP")
public_ip = r.text.strip('\n')

aws_records = boto3.client('route53').list_resource_record_sets(
    HostedZoneId=args.hosted_zone_id)['ResourceRecordSets']

update_a_records = [
    r for r in aws_records
    if r['Type'] == 'A'
    and r['Name'] in args.a
    and r['ResourceRecords'][0]['Value'] != public_ip
]

update_ptr_records = [
    r for r in aws_records
    if r['Type'] == 'PTR'
    and r['ResourceRecords'][0]['Value'] in args.p
    and re.search(r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}', r['Name']).group() != public_ip
]

change_batch = {
    'Comment': 'AWS DDNS record update',
    'Changes': [
    ]
}

for r in update_a_records:
    change_batch['Changes'].append({
        'Action': 'UPSERT',
        'ResourceRecordSet': {
            'Name': r['Name'],
            'Type': 'A',
            'TTL': 300,
            'ResourceRecords': [
                {
                    'Value': public_ip
                }
            ]
        }
    })
    print(f"Updating A record: {r['Name']}")

for r in update_ptr_records:
    change_batch['Changes'].append({
        'Action': 'CREATE',
        'ResourceRecordSet': {
            'Name': re.sub(r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}', public_ip, r['Name']),
            'Type': 'PTR',
            'TTL': 300,
            'ResourceRecords': [
                {
                    'Value': r['ResourceRecords'][0]['Value']
                }
            ]
        }
    })

    change_batch['Changes'].append({
        'Action': 'DELETE',
        'ResourceRecordSet': {
            'Name': r['Name'],
            'Type': 'PTR',
            'TTL': 300,
            'ResourceRecords': [
                {
                    'Value': r['ResourceRecords'][0]['Value']
                }
            ]
        }
    })
    print(f"Updating PTR record: {r['Name']}")

print(change_batch)
if len(change_batch['Changes']) > 0:
    boto3.client('route53').change_resource_record_sets(
        HostedZoneId=args.hosted_zone_id, ChangeBatch=change_batch)
    print("Changes applied")
