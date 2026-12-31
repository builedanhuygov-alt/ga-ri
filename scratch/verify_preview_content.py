import subprocess

cmd = ['vercel', 'curl', 'https://gari-team-4b51z97qf-bui11.vercel.app/predict']
out = subprocess.check_output(cmd, shell=True, text=True, encoding='utf-8')

has_pill = 'id="quotaBadgePill" class="pill pill-outline"' in out
has_controller = 'quotaAbortController' in out
has_retry = 'btnRetryQuota' in out
idx1 = out.find('async function loadQuotaStatus')
idx2 = out.find('function updateQuotaUI')
has_fd = 'fd.append' in out[idx1:idx2]

print('Has pill-outline in quotaBadgePill:', has_pill)
print('Has quotaAbortController:', has_controller)
print('Has btnRetryQuota:', has_retry)
print('Has undeclared fd in loadQuotaStatus:', has_fd)
