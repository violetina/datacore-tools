#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import requests
import os
import secrets
import string

# Configuration - adjust based on your environment
AUTH_URL = os.getenv("PERIFERY_AUTH_URL", "https://s3.viaa.be")
TENANT = os.getenv("USER_TENANT", "or-XXXXXXXX") # Extracted from your error log
USERNAME = os.getenv("PERIFERY_USER") # e.g., user+or-tenantid
PASSWORD = os.getenv("PERIFERY_PASS")
SEC_KEY = os.getenv("SEC_KEY", False)

def generate_secret_key(length=40):
    """Generates a secure, random string to use as the AWS Secret Key."""
    alphabet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(length))

def get_new_token():
    url = f"{AUTH_URL}/_admin/manage/tenants/{TENANT}/tokens"

    # Generate a fresh secret key for this session
    
    if not SEC_KEY:
        secret_key = generate_secret_key()
    else:
        secret_key = SEC_KEY

    headers = {
        "X-User-Secret-Key-Meta": secret_key,
        "X-User-Token-Expires-Meta": "+5", # Valid for 5 days
        "Accept": "application/json"
    }

    # Swarm expects Basic Auth for the token generation endpoint
    response = requests.post(
        url,
        auth=(f'{USERNAME}', f'{PASSWORD}'),
        headers=headers
    )

    # Catch and print specific API errors for easier debugging
    if response.status_code not in (200, 201):
        print(f"Failed to fetch token. Server responded: {response.text}")

    response.raise_for_status()
    data = response.json()
    print(json.dumps(data,indent=2))

    # The Swarm response contains the 'token' string, which acts as our S3 Access Key
    access_key = data.get("token")

    if not access_key:
        raise ValueError(f"Token not found in response: {data}")

    return {
        "access_key": access_key,
        "secret_key": secret_key
    }

def update_env_file(creds):
    # Because 'make -C' changes the working directory, this safely writes
    # the .env.s3 file directly into src/datacore_tools/
    with open(".env.s3", "w") as f:
        f.write(f"export AWS_ACCESS_KEY_ID='{creds['access_key']}'\n")
        f.write(f"export AWS_SECRET_ACCESS_KEY='{creds['secret_key']}'\n")

if __name__ == "__main__":
    if not USERNAME or not PASSWORD:
        print("ERROR: PERIFERY_USER and PERIFERY_PASS environment variables must be set.")
        exit(1)

    try:
        tokens = get_new_token()
        update_env_file(tokens)
        print(f"S3 tokens refreshed successfully! Access Key: {tokens['access_key']}")
    except Exception as e:
        print(f"Error rotating tokens: {e}")
        exit(1)
