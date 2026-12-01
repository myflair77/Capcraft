/* QWebChannel compatibility bridge for Windows Edge WebView2 (no QtWebEngine needed). */
(() => {
    if (!window.chrome || !window.chrome.webview) return;

    let nextId = 1;
    const pending = new Map();
    const signalListeners = new Map();

    window.chrome.webview.addEventListener('message', (event) => {
        let msg = event.data;
        if (typeof msg === 'string') {
            try { msg = JSON.parse(msg); } catch (_) { return; }
        }
        if (!msg || typeof msg !== 'object') return;
        if (msg.type === 'reply' && msg.id != null) {
            const cb = pending.get(msg.id);
            if (cb) {
                pending.delete(msg.id);
                try { cb(msg.result); } catch (e) { console.error(e); }
            }
        } else if (msg.type === 'signal' && msg.signal) {
            const list = signalListeners.get(msg.signal);
            if (list) {
                const args = Array.isArray(msg.args) ? msg.args : [];
                list.forEach((fn) => {
                    try { fn(...args); } catch (e) { console.error(e); }
                });
            }
        }
    });

    const SIGNAL_NAMES = new Set(['ocr_finished', 'ocr_retry', 'ocr_formatted']);

    function makeSignal(name) {
        return {
            connect(fn) {
                if (typeof fn !== 'function') return;
                if (!signalListeners.has(name)) signalListeners.set(name, []);
                signalListeners.get(name).push(fn);
            },
            disconnect(fn) {
                const list = signalListeners.get(name);
                if (!list) return;
                const idx = list.indexOf(fn);
                if (idx >= 0) list.splice(idx, 1);
            }
        };
    }

    function createBackendProxy(objName) {
        return new Proxy({}, {
            get(_target, prop) {
                if (typeof prop !== 'string') return undefined;
                if (prop === 'then') return undefined;
                if (SIGNAL_NAMES.has(prop)) return makeSignal(prop);
                return (...rawArgs) => {
                    let cb = null;
                    const args = rawArgs.slice();
                    if (args.length > 0 && typeof args[args.length - 1] === 'function') {
                        cb = args.pop();
                    }
                    const id = cb ? (nextId++) : null;
                    if (cb) pending.set(id, cb);
                    window.chrome.webview.postMessage({
                        type: 'call',
                        id,
                        object: objName,
                        method: prop,
                        args
                    });
                };
            }
        });
    }

    window.close = function () {
        window.chrome.webview.postMessage({ type: 'window_close' });
    };

    window.qt = window.qt || { webChannelTransport: { __webview2: true } };
    window.QWebChannel = function (_transport, callback) {
        const channel = { objects: { pyBackend: createBackendProxy('pyBackend') } };
        if (typeof callback === 'function') {
            setTimeout(() => callback(channel), 0);
        }
        return channel;
    };
})();
