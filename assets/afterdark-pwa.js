if ('serviceWorker' in navigator && window.isSecureContext) { window.addEventListener('load', () => navigator.serviceWorker.register('/afterdark-sw.js').catch(console.warn)); }
