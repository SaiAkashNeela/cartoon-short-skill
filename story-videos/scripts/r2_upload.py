#!/usr/bin/env python3
# SPDX-License-Identifier: MIT. Copyright (c) 2026 Sai Akash Neela. https://github.com/SaiAkashNeela/cartoon-short-skill
"""Put a big file (the final MP4, a project backup) on Cloudflare R2 and print a link YouTube can download from.

    R2_ACCOUNT_ID=... R2_BUCKET=bobble-uploads R2_ACCESS_KEY_ID=... R2_SECRET_ACCESS_KEY=... [R2_SESSION_TOKEN=...] \
    python3 -I r2_upload.py <file> <key> [hours_link_valid=12]

Credentials come only from the environment of this one command: short-lived ones minted with the Cloudflare
connector (POST /accounts/{id}/r2/temp-access-credentials, scoped to the bucket) are preferred. Never write them
to a file, a commit, a message or a project folder. Uploads go in 64 MB parts (S3 multipart), so size is no issue.
If R2_PUBLIC_BASE is set (e.g. https://pub-xxxx.r2.dev for a public bucket) the public URL is printed too.
The bucket's lifecycle rule (uploads/ expire after 1 day) deletes the file; nothing to clean up by hand.
"""
import os, sys
try:
    import boto3
    from boto3.s3.transfer import TransferConfig
except ImportError:
    sys.exit('pip install boto3')

f, key = sys.argv[1], sys.argv[2]
hours = float(sys.argv[3]) if len(sys.argv) > 3 else 12
e = os.environ
s3 = boto3.client('s3', endpoint_url=f"https://{e['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com", region_name='auto',
                  aws_access_key_id=e['R2_ACCESS_KEY_ID'], aws_secret_access_key=e['R2_SECRET_ACCESS_KEY'],
                  aws_session_token=e.get('R2_SESSION_TOKEN') or None)
size = os.path.getsize(f)
done = [0]
def progress(n):
    done[0] += n
    if done[0] == size or done[0] % (128 * 2**20) < n:
        print(f'  {done[0] / 2**20:.0f} / {size / 2**20:.0f} MB', flush=True)
s3.upload_file(f, e['R2_BUCKET'], key, Callback=progress,
               ExtraArgs={'ContentType': 'video/mp4' if f.endswith('.mp4') else 'application/octet-stream'},
               Config=TransferConfig(multipart_threshold=64 * 2**20, multipart_chunksize=64 * 2**20, max_concurrency=4))
head = s3.head_object(Bucket=e['R2_BUCKET'], Key=key)
assert head['ContentLength'] == size, 'size mismatch after upload'
print('uploaded', key, size, 'bytes')
if e.get('R2_PUBLIC_BASE'):
    print('public_url', f"{e['R2_PUBLIC_BASE'].rstrip('/')}/{key}")
# a signed link cannot outlive the credentials that signed it: mint them with a TTL longer than `hours`
print('signed_url', s3.generate_presigned_url('get_object', Params={'Bucket': e['R2_BUCKET'], 'Key': key},
                                               ExpiresIn=int(hours * 3600)))
