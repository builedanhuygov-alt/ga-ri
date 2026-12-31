with open('frontend2/register.html', 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace('signal: AbortSignal.timeout(10000),', 'signal: AbortSignal.timeout(30000),')

with open('frontend2/register.html', 'w', encoding='utf-8') as f:
    f.write(content)

print('Updated register.html!')
