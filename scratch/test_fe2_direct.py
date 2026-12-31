import urllib.request

urls = [
    'https://gari-team.vercel.app/frontend2/images/hero_terraces_landscape.jpg',
    'https://gari-team.vercel.app/frontend2/images/botanical_leaf_sample.jpg',
    'https://gari-team.vercel.app/frontend2/images/seedling_promo.jpg',
    'https://gari-team.vercel.app/frontend2/images/vietqr_momo.jpg',
    'https://gari-team.vercel.app/frontend2/localization.js'
]
for u in urls:
    try:
        req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as resp:
            print(f"{resp.status} {resp.headers.get('Content-Type')} -> {u}")
    except Exception as e:
        print(f"ERR {e} -> {u}")
