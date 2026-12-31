import re
import os

with open('api_server.py', 'r', encoding='utf-8') as f:
    text = f.read()

print('Render count:', len(re.findall(r'render', text, re.I)))
matches = set(re.findall(r'https?://[a-zA-Z0-9\-\.]*onrender\.com[^\s\'\"]*', text))
print('Render URLs found in api_server.py:', matches)

with open('vercel.json', 'r', encoding='utf-8') as f:
    vtext = f.read()
vmatches = set(re.findall(r'https?://[a-zA-Z0-9\-\.]*onrender\.com[^\s\'\"]*', vtext))
print('Render URLs found in vercel.json:', vmatches)

if os.path.exists('.env.local'):
    with open('.env.local', 'r', encoding='utf-8') as f:
        elines = [l.strip().split('=')[0] for l in f if 'RENDER' in l or 'WORKER' in l or 'CLOUD' in l]
        print('Env keys matching RENDER/WORKER/CLOUD in .env.local:', elines)
