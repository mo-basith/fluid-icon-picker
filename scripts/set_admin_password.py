"""Set a new admin password without ever writing it down.

    ADMIN_PW=... python3 scripts/set_admin_password.py [--no-vercel]

Reads the new password from the ADMIN_PW environment variable (typed in the terminal), makes a fresh salt and
PBKDF2-SHA256 hash (210,000 rounds, as lib/session.ts expects), then:
  1. replaces ADMIN_SALT and ADMIN_HASH in .env.local, so local runs use the same password, and
  2. sets them as sensitive Production environment variables on the linked Vercel project.
Nothing secret is printed or stored; the password itself is never written anywhere.
Everyone with an admin login is logged out when the hash changes."""
import os, sys, base64, hashlib, subprocess, tempfile

ENV = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.env.local')
ITER, MIN_LEN = 210000, 12

def derive(pw, salt):
    return hashlib.pbkdf2_hmac('sha256', pw.encode(), salt, ITER, 32)

def read_env():
    out = {}
    for line in open(ENV):
        if '=' in line and not line.startswith('#'):
            k, v = line.rstrip('\n').split('=', 1); out[k] = v
    return out

pw = os.environ.get('ADMIN_PW')
if not pw: sys.exit('ADMIN_PW is not set. Type it into the terminal: export ADMIN_PW=...  (never into a file)')
if len(pw) < MIN_LEN: sys.exit(f'ADMIN_PW is shorter than {MIN_LEN} characters.')
if not os.path.exists(ENV): sys.exit('.env.local not found (see .env.example).')
env = read_env()
if 'TEAM_SALT' in env and 'TEAM_HASH' in env and base64.b64encode(derive(pw, base64.b64decode(env['TEAM_SALT']))).decode() == env['TEAM_HASH']:
    sys.exit('That is the team password. The admin password has to be different.')

salt = os.urandom(16)
new = {'ADMIN_SALT': base64.b64encode(salt).decode(), 'ADMIN_HASH': base64.b64encode(derive(pw, salt)).decode()}

# 1. .env.local, in place, keeping every other line
lines, seen = [], set()
for line in open(ENV):
    k = line.split('=', 1)[0]
    if k in new: lines.append(f'{k}={new[k]}\n'); seen.add(k)
    else: lines.append(line)
for k in new:
    if k not in seen: lines.append(f'{k}={new[k]}\n')
fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(ENV)), prefix='.env.local.')
with os.fdopen(fd, 'w') as f: f.writelines(lines)
os.chmod(tmp, 0o600); os.replace(tmp, ENV)
print('.env.local: ADMIN_SALT and ADMIN_HASH updated')

# 2. Vercel production, values passed on stdin (not on the command line)
if '--no-vercel' in sys.argv: sys.exit(0)
failed = False
for k, v in new.items():
    r = subprocess.run(['vercel', 'env', 'add', k, 'production', '--sensitive', '--force', '--yes'], input=v + '\n',
                       capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(ENV)))
    if r.returncode:
        failed = True
        print(f'Vercel: could not set {k}:', (r.stderr or r.stdout).replace(v, '<value>').strip()[-400:])
    else:
        print(f'Vercel production: {k} set')
sys.exit(1 if failed else 0)
