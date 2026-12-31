with open('frontend2/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

target1 = """    <!-- Global Toast Container -->
    <div id="globalToast" class="toast-notice"></div>"""

replacement1 = """    <!-- Analysis Process Guide Modal -->
    <div class="modal-backdrop" id="processGuideModal">
        <div class="modal-box" style="max-width: 500px; border-radius: 18px; padding: 24px;">
            <div class="modal-header" style="display:flex; justify-content:space-between; align-items:center; margin-bottom:16px;">
                <div style="display:flex; align-items:center; gap:8px;">
                    <span style="font-size:22px;">🌾</span>
                    <h3 class="modal-title" style="margin:0; font-size:17px; font-weight:700;">Quy trình phân tích bệnh cây AI</h3>
                </div>
                <button type="button" class="modal-close-btn" id="btnCloseProcessModal" style="background:none; border:none; font-size:18px; cursor:pointer;">✕</button>
            </div>
            <div class="modal-body" style="display:flex; flex-direction:column; gap:16px;">
                <div style="display:flex; gap:12px; align-items:flex-start;">
                    <div style="width:28px; height:28px; border-radius:50%; background:#10b981; color:#fff; display:flex; align-items:center; justify-content:center; font-weight:700; flex-shrink:0;">1</div>
                    <div>
                        <div style="font-weight:700; font-size:14px; color:var(--text-main);">Thu thập & Quét ảnh lá thực địa</div>
                        <div style="font-size:12.5px; color:var(--text-muted); margin-top:2px;">Kéo thả hoặc chụp ảnh trực tiếp. Hệ thống tự động tiền xử lý và kiểm định vùng lá.</div>
                    </div>
                </div>
                <div style="display:flex; gap:12px; align-items:flex-start;">
                    <div style="width:28px; height:28px; border-radius:50%; background:#10b981; color:#fff; display:flex; align-items:center; justify-content:center; font-weight:700; flex-shrink:0;">2</div>
                    <div>
                        <div style="font-weight:700; font-size:14px; color:var(--text-main);">Suy luận đa tầng (LeafGate & ConvNeXt)</div>
                        <div style="font-size:12.5px; color:var(--text-muted); margin-top:2px;">LeafGate xác thực mẫu thật, bộ phân loại nhận diện cây và mạng nơ-ron chuyên sâu xác định bệnh.</div>
                    </div>
                </div>
                <div style="display:flex; gap:12px; align-items:flex-start;">
                    <div style="width:28px; height:28px; border-radius:50%; background:#10b981; color:#fff; display:flex; align-items:center; justify-content:center; font-weight:700; flex-shrink:0;">3</div>
                    <div>
                        <div style="font-weight:700; font-size:14px; color:var(--text-main);">Phác đồ điều trị & Khuyến nghị BVTV</div>
                        <div style="font-size:12.5px; color:var(--text-muted); margin-top:2px;">Cung cấp độ tin cậy AI, mức độ nghiêm trọng và khuyến nghị canh tác an toàn theo chuẩn BVTV.</div>
                    </div>
                </div>
            </div>
            <div class="modal-footer" style="display:flex; justify-content:flex-end; margin-top:20px;">
                <button type="button" class="btn btn-primary" onclick="document.getElementById('processGuideModal').classList.remove('show');">Đã hiểu quy trình</button>
            </div>
        </div>
    </div>

    <!-- Global Toast Container -->
    <div id="globalToast" class="toast-notice"></div>"""

target2 = """        function init() {
            applyFeatureAvailability();
            setupSaaSShell('overview', 'Trợ lý nông nghiệp AI', false);
            measureServerLatency();
            initDashboardInteractions();
            loadProductionFarms();
            checkProBanner();
            try { initVoucherBanner('gariVoucherBannerContainer'); } catch(e) { console.warn('Banner init:', e); }
        }"""

replacement2 = """        function init() {
            applyFeatureAvailability();
            setupSaaSShell('overview', 'Trang chủ', false);
            measureServerLatency();
            loadRealUserQuota();
            syncSideProfile();
            initDashboardInteractions();
            loadProductionFarms();
            checkProBanner();
            try { initVoucherBanner('gariVoucherBannerContainer'); } catch(e) { console.warn('Banner init:', e); }

            window.addEventListener('gari:auth-state-changed', () => {
                syncSideProfile();
                loadRealUserQuota();
            });
        }

        // Load real quota for KPI card
        async function loadRealUserQuota() {
            try {
                const res = await fetchJSON('/api/user/quota');
                if (res && res.quota) {
                    const used = res.quota.used ?? 0;
                    const max = res.quota.max_daily ?? 5;
                    const el = document.getElementById('kpiQuotaValue');
                    const fill = document.getElementById('kpiQuotaFill');
                    if (el) el.textContent = `${used} / ${max} lượt`;
                    if (fill) fill.style.width = `${Math.min(100, Math.round((used / max) * 100))}%`;
                    
                    const notice = document.querySelector('.gari3-quota-notice span:nth-child(2)');
                    if (notice) notice.textContent = `Sử dụng 1 lượt chẩn đoán (còn ${Math.max(0, max - used)} lượt hôm nay)`;
                }
            } catch (_) {}
        }

        function syncSideProfile() {
            try {
                const user = JSON.parse(localStorage.getItem('gari_user'));
                if (user) {
                    const name = (user.profile && (user.profile.full_name || user.profile.name)) || (user.identity && user.identity.display_name) || user.full_name || user.name || 'Huy';
                    const nameEl = document.getElementById('sideProfileName');
                    const avatarEl = document.getElementById('sideProfileAvatar');
                    if (nameEl) nameEl.textContent = name;
                    if (avatarEl) avatarEl.textContent = name.charAt(0).toUpperCase();
                }
            } catch (_) {}
        }"""

target3 = """        function initDashboardInteractions() {
            const btnHero = document.getElementById('btnHeroStartDiagnose');
            const cardQuickDiag = document.getElementById('cardQuickDiagnose');
            const cardQuickAssistant = document.getElementById('cardQuickAssistant');

            const dropzone = document.getElementById('dashboardDropzone');"""

replacement3 = """        function initDashboardInteractions() {
            const btnGuide = document.getElementById('btnProcessGuide');
            const processModal = document.getElementById('processGuideModal');
            const btnCloseProcess = document.getElementById('btnCloseProcessModal');
            if (btnGuide && processModal) {
                btnGuide.onclick = () => processModal.classList.add('show');
            }
            if (btnCloseProcess && processModal) {
                btnCloseProcess.onclick = () => processModal.classList.remove('show');
            }
            if (processModal) {
                processModal.onclick = (e) => {
                    if (e.target === processModal) processModal.classList.remove('show');
                };
            }

            const dropzone = document.getElementById('dashboardDropzone');"""

if target1 in content and target2 in content and target3 in content:
    content = content.replace(target1, replacement1, 1)
    content = content.replace(target2, replacement2, 1)
    content = content.replace(target3, replacement3, 1)
    with open('frontend2/index.html', 'w', encoding='utf-8') as f:
        f.write(content)
    print("SUCCESS: index.html script & modal updated!")
else:
    print(f"FAILED to find targets: t1={target1 in content}, t2={target2 in content}, t3={target3 in content}")
