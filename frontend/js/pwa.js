/**
 * AIRA — PWA Registration & Cross-Platform Install Experience (Phase 2)
 */
(function () {
  let deferredPrompt = null;

  function isStandalone() {
    return (
      window.matchMedia('(display-mode: standalone)').matches ||
      window.navigator.standalone === true
    );
  }

  function isIosSafari() {
    const ua = window.navigator.userAgent || '';
    const isIos = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
    const isSafari = /Safari/i.test(ua) && !/CriOS|FxiOS|EdgiOS/i.test(ua);
    return isIos && isSafari;
  }

  function ensureInstallButton() {
    if (isStandalone()) return;
    const topbarRight = document.querySelector('.topbar-right');
    if (!topbarRight || document.getElementById('aira-install-btn')) return;

    const btn = document.createElement('button');
    btn.id = 'aira-install-btn';
    btn.type = 'button';
    btn.className = 'btn btn-secondary btn-sm';
    btn.title = 'Install AIRA App';
    btn.innerHTML = '<i class="fa-solid fa-download"></i> <span>Install AIRA</span>';
    btn.style.cssText = 'display:inline-flex;align-items:center;gap:6px;';
    btn.addEventListener('click', handleInstallClick);
    topbarRight.prepend(btn);
  }

  function showInstallInstructionsModal(mode) {
    let modal = document.getElementById('aira-pwa-modal');
    if (!modal) {
      modal = document.createElement('div');
      modal.id = 'aira-pwa-modal';
      modal.className = 'modal-overlay';
      modal.innerHTML = `
        <div class="modal-card" style="max-width:440px;">
          <div class="modal-header">
            <h3><i class="fa-solid fa-mobile-screen-button" style="color:var(--cyan-400);"></i> Install AIRA</h3>
            <button type="button" class="modal-close" id="pwa-modal-close">&times;</button>
          </div>
          <div class="modal-body" id="pwa-modal-body" style="font-size:0.9rem; line-height:1.6; color:var(--text-secondary);"></div>
          <div class="modal-footer">
            <button type="button" class="btn btn-primary" id="pwa-modal-ok">Got it</button>
          </div>
        </div>
      `;
      document.body.appendChild(modal);
      const close = () => { modal.classList.remove('active'); document.body.style.overflow = ''; };
      document.getElementById('pwa-modal-close')?.addEventListener('click', close);
      document.getElementById('pwa-modal-ok')?.addEventListener('click', close);
      modal.addEventListener('click', (e) => { if (e.target === modal) close(); });
    }

    const body = document.getElementById('pwa-modal-body');
    if (mode === 'ios') {
      body.innerHTML = `
        <p style="margin-bottom:10px; color:#fff;"><strong>Install AIRA on iPhone / iPad (Safari):</strong></p>
        <ol style="padding-left:18px; display:flex; flex-direction:column; gap:8px;">
          <li>Tap the <strong>Share</strong> icon (<i class="fa-solid fa-arrow-up-from-bracket"></i>) in Safari's toolbar.</li>
          <li>Scroll down and tap <strong>Add to Home Screen</strong>.</li>
          <li>Tap <strong>Add</strong> in the top-right corner to launch AIRA full-screen.</li>
        </ol>
      `;
    } else {
      body.innerHTML = `
        <p style="margin-bottom:10px; color:#fff;"><strong>Install AIRA as an App:</strong></p>
        <ul style="padding-left:18px; display:flex; flex-direction:column; gap:8px;">
          <li><strong>Android Chrome / Edge:</strong> Open browser menu (&vellip;) and tap <strong>Install app</strong> or <strong>Add to Home screen</strong>.</li>
          <li><strong>Desktop Chrome / Edge:</strong> Click the <strong>Install</strong> icon in the address bar on the right.</li>
        </ul>
      `;
    }
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
  }

  async function handleInstallClick() {
    if (deferredPrompt) {
      deferredPrompt.prompt();
      const choice = await deferredPrompt.userChoice;
      deferredPrompt = null;
      if (choice && choice.outcome === 'accepted') {
        const btn = document.getElementById('aira-install-btn');
        if (btn) btn.style.display = 'none';
      }
      return;
    }
    showInstallInstructionsModal(isIosSafari() ? 'ios' : 'generic');
  }

  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    ensureInstallButton();
  });

  window.addEventListener('appinstalled', () => {
    deferredPrompt = null;
    const btn = document.getElementById('aira-install-btn');
    if (btn) btn.style.display = 'none';
    if (window.showToast) window.showToast('AIRA installed!', 'success');
  });

  document.addEventListener('DOMContentLoaded', () => {
    ensureInstallButton();
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/service-worker.js', { scope: '/' }).catch((err) => {
        console.debug('SW registration skipped:', err);
      });
    }
  });
})();
