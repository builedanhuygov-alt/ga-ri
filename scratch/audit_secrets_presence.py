import os

secrets = ['GARI_GATEWAY_SECRET', 'GARI_TUNNEL_REGISTER_TOKEN', 'GARI_WORKER_SECRET_KEY', 'WORKER_SECRET_KEY']
env_local_keys = {}
if os.path.exists('.env.local'):
    with open('.env.local', 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k = line.split('=', 1)[0].strip()
                v = line.split('=', 1)[1].strip().strip('"').strip("'")
                env_local_keys[k] = len(v)

for s in secrets:
    in_process = s in os.environ and len(os.environ[s].strip()) > 0
    in_dotenv = s in env_local_keys and env_local_keys[s] > 0
    length = len(os.environ.get(s, '').strip()) or env_local_keys.get(s, 0)
    print(f"{s}: in_env={in_process}, in_dotenv={in_dotenv}, length={length}")
