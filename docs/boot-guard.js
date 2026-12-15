/* BoldUp Finance — Boot Guard & Diagnostics (CSP-safe external script) */
(function () {
  var startedAt = Date.now();
  var mounted = false;
  var errors = [];
  var stages = ['1/4 HTML carregado'];

  function updateStatusUI(stageText, isError) {
    var statusEl = document.getElementById('boldup-boot-status');
    if (statusEl) {
      statusEl.textContent = stageText;
      if (isError) statusEl.style.color = '#EF4444';
    }
  }

  function showDiagnostics(reason) {
    if (mounted) return;
    var root = document.getElementById('root');
    if (!root) return;
    var diag = document.getElementById('boldup-boot-diag');
    if (!diag) {
      diag = document.createElement('div');
      diag.id = 'boldup-boot-diag';
      diag.style.cssText =
        'margin-top:16px;max-width:440px;width:100%;text-align:left;background:#141418;border:1px solid #32323B;border-radius:12px;padding:14px;font-size:12px;color:#A1A1AA;line-height:1.5;';
      var box = root.firstElementChild || root;
      box.appendChild(diag);
    }

    while (diag.firstChild) diag.removeChild(diag.firstChild);

    var title = document.createElement('div');
    title.style.cssText = 'color:#EF4444;font-weight:700;margin-bottom:6px;';
    title.textContent = 'Diagnóstico de inicialização: ' + reason;
    diag.appendChild(title);

    var meta = document.createElement('div');
    meta.style.cssText = 'font-family:monospace;font-size:11px;margin-bottom:8px;word-break:break-all;';
    meta.textContent =
      'Origem: ' + window.location.origin + ' | URL: ' + window.location.pathname + ' | Etapas: ' + stages.join(' -> ');
    diag.appendChild(meta);

    if (errors.length > 0) {
      var errEl = document.createElement('div');
      errEl.style.cssText = 'color:#FAFAFA;background:#1F1215;border:1px solid #5C1D24;border-radius:8px;padding:8px;margin-bottom:10px;font-family:monospace;font-size:11px;word-break:break-word;';
      errEl.textContent = errors.slice(0, 3).join(' | ');
      diag.appendChild(errEl);
    }

    var hint = document.createElement('div');
    hint.style.cssText = 'margin-bottom:10px;';
    hint.textContent =
      'Se você estiver em um painel de prévia com cache antigo ou restrição de iframe, limpe o cache local do Service Worker ou abra em uma aba independente do navegador.';
    diag.appendChild(hint);

    var btnRow = document.createElement('div');
    btnRow.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap;';

    var reloadBtn = document.createElement('button');
    reloadBtn.type = 'button';
    reloadBtn.textContent = 'Recarregar agora';
    reloadBtn.style.cssText =
      'background:#E5192B;color:#FAFAFA;border:none;border-radius:8px;padding:8px 12px;font-weight:600;cursor:pointer;font-size:12px;';
    reloadBtn.onclick = function () {
      window.location.reload();
    };
    btnRow.appendChild(reloadBtn);

    var clearSwBtn = document.createElement('button');
    clearSwBtn.type = 'button';
    clearSwBtn.textContent = 'Limpar cache SW e recarregar';
    clearSwBtn.style.cssText =
      'background:#27272A;color:#FAFAFA;border:1px solid #3F3F46;border-radius:8px;padding:8px 12px;font-weight:600;cursor:pointer;font-size:12px;';
    clearSwBtn.onclick = function () {
      var tasks = [];
      if ('serviceWorker' in navigator) {
        tasks.push(
          navigator.serviceWorker.getRegistrations().then(function (regs) {
            return Promise.all(
              regs.map(function (r) {
                return r.unregister();
              })
            );
          })
        );
      }
      if ('caches' in window) {
        tasks.push(
          caches.keys().then(function (keys) {
            return Promise.all(
              keys.map(function (k) {
                return caches.delete(k);
              })
            );
          })
        );
      }
      Promise.all(tasks).finally(function () {
        window.location.reload();
      });
    };
    btnRow.appendChild(clearSwBtn);
    diag.appendChild(btnRow);
  }

  window.__boldupBootStage = function (label) {
    stages.push(label);
    updateStatusUI(label, false);
  };

  window.__boldupBootMounted = function () {
    mounted = true;
  };

  window.addEventListener('error', function (ev) {
    var msg = ev && ev.message ? ev.message : 'Erro ao carregar ou executar script.';
    if (ev && ev.target && ev.target.tagName === 'SCRIPT') {
      msg = 'Falha ao carregar módulo JS: ' + (ev.target.src || 'desconhecido');
    }
    errors.push(msg);
    if (!mounted) {
      updateStatusUI('Falha ao iniciar o módulo JavaScript.', true);
      showDiagnostics('Erro de carregamento/execução');
    }
  }, true);

  window.addEventListener('unhandledrejection', function (ev) {
    var reason = ev && ev.reason ? (ev.reason.message || String(ev.reason)) : 'Promessa rejeitada';
    errors.push(reason);
    if (!mounted) {
      updateStatusUI('Erro assíncrono na inicialização.', true);
      showDiagnostics('Promessa rejeitada no boot');
    }
  });

  window.__boldupBootStage('2/4 Carregando módulo principal...');

  window.setTimeout(function () {
    if (!mounted) {
      var elapsed = Math.round((Date.now() - startedAt) / 1000);
      updateStatusUI('Tempo limite de inicialização excedido (' + elapsed + 's).', true);
      showDiagnostics('Timeout (' + elapsed + 's) — módulo JS não montou o React');
    }
  }, 8000);
})();
