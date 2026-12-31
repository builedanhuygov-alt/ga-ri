with open('api/[...path].js', 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace(
    'timeout: isAuthOrHealthRoute ? 3500 : Number(process.env.VERCEL_BACKEND_TIMEOUT_MS || 10000),',
    'timeout: isAuthOrHealthRoute ? 25000 : Number(process.env.VERCEL_BACKEND_TIMEOUT_MS || 25000),'
)

with open('api/[...path].js', 'w', encoding='utf-8') as f:
    f.write(content)

print('Updated api/[...path].js!')
