import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('frontend2/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add banner container right before quick-access-section
target_html = '''                <!-- C. Quick-access Feature Cards -->
                <section class="quick-access-section" aria-label="Tính năng thao tác nhanh">'''

new_html = '''                <!-- VIP 7-DAY VOUCHER CAMPAIGN BANNER (THPT Nguyễn Hồng Đạo) -->
                <div id="gariVoucherBannerContainer" style="margin-top: 18px; margin-bottom: 24px;"></div>

                <!-- C. Quick-access Feature Cards -->
                <section class="quick-access-section" aria-label="Tính năng thao tác nhanh">'''

# 2. Add import and init
target_import = '''import { formatCropName, formatDiseaseName } from '/static/frontend2/localization.js';'''
new_import = '''import { formatCropName, formatDiseaseName } from '/static/frontend2/localization.js';
        import { initVoucherBanner } from '/static/frontend2/voucher-banner.js';'''

target_init = '''            checkProBanner();'''
new_init = '''            checkProBanner();
            try { initVoucherBanner('gariVoucherBannerContainer'); } catch(e) { console.warn('Banner init:', e); }'''

assert target_html in content, 'target_html not found'
assert target_import in content, 'target_import not found'
assert target_init in content, 'target_init not found'

content = content.replace(target_html, new_html, 1)
content = content.replace(target_import, new_import, 1)
content = content.replace(target_init, new_init, 1)

with open('frontend2/index.html', 'w', encoding='utf-8', newline='') as f:
    f.write(content)

print('SUCCESS: updated index.html with voucher banner!')
