(() => {
    if (window.__adFavInstalled) return;
    window.__adFavInstalled = true;
    window.__adFavSet = window.__adFavSet || new Set();

    window.__adSyncFavHearts = (favSet) => {
        const saved = favSet || window.__adFavSet || new Set();
        document.querySelectorAll('[data-fav-vid]').forEach((btn) => {
            if (btn.getAttribute('data-fav-pending') === '1') return;
            const vid = String(btn.getAttribute('data-fav-vid') || '');
            const isSaved = saved.has(vid);
            if (btn.classList.contains('is-saved') !== isSaved) {
                btn.classList.toggle('is-saved', isSaved);
            }
            const nextPressed = isSaved ? 'true' : 'false';
            if (btn.getAttribute('aria-pressed') !== nextPressed) {
                btn.setAttribute('aria-pressed', nextPressed);
            }
            const lbl = btn.querySelector('.fav-yn-label');
            const nextText = isSaved ? 'Saved' : 'Save Venue';
            if (lbl && lbl.textContent !== nextText) {
                lbl.textContent = nextText;
            }
        });
    };

    document.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-fav-vid]');
        if (!btn) return;

        // Prevent rapid duplicate clicks while a toggle request is in flight
        if (btn.getAttribute('data-fav-pending') === '1') {
            e.stopPropagation();
            e.preventDefault();
            return;
        }

        // Only optimistically toggle if an authenticated session exists in localStorage
        let hasSession = false;
        try {
            const raw = localStorage.getItem('auth-session-store');
            const parsed = raw ? JSON.parse(raw) : null;
            hasSession = Boolean(parsed && parsed.access_token);
        } catch (err) {
            hasSession = false;
        }
        if (!hasSession) return;

        const vid = String(btn.getAttribute('data-fav-vid') || '');
        const nextSaved = !btn.classList.contains('is-saved');
        if (nextSaved) {
            window.__adFavSet.add(vid);
        } else {
            window.__adFavSet.delete(vid);
        }

        document.querySelectorAll(`[data-fav-vid="${CSS.escape(vid)}"]`).forEach((el) => {
            el.setAttribute('data-fav-pending', '1');
            setTimeout(() => el.removeAttribute('data-fav-pending'), 2500);
            el.classList.toggle('is-saved', nextSaved);
            el.setAttribute('aria-pressed', nextSaved ? 'true' : 'false');
            const lbl = el.querySelector('.fav-yn-label');
            const nextText = nextSaved ? 'Saved' : 'Save Venue';
            if (lbl && lbl.textContent !== nextText) lbl.textContent = nextText;
        });
    }, true);
})();
