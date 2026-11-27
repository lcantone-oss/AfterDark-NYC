/**
 * AfterDark NYC — Map-to-Card Interactive Navigation
 * Handles smooth scrolling and highlight when a venue marker is clicked on the Recommended Spots Map.
 */

window.dash_clientside = Object.assign({}, window.dash_clientside, {
    afterdark: {
        navigateToCard: function(clickData) {
            let safeId = null;
            let venueId = null;

            if (clickData && clickData.points && clickData.points.length) {
                const pt = clickData.points[0];
                if (pt.customdata && pt.customdata.length >= 2) {
                    venueId = String(pt.customdata[1]);
                    safeId = pt.customdata.length >= 3 ? String(pt.customdata[2]) : venueId.replace(/[\/\\]/g, '_');
                }
            }

            if (!safeId) {
                return window.dash_clientside.no_update;
            }

            function scrollToAndHighlight(attempts) {
                const card = document.getElementById('rec-card-' + safeId) ||
                             (venueId ? document.querySelector('[data-venue-id="' + venueId + '"]') : null);
                if (card) {
                    // Remove highlight from any previously highlighted card
                    const existing = document.querySelectorAll('.rec-card.card-highlighted');
                    existing.forEach(function(el) {
                        el.classList.remove('card-highlighted');
                    });

                    // Add purple highlight class
                    card.classList.add('card-highlighted');

                    // Check user preference for reduced motion
                    const prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

                    // Scroll matching card into view smoothly centered without horizontal shift
                    card.scrollIntoView({
                        behavior: prefersReduced ? 'auto' : 'smooth',
                        block: 'center',
                        inline: 'nearest'
                    });

                    // Remove highlight after 2.5 seconds
                    if (window._cardHighlightTimer) {
                        clearTimeout(window._cardHighlightTimer);
                    }
                    window._cardHighlightTimer = setTimeout(function() {
                        card.classList.remove('card-highlighted');
                    }, 2500);
                } else if (attempts > 0) {
                    setTimeout(function() {
                        scrollToAndHighlight(attempts - 1);
                    }, 80);
                }
            }

            scrollToAndHighlight(12);
            return window.dash_clientside.no_update;
        }
    }
});

// Reset scroll position to top-left and trigger Plotly resize when switching dashboard tabs
document.addEventListener('click', function(e) {
    const dockBtn = e.target && e.target.closest && e.target.closest('.dock-item');
    if (dockBtn) {
        window.scrollTo({ top: 0, left: 0, behavior: 'auto' });
        setTimeout(function() {
            window.dispatchEvent(new Event('resize'));
        }, 80);
    }
});

// Card-to-Map Reverse Navigation: Highlight map marker when a recommendation card is clicked
document.addEventListener('click', function(e) {
    // Ensure clicking website, directions, or other buttons inside cards does not trigger card selection
    if (!e.target || !e.target.closest) return;
    if (e.target.closest('a, button, input, select, textarea, .btn-direction, .btn-compare-travel')) {
        return;
    }

    const card = e.target.closest('.rec-card');
    if (!card) return;

    // Identify corresponding map marker using existing venue_id / safe_id
    const venueId = card.getAttribute('data-venue-id');
    const safeId = card.id ? card.id.replace('rec-card-', '') : null;
    if (!venueId && !safeId) return;

    // Highlight the selected card using existing card-highlighted styling
    if (window._cardHighlightTimer) {
        clearTimeout(window._cardHighlightTimer);
    }
    const existing = document.querySelectorAll('.rec-card.card-highlighted');
    existing.forEach(function(el) {
        el.classList.remove('card-highlighted');
    });
    card.classList.add('card-highlighted');

    // Display selected venue name above marker
    const nameEl = card.querySelector('.rec-name');
    const venueName = nameEl ? nameEl.innerText.trim() : '';

    if (window.dash_clientside && typeof window.dash_clientside.set_props === 'function') {
        window.dash_clientside.set_props('selected-venue-store', {
            data: {
                venue_id: venueId,
                safe_id: safeId,
                name: venueName,
                ts: Date.now()
            }
        });
    }
});

// Card Action Panels: Directions & More Details (mutually exclusive)
document.addEventListener('click', function(e) {
    if (!e.target || !e.target.closest) return;
    const btn = e.target.closest('.rec-toggle-directions, .rec-toggle-details');
    if (!btn) return;
    const card = btn.closest('.rec-card');
    if (!card) return;

    const isDir = btn.classList.contains('rec-toggle-directions');
    const targetPanel = card.querySelector(isDir ? '.rec-directions-panel' : '.rec-details-panel');
    const otherPanel = card.querySelector(isDir ? '.rec-details-panel' : '.rec-directions-panel');
    const otherBtn = card.querySelector(isDir ? '.rec-toggle-details' : '.rec-toggle-directions');

    if (otherPanel) otherPanel.classList.remove('is-open');
    if (otherBtn) otherBtn.classList.remove('is-active');

    if (targetPanel) {
        const willOpen = !targetPanel.classList.contains('is-open');
        targetPanel.classList.toggle('is-open', willOpen);
        btn.classList.toggle('is-active', willOpen);
    }
});
