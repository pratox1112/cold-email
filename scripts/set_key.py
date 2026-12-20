"""Store an API key in Windows Credential Manager. The key is typed at a hidden prompt.

Usage: .venv\\Scripts\\python.exe scripts\\set_key.py wiza|hunter|apollo [--check] [--delete]
"""
import argparse
import getpass

import keyring

from common import KEY_SERVICES, KEYRING_USER

p = argparse.ArgumentParser()
p.add_argument("service", choices=sorted(KEY_SERVICES))
p.add_argument("--check", action="store_true", help="Only report whether a key is stored")
p.add_argument("--delete", action="store_true")
a = p.parse_args()
svc = KEY_SERVICES[a.service]

if a.check:
    print(f"{a.service}: {'stored' if keyring.get_password(svc, KEYRING_USER) else 'NOT stored'}")
elif a.delete:
    keyring.delete_password(svc, KEYRING_USER)
    print(f"{a.service}: deleted")
else:
    key = getpass.getpass(f"Paste your {a.service} API key (nothing will show): ").strip()
    if not key:
        raise SystemExit("Empty key, nothing stored.")
    keyring.set_password(svc, KEYRING_USER, key)
    print(f"{a.service}: stored in Windows Credential Manager as '{svc}'")
