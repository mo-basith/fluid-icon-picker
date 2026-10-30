"""Write picker/data/lock.json: password hashes only, and the Fluid Icons list encrypted with the admin password.
Passwords come from the environment (TEAM_PW, ADMIN_PW) and are never written anywhere."""
import os, sys, json, base64, hashlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

D = sys.argv[1]
team, admin = os.environ['TEAM_PW'], os.environ['ADMIN_PW']
IT = 210000
b64 = lambda b: base64.b64encode(b).decode()


def kdf(pw, salt):
    return hashlib.pbkdf2_hmac('sha256', pw.encode(), salt, IT, 32)


# keep the published salts (pass the old lock.json as argv[2]) so saved logins keep working after a list update
old = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None
ub = lambda s: base64.b64decode(s)
if old:
    ts, as_, fs = ub(old['team']['salt']), ub(old['admin']['salt']), ub(old['fluid']['salt'])
    assert b64(kdf(team, ts)) == old['team']['hash'] and b64(kdf(admin, as_)) == old['admin']['hash'], 'passwords do not match the published lock'
else:
    ts, as_, fs = os.urandom(16), os.urandom(16), os.urandom(16)
iv = os.urandom(12)
plain = json.dumps(json.load(open(D + '/picker/fluid_list.json')), separators=(',', ':')).encode()
ct = AESGCM(kdf(admin, fs)).encrypt(iv, plain, None)
out = {'iter': IT,
       'team': {'salt': b64(ts), 'hash': b64(kdf(team, ts))},
       'admin': {'salt': b64(as_), 'hash': b64(kdf(admin, as_))},
       'fluid': {'salt': b64(fs), 'iv': b64(iv), 'data': b64(ct)}}
json.dump(out, open(D + '/picker/data/lock.json', 'w'))
s = open(D + '/picker/data/lock.json').read()
assert team not in s and admin not in s
print('ok', len(s))
