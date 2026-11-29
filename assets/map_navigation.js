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
    const spotifyBtn = e.target && e.target.closest && e.target.closest('a[href="/spotify/login"]');
    if (spotifyBtn) {
        try { sessionStorage.setItem('ad_spotify_scroll_mix', '1'); } catch (err) {}
        document.documentElement.classList.add('ad-spotify-returning');
        setTimeout(function() {
            document.documentElement.classList.remove('ad-spotify-returning');
        }, 10000);
        return;
    }
    const venueBtn = e.target && e.target.closest && e.target.closest('.btn-make-my-night, .auth-fav-open-btn');
    if (venueBtn) {
        const content = document.getElementById('your-night-content');
        const container = document.getElementById('page-your-night-container');
        if (content) content.classList.add('yn-is-loading');
        if (container) container.classList.add('yn-container-loading');
        if (window._ynLoadingTimer) clearTimeout(window._ynLoadingTimer);
        window._ynLoadingTimer = setTimeout(function() {
            if (content) content.classList.remove('yn-is-loading');
            if (container) container.classList.remove('yn-container-loading');
        }, 8000);
    }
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

// Force Advanced Search neighborhood dropdown (#recs-neighborhood-filter) to always open downward
document.addEventListener('pointerdown', function(e) {
    const trigger = e.target && e.target.closest && e.target.closest('#recs-neighborhood-filter');
    if (!trigger) return;
    const rect = trigger.getBoundingClientRect();
    const needed = rect.bottom + 260 - window.innerHeight;
    if (needed > 0) {
        window.scrollBy({ top: needed, left: 0, behavior: 'instant' });
    }
}, true);

document.addEventListener('click', function(e) {
    const trigger = e.target && e.target.closest && e.target.closest('#recs-neighborhood-filter');
    if (!trigger) return;
    requestAnimationFrame(function() {
        const menu = document.querySelector('.dash-dropdown-content[data-side="top"]');
        if (!menu) return;
        const wrapper = menu.closest('[data-radix-popper-content-wrapper]');
        const rect = trigger.getBoundingClientRect();
        if (wrapper) {
            wrapper.style.transform = 'translate3d(' + Math.round(rect.left) + 'px, ' + Math.round(rect.bottom + window.scrollY + 4) + 'px, 0)';
            wrapper.style.top = '0px';
            wrapper.style.left = '0px';
        }
        menu.setAttribute('data-side', 'bottom');
    });
});

// Mobile-only Insights Plotly layout adjustments (<= 767px) to prevent label/legend overlap
(function() {
    function applyMobileInsightsLayout() {
        if (window.innerWidth > 767 || typeof window.Plotly === 'undefined') return;
        const boroChart = document.querySelector('#insights-borough-chart .js-plotly-plot');
        if (boroChart && boroChart.layout && boroChart.layout.xaxis) {
            window.Plotly.relayout(boroChart, {
                'margin.t': 46,
                'margin.b': 115,
                'margin.l': 32,
                'margin.r': 12,
                'xaxis.tickangle': -35,
                'xaxis.tickfont.size': 9.5,
                'legend.x': 0.5,
                'legend.xanchor': 'center',
                'legend.y': -0.34,
                'legend.yanchor': 'top',
                'legend.font.size': 10
            }).catch(function() {});
        }
        const donutChart = document.querySelector('#insights-borough-donut .js-plotly-plot');
        if (donutChart && donutChart.layout) {
            window.Plotly.relayout(donutChart, {
                'margin.l': 20,
                'margin.r': 20,
                'margin.t': 48,
                'margin.b': 20
            }).catch(function() {});
        }
    }
    window.addEventListener('resize', applyMobileInsightsLayout);
    document.addEventListener('click', function(e) {
        if (e.target && e.target.closest && (e.target.closest('#dock-btn-insights') || e.target.closest('#insights-borough-donut'))) {
            setTimeout(applyMobileInsightsLayout, 180);
        }
    });
    setTimeout(applyMobileInsightsLayout, 600);
})();
