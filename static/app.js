(() => {
  'use strict';

  // ==================== v1.1.0 AUTH & CSRF FETCH HELPER ====================
  let csrfToken = '';
  let isAuthenticated = false;
  let authMode = 'login';

  async function apiFetch(url, opts) {
    const o = Object.assign({ credentials: 'same-origin', cache: 'no-store' }, opts || {});
    const method = String(o.method || 'GET').toUpperCase();
    const headers = Object.assign({}, o.headers || {});
    if (method !== 'GET' && method !== 'HEAD' && csrfToken) {
      headers['X-CSRF-Token'] = csrfToken;
    }
    o.headers = headers;
    const res = await fetch(url, o);
    if (res.status === 401 && !url.startsWith('/api/auth/')) {
      isAuthenticated = false;
      csrfToken = '';
      showAuthOverlay('login');
    }
    return res;
  }


  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');

  const ICONS = {
    chat: '<svg class="ic" viewBox="0 0 24 24"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
    cpu: '<svg class="ic" viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/></svg>',
    image: '<svg class="ic" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/></svg>',
    flow: '<svg class="ic" viewBox="0 0 24 24"><circle cx="5" cy="6" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M7.5 6h9M6.3 8.2 10.6 15.8M17.7 8.2 13.4 15.8"/></svg>',
    voice: '<svg class="ic" viewBox="0 0 24 24"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2M12 19v3"/></svg>',
    api: '<svg class="ic" viewBox="0 0 24 24"><path d="M4 17l6-5-6-5M12 19h8"/></svg>',
    shield: '<svg class="ic" viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
    server: '<svg class="ic" viewBox="0 0 24 24"><rect x="2" y="3" width="20" height="7" rx="2"/><rect x="2" y="14" width="20" height="7" rx="2"/><circle cx="6" cy="6.5" r="1"/><circle cx="6" cy="17.5" r="1"/></svg>',
    spark: '<svg class="ic" viewBox="0 0 24 24"><path d="m12 3 1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2Z"/></svg>',
    wrench: '<svg class="ic" viewBox="0 0 24 24"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>',
    activity: '<svg class="ic" viewBox="0 0 24 24"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>',
  };

  function formatServiceKind(s) {
    if (s.kind === 'systemd') {
      return tr('kind_systemd', 'Systemdienst') + (s.unit ? ' · ' + s.unit : '');
    }
    if (s.kind === 'docker') {
      return tr('kind_docker', 'Docker-Container') + (s.container ? ' · ' + s.container : '');
    }
    return tr('kind_webapp', 'Web-App') + (s.port ? ' · Port ' + s.port : '');
  }

  function formatServiceKindBadge(kind) {
    if (kind === 'systemd') return tr('kind_systemd', 'Systemdienst');
    if (kind === 'docker') return tr('kind_docker', 'Docker-Container');
    return tr('kind_webapp', 'Web-App');
  }

  function localizeDesc(desc) {
    const map = {
      'Lokale LLM-Engine': 'desc_ollama',
      'Lokaler KI-Chat & Dokumente': 'desc_openwebui',
      'Lokale Bild- & Videogenerierung': 'desc_comfyui',
      'Lokale Automationen & Flows': 'desc_n8n',
    };
    return map[desc] ? tr(map[desc], desc) : desc;
  }


  const tr = (key, fallback) => (window.KallubiI18n ? window.KallubiI18n.t(key, fallback) : (fallback || key));
  let pollTimer = null;
  let currentPollMs = 10000;

  function getTheme() {
    return document.documentElement.dataset.theme === 'light' ? 'light' : 'dark';
  }

  function applyTheme(theme) {
    const clean = theme === 'light' ? 'light' : 'dark';
    document.documentElement.dataset.theme = clean;
    try { localStorage.setItem('kallubi_hub_theme', clean); } catch (_) {}
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', clean === 'light' ? '#F6F4EE' : '#09090D');
    [['btn-theme-dark', 'btn-theme-light'], ['set-theme-dark', 'set-theme-light']].forEach(([dId, lId]) => {
      const d = $(dId);
      const l = $(lId);
      if (d) d.classList.toggle('active', clean === 'dark');
      if (l) l.classList.toggle('active', clean === 'light');
    });
  }

  function setDrawerOpen(open) {
    const sb = $('sidebar');
    const bd = $('sidebar-backdrop');
    const btn = $('btn-mobile-menu');
    if (sb) sb.classList.toggle('open', !!open);
    if (bd) bd.classList.toggle('hidden', !open);
    if (btn) btn.setAttribute('aria-expanded', open ? 'true' : 'false');
  }

  function setBar(id, pct) {
    const el = $(id);
    if (!el) return;
    const clamped = Math.max(0, Math.min(100, Number(pct) || 0));
    el.style.width = clamped + '%';
    el.classList.remove('warn', 'hot');
    if (clamped >= 90) el.classList.add('hot');
    else if (clamped >= 75) el.classList.add('warn');
  }

  function syncB60PollInterval(seconds) {
    try {
      if (window.KallubiB60 && typeof window.KallubiB60.setPollInterval === 'function') {
        window.KallubiB60.setPollInterval(seconds);
      } else {
        window.dispatchEvent(new CustomEvent('kallubi:poll-interval', { detail: seconds }));
      }
    } catch (_) {}
  }

  function setPollingInterval(seconds) {
    const s = Math.max(3, Math.min(60, Number(seconds) || 10));
    syncB60PollInterval(s);
    const ms = s * 1000;
    if (pollTimer && currentPollMs === ms) return;
    currentPollMs = ms;
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(() => { if (isAuthenticated) { fetchStatus(false); if (typeof loadTelemetryHistory === 'function') loadTelemetryHistory(); } }, currentPollMs);
  }

  function renderThermalCard(cardId, valId, badgeId, subId, tempC, powerW, label) {
    const card = $(cardId);
    if (!card) return;
    const vEl = $(valId);
    const bEl = $(badgeId);
    const sEl = $(subId);
    card.classList.remove('thermal-cool', 'thermal-warm', 'thermal-hot', 'thermal-na');

    const hasTemp = typeof tempC === 'number' && !Number.isNaN(tempC);
    const hasPower = typeof powerW === 'number' && !Number.isNaN(powerW);

    card.classList.toggle('hidden', !hasTemp);
    if (!hasTemp) return false;

    if (vEl) vEl.textContent = tempC.toFixed(1).replace('.0', '') + ' °C';
    if (tempC > 80) {
      card.classList.add('thermal-hot');
      if (bEl) bEl.textContent = tr('temp_hot', 'Hoch');
    } else if (tempC >= 65) {
      card.classList.add('thermal-warm');
      if (bEl) bEl.textContent = tr('temp_warm', 'Erhöht');
    } else {
      card.classList.add('thermal-cool');
      if (bEl) bEl.textContent = tr('temp_cool', 'Normal');
    }
    if (sEl) {
      sEl.textContent = hasPower
        ? (label + ' · ' + powerW.toFixed(1).replace('.0', '') + ' W')
        : (label + ' · Live-Sensor');
    }
    return true;
  }

  function renderPowerCard(cpuW, gpuW) {
    const card = $('thermal-power-card');
    if (!card) return;
    const hasCpu = typeof cpuW === 'number' && !Number.isNaN(cpuW);
    const hasGpu = typeof gpuW === 'number' && !Number.isNaN(gpuW);
    const totalEl = $('total-power-val');
    const subEl = $('power-breakdown-sub');
    const cpuLegacy = $('cpu-power-val');
    const gpuLegacy = $('gpu-power-val');

    if (cpuLegacy) cpuLegacy.textContent = hasCpu ? (cpuW.toFixed(1).replace('.0', '') + ' W') : '— W';
    if (gpuLegacy) gpuLegacy.textContent = hasGpu ? (gpuW.toFixed(1).replace('.0', '') + ' W') : '— W';

    card.classList.remove('thermal-power-ok', 'thermal-na');
    const hasAny = hasCpu || hasGpu;
    card.classList.toggle('hidden', !hasAny);
    if (!hasAny) return false;

    const sum = (hasCpu ? cpuW : 0) + (hasGpu ? gpuW : 0);
    card.classList.add('thermal-power-ok');
    if (totalEl) totalEl.textContent = sum.toFixed(1).replace('.0', '') + ' W';
    if (subEl) {
      const parts = [];
      if (hasCpu) parts.push('CPU ' + cpuW.toFixed(1).replace('.0', '') + ' W');
      if (hasGpu) parts.push('GPU ' + gpuW.toFixed(1).replace('.0', '') + ' W');
      subEl.textContent = parts.join(' · ');
    }
    return true;
  }

  function renderActivityPill(data) {
    const pill = $('activity-pill');
    const txt = $('activity-text');
    const vram = $('activity-vram');
    if (!pill || !txt) return;
    const act = data.llm_activity || {};
    pill.classList.remove('is-idle', 'is-busy', 'is-comfy', 'is-offline');

    const modelShort = act.model ? String(act.model).split('/').pop().slice(0, 22) : '';
    if (act.state === 'active' || act.busy) {
      pill.classList.add('is-busy');
      txt.textContent = (modelShort ? modelShort + ' · ' : '') + tr('activity_busy', 'Rechnet aktiv');
    } else if (act.state === 'comfyui') {
      pill.classList.add('is-comfy');
      txt.textContent = tr('activity_comfy', 'ComfyUI-Modus');
    } else if (act.state === 'idle') {
      pill.classList.add('is-idle');
      txt.textContent = (modelShort ? modelShort + ' · ' : '') + tr('activity_idle', 'Bereit');
    } else {
      pill.classList.add('is-offline');
      txt.textContent = tr('activity_offline', 'Inaktiv');
    }

    if (vram) {
      if (act.vram_used_gb != null && act.vram_total_gb != null) {
        vram.textContent = act.vram_used_gb + '/' + act.vram_total_gb + ' GB';
        vram.classList.remove('hidden');
      } else {
        vram.classList.add('hidden');
      }
    }
  }

  let lastStatus = null;
  let draftConfig = null;
  let savedConfigJson = '';
  let lastDiscovery = null;
  let pendingSwitchProfileId = null;
  let toastTimer = null;

  // ==================== HELPERS ====================
  function showToast(msg, type = 'ok') {
    const t = $('toast');
    t.textContent = msg;
    t.className = 'toast ' + type;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.add('hidden'), 3400);
  }

  function formatUptime(sec) {
    if (!sec || sec < 60) return '< 1m';
    const d = Math.floor(sec / 86400);
    const h = Math.floor((sec % 86400) / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const dayUnit = (window.KallubiI18n && window.KallubiI18n.t) ? window.KallubiI18n.t('unit_day') : 'd';
    return (d ? d + dayUnit + ' ' : '') + (h ? h + 'h ' : '') + m + 'm';
  }

  function setRing(ringId, pct) {
    const el = $(ringId);
    if (!el) return;
    const clamped = Math.max(0, Math.min(100, Number(pct) || 0));
    const C = 251.33;
    el.setAttribute('stroke-dashoffset', (C - (C * clamped) / 100).toFixed(2));
    if (clamped >= 88) el.setAttribute('stroke', 'var(--err)');
    else if (clamped >= 70) el.setAttribute('stroke', 'var(--gold)');
    else el.setAttribute('stroke', 'var(--ok)');
  }

  function resolveServiceUrl(svc, proxyMap) {
    if (svc.url && (svc.url.startsWith('http://') || svc.url.startsWith('https://'))) {
      return { href: svc.url, portLabel: svc.port ? ':' + svc.port : 'Extern' };
    }
    if (!svc.port) return { href: null, portLabel: '—' };
    const host = (lastStatus && lastStatus.host_override) ? lastStatus.host_override : (window.location.hostname || '127.0.0.1');
    const proto = window.location.protocol === 'https:' ? 'https:' : 'http:';
    const isLocal = host === '127.0.0.1' || host === 'localhost';
    const mapped = (!isLocal && proxyMap && proxyMap[String(svc.port)]) ? proxyMap[String(svc.port)] : svc.port;
    return { href: proto + '//' + host + ':' + mapped, portLabel: ':' + mapped };
  }

  function renderBrandTitle(title) {
    const clean = String(title || 'Kallubi AI Hub').trim();
    const parts = clean.split(/\s+/);
    if (parts.length >= 2) {
      return esc(parts[0]) + ' <span>' + esc(parts.slice(1).join(' ')) + '</span>';
    }
    return '<span>' + esc(clean) + '</span>';
  }

  // ==================== TABS ====================
  function switchTab(name) {
    // Unified start screen: the former Cockpit lives inside the B60 start panel.
    if (name === 'cockpit' && $('panel-b60')) name = 'b60';
    document.querySelectorAll('.tab-btn').forEach((b) => {
      const on = b.dataset.tab === name;
      b.classList.toggle('active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    document.querySelectorAll('.tab-panel').forEach((p) => {
      p.classList.toggle('active', p.id === 'panel-' + name);
    });
    setDrawerOpen(false);
    if (name === 'settings' && !draftConfig) {
      loadConfigIntoSettings();
    }
    if (name === 'files') {
      loadFilesRoots();
      loadLogSources();
    }
    if (name === 'actions') {
      loadQuickActions();
    }
    if (name === 'terminal') {
      loadTerminalStatus();
    }
  }

  document.querySelectorAll('.tab-btn').forEach((btn) => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });

  // ==================== MODALS ====================
  function openModal(id) { $(id).classList.remove('hidden'); }
  function closeModal(id) { $(id).classList.add('hidden'); }

  document.querySelectorAll('[data-close]').forEach((btn) => {
    btn.addEventListener('click', () => closeModal(btn.dataset.close));
  });
  document.querySelectorAll('.modal-backdrop').forEach((bg) => {
    bg.addEventListener('click', (e) => { if (e.target === bg) bg.classList.add('hidden'); });
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      document.querySelectorAll('.modal-backdrop:not(.hidden)').forEach((m) => m.classList.add('hidden'));
    }
  });

  // ==================== RENDER COCKPIT ====================
  function renderStatus(data) {
    lastStatus = data;
    window.KallubiLinkContext = {
      host_override: (data && data.host_override) || '',
      proxy_port_map: (data && data.proxy_port_map) || {},
    };
    window.KallubiResolveServiceUrl = (svc) => resolveServiceUrl(svc, (lastStatus && lastStatus.proxy_port_map) || {});
    if (typeof renderAlertsBanner === 'function') renderAlertsBanner(data.alerts || []);

    // Topbar
    document.title = data.title || 'Kallubi AI Hub';
    $('brand-title').innerHTML = renderBrandTitle(data.title);
    if ($('mobile-brand-title')) $('mobile-brand-title').textContent = data.title || 'Kallubi AI Hub';
    const badgeEl = $('brand-badge');
    if (data.badge) {
      badgeEl.textContent = data.badge;
      badgeEl.classList.remove('hidden');
    } else {
      badgeEl.classList.add('hidden');
    }
    $('host-name').textContent = data.host || 'localhost';
    $('last-updated').textContent = new Date().toLocaleTimeString(uiLocale());

    // Optional Webhook Tab
    const wh = data.webhook || {};
    const whBtn = $('tab-btn-webhook');
    const bentoRightBtn = $('btn-bento-right');
    const bentoRightTxt = $('btn-bento-right-text');
    if (wh.enabled) {
      whBtn.classList.remove('hidden');
      $('tab-label-webhook').textContent = wh.name || 'Webhook';
      $('wh-panel-title').textContent = tFmt('wh_title_send', { name: wh.name || 'Webhook' });
      $('wh-panel-sub').textContent = translateDefaultSubtitle(wh.subtitle) || tKey('wh_panel_sub', 'Direkt eine Nachricht über dein Webhook-Plugin senden');
      bentoRightTxt.textContent = tFmt('wh_bento_send', { name: wh.name || 'Webhook' });
      bentoRightBtn.querySelector('svg').innerHTML = '<path d="M22 2L11 13"/><path d="M22 2L15 22L11 13L2 9L22 2Z"/>';
      bentoRightBtn.dataset.action = 'webhook';
    } else {
      whBtn.classList.add('hidden');
      if ($('panel-webhook').classList.contains('active')) switchTab('cockpit');
      bentoRightTxt.textContent = tr('btn_settings', 'Einstellungen');
      bentoRightBtn.querySelector('svg').innerHTML = '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"/>';
      bentoRightBtn.dataset.action = 'settings';
    }

    // Status Pill & Model Pill
    const sp = $('status-pill');
    const spText = $('status-pill-text');
    const activeProfile = (data.profiles || []).find((p) => p.id === data.active_profile_id);
    const spSub = $('sidebar-profile-line');
    if (data.total_count === 0) {
      sp.className = 'sidebar-status';
      spText.textContent = tr('status_online', 'Online') + ' · ' + tr('activity_idle', 'Bereit');
      if (spSub) spSub.textContent = data.host || 'Lokal';
    } else if (data.active_count === 0) {
      sp.className = 'sidebar-status warn';
      spText.textContent = '0 / ' + data.total_count + ' ' + tr('hero_busy', 'aktiv').toLowerCase();
      if (spSub) spSub.textContent = activeProfile ? activeProfile.name : (data.host || 'Lokal');
    } else {
      sp.className = 'sidebar-status';
      spText.textContent = tr('status_online', 'Online') + ' · ' + data.active_count + '/' + data.total_count;
      if (spSub) spSub.textContent = activeProfile ? activeProfile.name : (data.active_model || (data.host || 'Lokal'));
    }

    const mp = $('model-pill');
    if (data.active_model) {
      $('model-pill-text').textContent = data.active_model;
      mp.classList.remove('hidden');
    } else {
      mp.classList.add('hidden');
    }

    // Hero
    const hw = data.hardware || {};
    $('hero-hardware').textContent = (hw.display_label || hw.label || tKey('hero_local_system', 'Lokales System')).toUpperCase();
    const hb = $('hero-badge');

    const profilesBox = $('hero-right-profiles');
    const actionsBox = $('hero-right-actions');

    if (data.show_mode_switcher && data.profiles && data.profiles.length > 0) {
      profilesBox.classList.remove('hidden');
      actionsBox.classList.add('hidden');
      hb.className = 'eyebrow-pill';
      hb.textContent = activeProfile ? activeProfile.name.toUpperCase() : tKey('hero_profile_ready', 'PROFIL BEREIT');
      $('hero-title').textContent = activeProfile
        ? tFmt('hero_profile_active', { name: activeProfile.name })
        : tKey('hero_profile_choose', 'Arbeitsprofil wählen');
      $('hero-sub').textContent = activeProfile && activeProfile.description
        ? activeProfile.description
        : tKey('hero_profile_choose_sub', 'Wechsle per Klick zwischen deinen konfigurierten GPU- & Arbeitsprofilen.');

      profilesBox.innerHTML = data.profiles.map((p) => {
        const isAct = p.id === data.active_profile_id;
        return '<button class="profile-btn' + (isAct ? ' active' : '') + '" type="button" data-switch-profile="' + esc(p.id) + '">'
          + (ICONS[p.icon] || ICONS.spark)
          + '<span>' + esc(p.name) + '</span></button>';
      }).join('');

      profilesBox.querySelectorAll('[data-switch-profile]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const targetId = btn.dataset.switchProfile;
          if (targetId === data.active_profile_id) return;
          const isBusy = !!(data.llm_activity && data.llm_activity.busy);
          if (isBusy) {
            const targetProf = (data.profiles || []).find((x) => x.id === targetId);
            pendingSwitchProfileId = targetId;
            $('profile-modal-title').textContent = tr('switch_title', 'GPU-Modus wechseln?');
            $('profile-modal-sub').textContent = targetProf ? targetProf.name : targetId;
            $('profile-modal-copy').textContent = tr('switch_sub', 'Aktive GPU-Dienste werden sauber umgeschaltet.');
            $('switch-busy-warn').classList.remove('hidden');
            $('profile-direct-link').classList.add('hidden');
            const bw = $('switch-busy-warn'); if (bw) bw.classList.toggle('hidden', !(data.llm_activity && data.llm_activity.busy));
          openModal('profile-modal');
          } else {
            handleProfileSwitch(targetId);
          }
        });
      });
    } else {
      profilesBox.classList.add('hidden');
      actionsBox.classList.toggle('hidden', data.total_count === 0);
      if (data.total_count === 0) {
        hb.className = 'eyebrow-pill';
        hb.textContent = tr('hero_setup_badge', 'ERSTEINRICHTUNG');
        $('hero-title').textContent = tr('hero_setup_title', 'Bereit für deine lokalen KI-Werkzeuge');
        $('hero-sub').textContent = tr('hero_setup_sub', 'Starte die Auto-Erkennung, um Ollama, Open WebUI, ComfyUI, n8n & Co. automatisch einzubinden.');
      } else {
        hb.className = data.active_count > 0 ? 'mode-badge ok' : 'mode-badge warn';
        hb.textContent = data.active_count + ' / ' + data.total_count + ' ' + tr('hero_busy', 'AKTIV');
        $('hero-title').textContent = data.active_model
          ? tr('activity_idle', 'Bereit') + ' · ' + data.active_model
          : tr('hero_title_default', 'Lokales KI-Cockpit');
        $('hero-sub').textContent = tr('hero_sub_default', 'Alle lokalen Dienste, GPU-Modi und Hardware-Sensoren auf einen Blick.');
      }
    }

    // Onboarding empty state
    $('onboarding-card').classList.toggle('hidden', data.total_count > 0);

    // Quick-Launch Grid (configured services + Voice & System-Diagnose)
    const quickServices = (data.services || []).filter((s) => s.show_in_quick);
    const qSec = $('quick-section');
    const qGrid = $('quick-grid');
    qSec.classList.remove('hidden');
    const host = window.location.hostname || '127.0.0.1';
    const hasProxy = data.proxy_port_map && Object.keys(data.proxy_port_map).length > 0 && host !== '127.0.0.1' && host !== 'localhost';
    $('access-hint').textContent = host + ' · ' + (hasProxy ? 'LAN-Proxy' : 'Local');

    const svcTiles = quickServices.map((s) => {
      const res = resolveServiceUrl(s, data.proxy_port_map);
      const isOnline = s.state === 'active';
      const isPaused = !!s.paused_by_profile;
      const pillClass = isOnline ? 'active' : (isPaused ? 'inactive' : 'failed');
      const stLabel = isOnline ? 'Online' : (isPaused ? tr('svc_paused', 'Pausiert') : 'Offline');
      const iconSvg = ICONS[s.icon] || ICONS.server;

      if (isPaused && s.profile_id) {
        return '<button class="quick-tile" type="button" data-paused-svc="' + esc(s.id) + '" data-target-profile="' + esc(s.profile_id) + '" data-direct-href="' + esc(res.href || '') + '">'
          + '<div class="quick-tile-top"><div class="quick-icon">' + iconSvg + '</div>'
          + '<span class="state-pill inactive">' + esc(stLabel) + '</span></div>'
          + '<div><h3 class="quick-name">' + esc(s.name) + '</h3><p class="quick-desc">' + esc(localizeDesc(s.description || s.category)) + '</p></div>'
          + '<div class="quick-foot"><span>' + esc(tr('quick_one_click_switch', '1-Klick Umschalten')) + '</span><span class="quick-arrow">' + esc(tr('quick_activate', 'Aktivieren')) + ' →</span></div>'
          + '</button>';
      }
      const tagOpen = res.href
        ? '<a class="quick-tile" href="' + esc(res.href) + '" target="_blank" rel="noopener">'
        : '<button class="quick-tile" type="button" data-open-diag="1">';
      const tagClose = res.href ? '</a>' : '</button>';
      return tagOpen
        + '<div class="quick-tile-top"><div class="quick-icon">' + iconSvg + '</div>'
        + '<span class="state-pill ' + pillClass + '">' + esc(stLabel) + '</span></div>'
        + '<div><h3 class="quick-name">' + esc(s.name) + '</h3><p class="quick-desc">' + esc(localizeDesc(s.description || s.category)) + '</p></div>'
        + '<div class="quick-foot"><span class="mono">' + esc(res.portLabel) + '</span><span class="quick-arrow">' + (res.href ? (esc(tr('svc_open', 'Öffnen')) + ' →') : (esc(tr('btn_diagnose', 'Diagnose')) + ' →')) + '</span></div>'
        + tagClose;
    });

    const starterTiles = (data.total_count === 0) ? [
      {
        name: 'Ollama',
        href: 'https://ollama.com',
        icon: ICONS.cpu,
        desc: tr('starter_ollama_desc', 'Lokale Sprachmodelle mit einem Befehl starten (Port 11434)'),
      },
      {
        name: 'LM Studio',
        href: 'https://lmstudio.ai',
        icon: ICONS.spark,
        desc: tr('starter_lmstudio_desc', 'Einfache Desktop-App zum Laden & Testen lokaler KI-Modelle'),
      },
      {
        name: 'Open WebUI',
        href: 'https://docs.openwebui.com',
        icon: ICONS.chat,
        desc: tr('starter_openwebui_desc', 'Privates Chat-Fenster im Browser für deine lokalen Modelle'),
      },
    ].map((st) => '<a class="quick-tile starter-tile" href="' + st.href + '" target="_blank" rel="noopener">'
      + '<div class="quick-tile-top"><div class="quick-icon">' + st.icon + '</div>'
      + '<span class="state-pill inactive">' + esc(tr('starter_badge', 'Empfohlen')) + '</span></div>'
      + '<div><h3 class="quick-name">' + esc(st.name) + '</h3><p class="quick-desc">' + esc(st.desc) + '</p></div>'
      + '<div class="quick-foot"><span>' + esc(tr('starter_foot', 'Kostenlos & lokal')) + '</span><span class="quick-arrow">' + esc(tr('starter_link', 'Website →')) + '</span></div>'
      + '</a>') : [];

    const diagTile = '<button id="btn-open-diag" class="quick-tile" type="button" data-open-diag="1">'
      + '<div class="quick-tile-top"><div class="quick-icon">' + ICONS.activity + '</div>'
      + '<span class="state-pill active">' + esc(tr('diag_badge_live', 'Live')) + '</span></div>'
      + '<div><h3 class="quick-name">' + esc(tr('quick_diag_name', 'System-Diagnose')) + '</h3>'
      + '<p class="quick-desc">' + esc(tr('quick_diag_desc', 'Ports, Dienste & Hardware-Sensoren prüfen')) + '</p></div>'
      + '<div class="quick-foot"><span>' + esc(tr('diag_foot', 'System-Check')) + '</span><span class="quick-arrow">' + esc(tr('svc_start', 'Starten')) + ' →</span></div>'
      + '</button>';

    qGrid.innerHTML = svcTiles.join('') + starterTiles.join('') + diagTile;

    qGrid.querySelectorAll('[data-paused-svc]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const svc = (data.services || []).find((x) => x.id === btn.dataset.pausedSvc);
        const targetProf = (data.profiles || []).find((x) => x.id === btn.dataset.targetProfile);
        pendingSwitchProfileId = btn.dataset.targetProfile;
        $('profile-modal-title').textContent = tFmt('profile_paused_named', { name: svc ? svc.name : tKey('svc_generic', 'Dienst') });
        $('profile-modal-sub').textContent = tFmt('profile_belongs', { name: targetProf ? targetProf.name : pendingSwitchProfileId });
        $('profile-modal-copy').textContent = tFmt('profile_switch_question', { name: targetProf ? targetProf.name : pendingSwitchProfileId });
        const direct = $('profile-direct-link');
        if (btn.dataset.directHref) {
          direct.href = btn.dataset.directHref;
          direct.classList.remove('hidden');
        } else {
          direct.classList.add('hidden');
        }
        const bw = $('switch-busy-warn');
        if (bw) bw.classList.toggle('hidden', !(data.llm_activity && data.llm_activity.busy));
        openModal('profile-modal');
      });
    });
    qGrid.querySelectorAll('[data-open-diag]').forEach((b) => b.addEventListener('click', openDiagnostics));

    // Services List
    $('svc-count').textContent = data.active_count + ' / ' + data.total_count + ' ' + tr('hero_busy', 'aktiv').toLowerCase();
    const listEl = $('services-list');
    if (!data.services || data.services.length === 0) {
      listEl.innerHTML = '<div class="empty-msg">' + esc(tKey('services_empty', 'No services enabled yet. Click "Scan system now" above or add a service in Settings.')) + '</div>';
    } else {
      listEl.innerHTML = data.services.map((s) => {
        const st = s.state || 'unknown';
        const pillText = st === 'active' ? tr('svc_running', 'Aktiv') : (s.paused_by_profile ? tr('svc_paused', 'Pausiert') : (st === 'inactive' ? tr('svc_stopped', 'Inaktiv') : (st === 'failed' ? tr('toast_error', 'Fehler') : tr('svc_unknown', 'Unbekannt'))));
        const subMeta = formatServiceKind(s);
        return '<div class="svc-row">'
          + '<div class="svc-left"><span class="dot ' + esc(st) + '"></span>'
          + '<div class="svc-names"><span class="svc-name">' + esc(s.name) + '</span>'
          + '<span class="svc-unit">' + esc(subMeta) + '</span></div></div>'
          + '<div class="svc-right">'
          + (s.port ? '<span class="svc-port">:' + esc(s.port) + '</span>' : '')
          + '<span class="state-pill ' + esc(st) + '">' + esc(pillText) + '</span></div></div>';
      }).join('');
    }

    // Telemetry Bars & Thermal/Power Trio
    const sys = data.system || {};
    $('uptime-pill').textContent = tKey('uptime_label', 'Uptime') + ' ' + formatUptime(sys.uptime_s);

    const hasVram = hw.vram_pct != null && hw.vram_total_gb != null;
    $('gauge-card-vram').classList.toggle('hidden', !hasVram);
    if (hasVram) {
      setBar('bar-vram', hw.vram_pct);
      $('pct-vram').textContent = hw.vram_pct + '%';
      $('sub-vram').textContent = hw.vram_used_gb + ' / ' + hw.vram_total_gb + ' GB';
    }

    setBar('bar-ram', sys.ram_pct);
    $('pct-ram').textContent = (sys.ram_pct || 0) + '%';
    $('sub-ram').textContent = (sys.ram_used_gb || 0) + ' / ' + (sys.ram_total_gb || 0) + ' GB';

    setBar('bar-cpu', sys.cpu_pct);
    $('pct-cpu').textContent = (sys.cpu_pct || 0) + '%';
    $('sub-cpu').textContent = tKey('cpu_load_label', 'Load') + ' ' + (sys.load_1m || 0) + ' · ' + (sys.cpus || 1) + ' ' + tKey('cpu_threads_label', 'Threads');

    setBar('bar-disk', sys.disk_pct);
    $('pct-disk').textContent = (sys.disk_pct || 0) + '%';
    $('sub-disk').textContent = (sys.disk_used_gb || 0) + ' / ' + (sys.disk_total_gb || 0) + ' GB';

    if ($('disk-mount-tag') && sys.disk_mount) {
      $('disk-mount-tag').textContent = sys.disk_mount;
    }
    if ($('os-pill') && data.platform && data.platform.label) {
      $('os-pill').textContent = data.platform.label + (data.version ? ' · v' + data.version : '');
    }
    const dataDiskCard = $('gauge-card-data-disk');
    if (sys.data_disk_available && sys.data_disk_total_gb != null) {
      if (dataDiskCard) dataDiskCard.classList.remove('hidden');
      setBar('bar-data-disk', sys.data_disk_pct);
      $('pct-data-disk').textContent = (sys.data_disk_pct || 0) + '%';
      $('sub-data-disk').textContent = sys.data_disk_used_gb + ' / ' + sys.data_disk_total_gb + ' GB';
    } else {
      if (dataDiskCard) dataDiskCard.classList.add('hidden');
    }

    $('meta-left-label').textContent = activeProfile ? tr('profile_active', 'Aktives Profil') : tr('meta_hardware', 'Hardware');
    $('meta-left-val').textContent = activeProfile ? activeProfile.name : (hw.display_label || hw.name || '—');
    $('meta-host').textContent = data.host || '—';

    // Thermal & Power Trio (auto-hide unavailable sensors, hide row if all 3 unavailable)
    const hasCpuT = renderThermalCard('thermal-cpu-card', 'cpu-temp-val', 'cpu-temp-badge', 'cpu-thermal-sub', sys.cpu_temp_c, sys.cpu_power_w, 'CPU');
    const hasGpuT = renderThermalCard('thermal-gpu-card', 'gpu-temp-val', 'gpu-temp-badge', 'gpu-thermal-sub', sys.gpu_temp_c, sys.gpu_power_w, 'GPU');
    const hasPwr = renderPowerCard(sys.cpu_power_w, sys.gpu_power_w);
    const thermalStrip = $('thermal-strip');
    if (thermalStrip) {
      thermalStrip.classList.toggle('hidden', !(hasCpuT || hasGpuT || hasPwr));
    }

    // Live LLM Activity Pill
    renderActivityPill(data);

    // Dynamic polling interval from config
    if (data.poll_interval_s) setPollingInterval(data.poll_interval_s);
  }

  let statusSeq = 0;
  async function fetchStatus(spin = false) {
    const btn = $('btn-refresh');
    if (spin) btn.classList.add('spin');
    const mySeq = ++statusSeq;
    try {
      const r = await apiFetch('/api/status?t=' + Date.now(), { cache: 'no-store' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const data = await r.json();
      if (mySeq !== statusSeq) return; // newer request in flight: drop stale result
      renderStatus(data);
    } catch (e) {
      if (mySeq !== statusSeq) return;
      $('status-pill').className = 'sidebar-status warn';
      $('status-pill-text').textContent = tKey('status_offline', 'OFFLINE');
    } finally {
      if (spin) setTimeout(() => btn.classList.remove('spin'), 320);
    }
  }

  async function handleProfileSwitch(profileId) {
    if (!profileId) return;
    document.querySelectorAll('[data-switch-profile]').forEach((b) => { b.disabled = true; });
    showToast(tKey('toast_switching', 'Schalte Profil um…'), 'ok');
    try {
      const r = await apiFetch('/api/profile/switch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: profileId }),
      });
      const res = await r.json();
      if (res.ok) {
        showToast(tKey('toast_switched', 'Profil erfolgreich umgeschaltet.'), 'ok');
        await fetchStatus(true);
      } else {
        showToast(res.error ? translateServerMsg(res.error) : tKey('toast_switch_failed', 'Umschalten fehlgeschlagen.'), 'err');
      }
    } catch (e) {
      showToast(tKey('toast_switch_conn_error', 'Verbindungsfehler beim Umschalten.'), 'err');
    } finally {
      document.querySelectorAll('[data-switch-profile]').forEach((b) => { b.disabled = false; });
    }
  }

  // ==================== DIAGNOSTICS ====================
  async function openDiagnostics() {
    openModal('diag-modal');
    $('diag-list').innerHTML = '<div class="empty-msg">' + esc(tKey('diag_checking', 'Prüfe lokale Dienste…')) + '</div>';
    $('diag-tips').classList.add('hidden');
    try {
      const r = await apiFetch('/api/diagnostics', { cache: 'no-store' });
      const d = await r.json();
      $('diag-time').textContent = tFmt('diag_checked_at', { time: new Date().toLocaleTimeString(uiLocale()) });
      if (!d.checks || d.checks.length === 0) {
        $('diag-list').innerHTML = '<div class="empty-msg">' + esc(tKey('diag_no_services', 'Noch keine aktivierten Dienste vorhanden.')) + '</div>';
      } else {
        $('diag-list').innerHTML = d.checks.map((c) => {
          return '<div class="diag-row"><div class="diag-row-top">'
            + '<div class="svc-left"><span class="dot ' + (c.ok ? 'active' : 'inactive') + '"></span>'
            + '<span class="svc-name">' + esc(c.name) + '</span>'
            + (c.port ? '<span class="svc-unit">:' + esc(c.port) + '</span>' : '')
            + '</div>'
            + '<div class="svc-right"><span class="muted-sm">' + esc(translateDiagText(c.detail)) + '</span>'
            + '<span class="mono-pill">' + esc(c.ms) + ' ms</span></div></div>'
            + (c.tip ? '<div class="diag-tip">' + esc(tKey('diag_tip_prefix', 'Tipp: ')) + esc(translateDiagText(c.tip)) + '</div>' : '')
            + '</div>';
        }).join('');
      }
      if (d.tips && d.tips.length > 0) {
        $('diag-tips').classList.remove('hidden');
        $('diag-tips').innerHTML = d.tips.map((t) =>
          '<div class="tip-box"><strong>' + esc(translateDiagText(t.title)) + '</strong><p>' + esc(translateDiagText(t.text)) + '</p></div>'
        ).join('');
      }
    } catch (e) {
      $('diag-list').innerHTML = '<div class="empty-msg">' + esc(tKey('diag_load_failed', 'Diagnose konnte nicht geladen werden.')) + '</div>';
    }
  }

  // ==================== WEBHOOK SEND ====================
  $('webhook-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const msg = $('wh-msg').value.trim();
    const title = $('wh-title').value.trim();
    if (!msg) return;
    const btn = $('btn-wh-send');
    btn.disabled = true;
    $('wh-feedback').textContent = tKey('wh_sending', 'Sending…');
    try {
      const r = await apiFetch('/api/webhook/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title, message: msg }),
      });
      const res = await r.json();
      if (res.ok) {
        $('wh-msg').value = '';
        $('wh-feedback').textContent = tFmt('wh_sent', { detail: res.detail || 'OK' });
        showToast(tKey('wh_sent_toast', 'Nachricht erfolgreich gesendet.'), 'ok');
      } else {
        $('wh-feedback').textContent = res.detail ? translateServerMsg(res.detail) : tKey('wh_send_error', 'Fehler beim Senden');
        showToast(res.detail ? translateServerMsg(res.detail) : tKey('wh_send_error', 'Fehler beim Senden') + '.', 'err');
      }
    } catch (err) {
      $('wh-feedback').textContent = tKey('wh_conn_error', 'Connection error');
    } finally {
      btn.disabled = false;
    }
  });

  // ==================== HELP TAB ====================
  document.querySelectorAll('.help-trigger').forEach((trig) => {
    trig.addEventListener('click', () => {
      const item = trig.closest('.help-item');
      const open = item.classList.toggle('open');
      trig.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  });

  function filterHelp() {
    const q = ($('help-search').value || '').trim().toLowerCase();
    const activeChip = document.querySelector('#help-chips .chip.active');
    const cat = activeChip ? activeChip.dataset.cat : 'all';
    let shown = 0;
    document.querySelectorAll('#help-list .help-item').forEach((el) => {
      const catOk = cat === 'all' || el.dataset.cat === cat;
      const txt = (el.dataset.search + ' ' + el.textContent).toLowerCase();
      const qOk = !q || txt.includes(q);
      const vis = catOk && qOk;
      el.classList.toggle('hidden', !vis);
      if (vis) shown++;
    });
    $('help-empty').classList.toggle('hidden', shown > 0);
  }

  $('help-search').addEventListener('input', filterHelp);
  document.querySelectorAll('#help-chips .chip').forEach((c) => {
    c.addEventListener('click', () => {
      document.querySelectorAll('#help-chips .chip').forEach((x) => x.classList.remove('active'));
      c.classList.add('active');
      filterHelp();
    });
  });

  // ==================== SETTINGS TAB ====================
  function markDirty() {
    const dirty = JSON.stringify(draftConfig) !== savedConfigJson;
    $('save-status-dot').className = 'dot ' + (dirty ? 'inactive' : 'active');
    $('save-status-text').textContent = dirty
      ? tKey('set_unsaved', 'Ungespeicherte Änderungen – bitte auf „Einstellungen speichern“ klicken')
      : tKey('set_saved', 'Alle Änderungen gespeichert');
  }

  async function loadConfigIntoSettings() {
    try {
      const r = await apiFetch('/api/config', { cache: 'no-store' });
      const data = await r.json();
      draftConfig = JSON.parse(JSON.stringify(data.config));
      savedConfigJson = JSON.stringify(draftConfig);
      $('cfg-file-name').textContent = data.config_file || 'hub-config.json';
      renderSettingsForm();
      markDirty();
    } catch (e) {
      showToast(tKey('toast_config_load_failed', 'Konfiguration konnte nicht geladen werden.'), 'err');
    }
  }

  function renderSettingsForm() {
    if (!draftConfig) return;
    $('set-title').value = draftConfig.title || '';
    $('set-badge').value = draftConfig.badge || '';
    $('set-hw').value = draftConfig.hardware_label || 'auto';
    $('set-show-switcher').checked = !!draftConfig.show_mode_switcher;
    if ($('set-poll-interval')) $('set-poll-interval').value = String(draftConfig.poll_interval_s || 10);
    if ($('set-host-override')) $('set-host-override').value = draftConfig.host_override || '';
    if ($('set-allowed-dirs')) $('set-allowed-dirs').value = ((draftConfig.security && draftConfig.security.allowed_dirs) || []).join('\n');
    if ($('set-allow-writes')) $('set-allow-writes').checked = !!(draftConfig.security && draftConfig.security.allow_writes);
    if ($('set-writable-dirs')) $('set-writable-dirs').value = ((draftConfig.security && draftConfig.security.writable_dirs) || []).join('\n');
    if ($('set-model-dirs')) $('set-model-dirs').value = ((draftConfig.models && draftConfig.models.model_dirs) || []).join('\n');
    if ($('set-alert-gpu-temp')) $('set-alert-gpu-temp').value = String((draftConfig.alerts && draftConfig.alerts.gpu_temp_c) || 82);
    if ($('set-alert-disk-pct')) $('set-alert-disk-pct').value = String((draftConfig.alerts && draftConfig.alerts.disk_percent) || 85);
    if ($('set-alert-webhook')) $('set-alert-webhook').value = (draftConfig.alerts && draftConfig.alerts.webhook_url) || '';

    // Webhook
    const wh = draftConfig.webhook || {};
    $('set-wh-enabled').checked = !!wh.enabled;
    $('set-wh-name').value = wh.name || 'Webhook';
    $('set-wh-mode').value = wh.mode || 'http';
    $('set-wh-sub').value = wh.subtitle || '';
    $('set-wh-url').value = wh.url || '';
    $('set-wh-cmd').value = wh.notify_command || '';
    updateWebhookModeRows();

    renderProxyMap();
    renderSettingsServices();
    renderSettingsProfiles();
  }

  function updateWebhookModeRows() {
    const mode = $('set-wh-mode').value;
    $('wh-http-row').classList.toggle('hidden', mode !== 'http');
    $('wh-cmd-row').classList.toggle('hidden', mode !== 'command');
  }

  function renderProxyMap() {
    const list = $('proxy-map-list');
    const entries = Object.entries(draftConfig.proxy_port_map || {});
    if (entries.length === 0) {
      list.innerHTML = '<div class="muted-sm">' + esc(tKey('proxy_none', 'No proxy mapping active (default ports are used directly).')) + '</div>';
      return;
    }
    list.innerHTML = entries.map(([src, dst], idx) =>
      '<div class="proxy-row" data-proxy-idx="' + idx + '">'
      + '<input class="input mono" type="number" min="1" max="65535" value="' + esc(src) + '" data-p-src="' + esc(src) + '" placeholder="Lokal (z.B. 3000)">'
      + '<span class="muted-sm">→</span>'
      + '<input class="input mono" type="number" min="1" max="65535" value="' + esc(dst) + '" data-p-dst="' + esc(src) + '" placeholder="Proxy (z.B. 3080)">'
      + '<button class="btn-danger-mini" type="button" data-p-del="' + esc(src) + '">✕</button>'
      + '</div>'
    ).join('');

    list.querySelectorAll('[data-p-del]').forEach((b) => {
      b.addEventListener('click', () => {
        delete draftConfig.proxy_port_map[b.dataset.pDel];
        renderProxyMap();
        markDirty();
      });
    });
    list.querySelectorAll('.proxy-row').forEach((row) => {
      const inputs = row.querySelectorAll('input');
      const sync = () => {
        const nextMap = {};
        list.querySelectorAll('.proxy-row').forEach((r) => {
          const ins = r.querySelectorAll('input');
          const k = String(ins[0].value || '').trim();
          const v = parseInt(ins[1].value, 10);
          if (k && v >= 1 && v <= 65535) nextMap[k] = v;
        });
        draftConfig.proxy_port_map = nextMap;
        markDirty();
      };
      inputs.forEach((inp) => inp.addEventListener('change', sync));
    });
  }

  function renderSettingsServices() {
    const el = $('settings-services-list');
    const svcs = draftConfig.services || [];
    if (svcs.length === 0) {
      el.innerHTML = '<div class="empty-msg">' + esc(tKey('settings_no_services', '')) + '</div>';
      return;
    }
    el.innerHTML = svcs.map((s, idx) => {
      const meta = formatServiceKind(s);
      return '<div class="set-item-row">'
        + '<div class="set-item-left">'
        + '<label class="switch" title="' + esc(tr('svc_toggle_title', 'Dienst aktivieren/deaktivieren')) + '"><input type="checkbox" data-svc-toggle="' + idx + '"' + (s.enabled ? ' checked' : '') + '><span class="slider"></span></label>'
        + '<div class="set-item-meta">'
        + '<div class="set-item-title"><span>' + esc(s.name) + '</span> '
        + '<span class="tag-sm">' + esc(formatServiceKindBadge(s.kind)) + '</span> '
        + (s.port ? '<span class="tag-sm muted">Port ' + esc(s.port) + '</span> ' : '')
        + (s.show_in_quick ? '<span class="tag-sm">' + esc(tr('quick_title', 'Schnellstart')) + '</span>' : '')
        + '</div>'
        + '<div class="set-item-sub">' + esc(localizeDesc(s.description || meta)) + '</div>'
        + '</div></div>'
        + '<div class="set-item-actions">'
        + '<button class="btn-mini" type="button" data-svc-edit="' + idx + '">' + esc(tr('btn_edit', 'Bearbeiten')) + '</button>'
        + '<button class="btn-danger-mini" type="button" data-svc-del="' + idx + '">' + esc(tr('btn_remove', 'Entfernen')) + '</button>'
        + '</div></div>';
    }).join('');

    el.querySelectorAll('[data-svc-toggle]').forEach((cb) => {
      cb.addEventListener('change', () => {
        draftConfig.services[Number(cb.dataset.svcToggle)].enabled = cb.checked;
        markDirty();
      });
    });
    el.querySelectorAll('[data-svc-edit]').forEach((b) => {
      b.addEventListener('click', () => openServiceModal(Number(b.dataset.svcEdit)));
    });
    el.querySelectorAll('[data-svc-del]').forEach((b) => {
      b.addEventListener('click', () => {
        draftConfig.services.splice(Number(b.dataset.svcDel), 1);
        renderSettingsServices();
        markDirty();
      });
    });
  }

  function renderSettingsProfiles() {
    const el = $('settings-profiles-list');
    const profs = draftConfig.profiles || [];
    if (profs.length === 0) {
      el.innerHTML = '<div class="empty-msg">' + esc(tKey('settings_no_profiles', '')) + '</div>';
      return;
    }
    el.innerHTML = profs.map((p, idx) => {
      const info = p.command
        ? ('Skript: ' + p.command)
        : ('Start: ' + ((p.start_services || []).join(', ') || '—') + ' · Pause: ' + ((p.stop_services || []).join(', ') || '—'));
      return '<div class="set-item-row">'
        + '<div class="set-item-left"><div class="set-item-meta">'
        + '<div class="set-item-title">' + esc(p.name) + '<span class="tag-sm muted">' + esc(p.id) + '</span></div>'
        + '<div class="set-item-sub">' + esc(p.description || info) + '</div>'
        + '</div></div>'
        + '<div class="set-item-actions">'
        + '<button class="btn-mini" type="button" data-prof-edit="' + idx + '">' + esc(tr('btn_edit', 'Bearbeiten')) + '</button>'
        + '<button class="btn-danger-mini" type="button" data-prof-del="' + idx + '">' + esc(tr('btn_remove', 'Entfernen')) + '</button>'
        + '</div></div>';
    }).join('');

    el.querySelectorAll('[data-prof-edit]').forEach((b) => {
      b.addEventListener('click', () => openProfileModal(Number(b.dataset.profEdit)));
    });
    el.querySelectorAll('[data-prof-del]').forEach((b) => {
      b.addEventListener('click', () => {
        draftConfig.profiles.splice(Number(b.dataset.profDel), 1);
        renderSettingsProfiles();
        markDirty();
      });
    });
  }

  // Service Editor Modal
  function openServiceModal(idx) {
    const isNew = idx < 0;
    const s = isNew ? {
      id: '', name: '', description: '', category: 'chat', kind: 'url',
      unit: '', container: '', port: '', url: '', health_path: '/',
      icon: 'chat', show_in_quick: true, enabled: true, is_llm: false, profile_id: '',
    } : draftConfig.services[idx];

    $('svc-modal-title').textContent = isNew ? tKey('svc_modal_new', 'Neuen Dienst hinzufügen') : tKey('svc_modal_edit', 'Dienst bearbeiten');
    $('svc-edit-idx').value = String(idx);
    $('svc-f-name').value = s.name || '';
    $('svc-f-kind').value = s.kind || 'url';
    $('svc-f-desc').value = s.description || '';
    $('svc-f-cat').value = s.category || 'other';
    $('svc-f-port').value = s.port || '';
    $('svc-f-unit').value = s.unit || '';
    $('svc-f-container').value = s.container || '';
    $('svc-f-url').value = s.url || '';
    $('svc-f-health').value = s.health_path || '/';
    $('svc-f-quick').checked = !!s.show_in_quick;
    $('svc-f-llm').checked = !!s.is_llm;
    const nameErr = $('svc-f-name-err');
    if (nameErr) { nameErr.textContent = ''; nameErr.classList.add('hidden'); }
    if ($('svc-f-name')) $('svc-f-name').classList.remove('input-error');
    const adv = $('svc-advanced');
    if (adv) adv.open = !isNew && (s.kind !== 'url' || !!s.url || !!s.is_llm);
    openModal('svc-modal');
  }

  if ($('svc-f-name')) {
    $('svc-f-name').addEventListener('input', () => {
      $('svc-f-name').classList.remove('input-error');
      const err = $('svc-f-name-err');
      if (err) { err.textContent = ''; err.classList.add('hidden'); }
    });
  }

  $('svc-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const idx = Number($('svc-edit-idx').value);
    const cat = $('svc-f-cat').value;
    const iconByCat = { chat: 'chat', llm: 'cpu', image: 'image', automation: 'flow', voice: 'voice', api: 'api', system: 'shield', other: 'server' };
    const nameEl = $('svc-f-name');
    const name = nameEl.value.trim();
    if (!name) {
      const err = $('svc-f-name-err');
      if (err) {
        err.textContent = tr('svc_name_required', 'Bitte gib einen Namen für den Dienst ein.');
        err.classList.remove('hidden');
      }
      nameEl.classList.add('input-error');
      nameEl.focus();
      return;
    }
    const prev = idx >= 0 ? draftConfig.services[idx] : {};
    const portRaw = $('svc-f-port').value.trim();
    const obj = {
      id: prev.id || name.toLowerCase().replace(/[^a-z0-9_-]+/g, '-').replace(/^-|-$/g, '') || ('svc-' + Date.now()),
      name,
      description: $('svc-f-desc').value.trim(),
      category: cat,
      kind: $('svc-f-kind').value,
      unit: $('svc-f-unit').value.trim(),
      container: $('svc-f-container').value.trim(),
      port: portRaw ? parseInt(portRaw, 10) : null,
      url: $('svc-f-url').value.trim(),
      health_path: $('svc-f-health').value.trim() || '/',
      icon: prev.icon || iconByCat[cat] || 'server',
      show_in_quick: $('svc-f-quick').checked,
      enabled: prev.enabled !== false,
      is_llm: $('svc-f-llm').checked,
      profile_id: prev.profile_id || '',
    };
    if (idx >= 0) draftConfig.services[idx] = obj;
    else draftConfig.services.push(obj);
    closeModal('svc-modal');
    renderSettingsServices();
    markDirty();
  });

  // Profile Editor Modal
  function openProfileModal(idx) {
    const isNew = idx < 0;
    const p = isNew ? { id: '', name: '', icon: 'spark', description: '', start_services: [], stop_services: [], command: '' } : draftConfig.profiles[idx];
    $('prof-modal-title').textContent = isNew ? tKey('prof_modal_new', 'Neues Profil anlegen') : tKey('prof_modal_edit', 'Profil bearbeiten');
    $('prof-edit-idx').value = String(idx);
    $('prof-f-name').value = p.name || '';
    $('prof-f-icon').value = p.icon || 'spark';
    $('prof-f-desc').value = p.description || '';
    $('prof-f-cmd').value = p.command || '';

    const svcs = draftConfig.services || [];
    const renderChecks = (boxId, selected) => {
      const box = $(boxId);
      if (svcs.length === 0) {
        box.innerHTML = '<div class="muted-sm">' + esc(tKey('prof_add_services_first', 'Erst Dienste anlegen')) + '</div>';
        return;
      }
      box.innerHTML = svcs.map((s) =>
        '<label class="check-inline"><input type="checkbox" value="' + esc(s.id) + '"' + (selected.includes(s.id) ? ' checked' : '') + '><span>' + esc(s.name) + '</span></label>'
      ).join('');
    };
    renderChecks('prof-f-starts', p.start_services || []);
    renderChecks('prof-f-stops', p.stop_services || []);
    openModal('prof-modal');
  }

  $('prof-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const idx = Number($('prof-edit-idx').value);
    const name = $('prof-f-name').value.trim();
    if (!name) return;
    const prev = idx >= 0 ? draftConfig.profiles[idx] : {};
    const starts = Array.from(document.querySelectorAll('#prof-f-starts input:checked')).map((i) => i.value);
    const stops = Array.from(document.querySelectorAll('#prof-f-stops input:checked')).map((i) => i.value);
    const obj = {
      id: prev.id || name.toLowerCase().replace(/[^a-z0-9_-]+/g, '-').replace(/^-|-$/g, '') || ('prof-' + Date.now()),
      name,
      icon: $('prof-f-icon').value,
      description: $('prof-f-desc').value.trim(),
      start_services: starts,
      stop_services: stops,
      command: $('prof-f-cmd').value.trim(),
    };
    if (idx >= 0) draftConfig.profiles[idx] = obj;
    else {
      draftConfig.profiles.push(obj);
      draftConfig.show_mode_switcher = true;
      $('set-show-switcher').checked = true;
    }
    closeModal('prof-modal');
    renderSettingsProfiles();
    markDirty();
  });

  // Auto-Discovery Scan in Settings
  async function runAutoDiscovery() {
    switchTab('settings');
    if (!draftConfig) await loadConfigIntoSettings();
    const btn = $('btn-run-discover');
    btn.disabled = true;
    showToast(tKey('discover_scanning', 'Scanne lokale Ports, systemd, Docker & Hardware…'), 'ok');
    try {
      const r = await apiFetch('/api/discover', { cache: 'no-store' });
      const d = await r.json();
      lastDiscovery = d;
      $('discover-result').classList.remove('hidden');
      $('discover-summary').textContent = tKey('discover_hw', 'Hardware') + ': ' + (d.hardware ? d.hardware.label : '—')
        + ' · ' + tFmt('discover_found', { n: d.services ? d.services.length : 0 })
        + (d.profiles && d.profiles.length ? ' · ' + tFmt('discover_profiles', { n: d.profiles.length }) : '');

      const list = $('discover-list');
      if (!d.services || d.services.length === 0) {
        list.innerHTML = '<div class="empty-msg">' + esc(tKey('discover_none', '')) + '</div>';
      } else {
        list.innerHTML = d.services.map((s, idx) =>
          '<label class="discover-row">'
          + '<span class="check-inline"><input type="checkbox" data-disc-idx="' + idx + '" checked>'
          + '<strong>' + esc(s.name) + '</strong> <span class="tag-sm muted">' + esc(s.detected_via || s.kind) + '</span></span>'
          + '<span class="state-pill ' + esc(s.state || 'unknown') + '">' + (s.state === 'active' ? tr('svc_active', 'Aktiv') : tr('svc_found', 'Gefunden')) + '</span>'
          + '</label>'
        ).join('');
      }
    } catch (e) {
      showToast(tKey('discover_scan_failed', 'Auto-Erkennung fehlgeschlagen.'), 'err');
    } finally {
      btn.disabled = false;
    }
  }

  $('btn-apply-discover').addEventListener('click', async () => {
    if (!lastDiscovery) return;
    const picked = Array.from(document.querySelectorAll('#discover-list [data-disc-idx]:checked'))
      .map((cb) => lastDiscovery.services[Number(cb.dataset.discIdx)]);
    const merge = $('discover-merge').checked;
    try {
      const r = await apiFetch('/api/discover/apply', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          services: picked,
          profiles: lastDiscovery.profiles || [],
          show_mode_switcher: !!lastDiscovery.show_mode_switcher,
          webhook: lastDiscovery.webhook || {},
          merge,
        }),
      });
      const res = await r.json();
      if (res.ok) {
        draftConfig = JSON.parse(JSON.stringify(res.config));
        savedConfigJson = JSON.stringify(draftConfig);
        renderSettingsForm();
        markDirty();
        $('discover-result').classList.add('hidden');
        showToast(tKey('discover_applied', 'Erkannte Dienste übernommen & gespeichert.'), 'ok');
        fetchStatus(true);
      } else {
        showToast(res.error ? translateServerMsg(res.error) : tKey('discover_apply_failed', 'Übernehmen fehlgeschlagen.'), 'err');
      }
    } catch (e) {
      showToast(tKey('discover_apply_conn_error', 'Verbindungsfehler beim Übernehmen.'), 'err');
    }
  });

  // Settings Input Bindings
  $('set-title').addEventListener('input', (e) => { draftConfig.title = e.target.value; markDirty(); });
  $('set-badge').addEventListener('input', (e) => { draftConfig.badge = e.target.value; markDirty(); });
  $('set-hw').addEventListener('input', (e) => { draftConfig.hardware_label = e.target.value; markDirty(); });
  $('set-show-switcher').addEventListener('change', (e) => { draftConfig.show_mode_switcher = e.target.checked; markDirty(); });

  $('set-wh-enabled').addEventListener('change', (e) => { draftConfig.webhook.enabled = e.target.checked; markDirty(); });
  $('set-wh-name').addEventListener('input', (e) => { draftConfig.webhook.name = e.target.value; markDirty(); });
  $('set-wh-sub').addEventListener('input', (e) => { draftConfig.webhook.subtitle = e.target.value; markDirty(); });
  $('set-wh-mode').addEventListener('change', (e) => { draftConfig.webhook.mode = e.target.value; updateWebhookModeRows(); markDirty(); });
  $('set-wh-url').addEventListener('input', (e) => { draftConfig.webhook.url = e.target.value; markDirty(); });
  $('set-wh-cmd').addEventListener('input', (e) => { draftConfig.webhook.notify_command = e.target.value; markDirty(); });

  $('btn-add-proxy').addEventListener('click', () => {
    draftConfig.proxy_port_map = draftConfig.proxy_port_map || {};
    draftConfig.proxy_port_map['3000'] = 3080;
    renderProxyMap();
    markDirty();
  });

  $('btn-add-service').addEventListener('click', () => openServiceModal(-1));
  $('btn-add-profile').addEventListener('click', () => openProfileModal(-1));
  $('btn-run-discover').addEventListener('click', runAutoDiscovery);
  $('btn-close-discover').addEventListener('click', () => $('discover-result').classList.add('hidden'));

  $('btn-reset-settings').addEventListener('click', () => {
    loadConfigIntoSettings();
    showToast(tKey('toast_discarded', 'Änderungen verworfen.'), 'ok');
  });

  $('btn-save-settings').addEventListener('click', async () => {
    const btn = $('btn-save-settings');
    btn.disabled = true;
    try {
      const r = await apiFetch('/api/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ config: draftConfig }),
      });
      const res = await r.json();
      if (res.ok) {
        draftConfig = JSON.parse(JSON.stringify(res.config));
        savedConfigJson = JSON.stringify(draftConfig);
        renderSettingsForm();
        markDirty();
        showToast(tKey('toast_saved', 'Einstellungen gespeichert.'), 'ok');
        await fetchStatus(true);
      } else {
        showToast(res.error ? translateServerMsg(res.error) : tKey('toast_save_failed', 'Speichern fehlgeschlagen.'), 'err');
      }
    } catch (e) {
      showToast(tKey('toast_save_conn_error', 'Verbindungsfehler beim Speichern.'), 'err');
    } finally {
      btn.disabled = false;
    }
  });

  // ==================== GLOBAL BUTTONS ====================
  $('btn-refresh').addEventListener('click', () => fetchStatus(true));
  if ($('btn-open-diag')) $('btn-open-diag').addEventListener('click', openDiagnostics);
  if ($('hero-btn-diag')) $('hero-btn-diag').addEventListener('click', openDiagnostics);
  if ($('btn-retest-diag')) $('btn-retest-diag').addEventListener('click', openDiagnostics);
  if ($('hero-btn-scan')) $('hero-btn-scan').addEventListener('click', runAutoDiscovery);
  $('btn-onboard-scan').addEventListener('click', runAutoDiscovery);
  $('btn-onboard-settings').addEventListener('click', () => switchTab('settings'));
  $('btn-wh-to-settings').addEventListener('click', () => {
    switchTab('settings');
    const adv = document.getElementById('settings-advanced');
    if (adv) adv.open = true;
    const target = document.getElementById('set-wh-enabled');
    const section = target ? (target.closest('.form-block') || target) : null;
    if (section && typeof section.scrollIntoView === 'function') {
      setTimeout(() => section.scrollIntoView({ behavior: 'smooth', block: 'center' }), 60);
    }
  });

  $('btn-bento-right').addEventListener('click', () => {
    const act = $('btn-bento-right').dataset.action;
    switchTab(act === 'webhook' ? 'webhook' : 'settings');
  });

  $('btn-switch-profile-now').addEventListener('click', async () => {
    const pid = pendingSwitchProfileId;
    closeModal('profile-modal');
    if (pid) await handleProfileSwitch(pid);
  });

  // ==================== PWA & INIT (v5 Cache Reset) ====================
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js?v=5.0.0').then((reg) => {
      if (reg && reg.update) reg.update().catch(() => {});
    }).catch(() => {});
  }

  // Mobile Drawer & Sidebar Theme Controls
  if ($('btn-mobile-menu')) $('btn-mobile-menu').addEventListener('click', () => setDrawerOpen(true));
  if ($('btn-sidebar-close')) $('btn-sidebar-close').addEventListener('click', () => setDrawerOpen(false));
  if ($('sidebar-backdrop')) $('sidebar-backdrop').addEventListener('click', () => setDrawerOpen(false));
  if ($('btn-mobile-refresh')) $('btn-mobile-refresh').addEventListener('click', () => fetchStatus(true));
  if ($('btn-theme-dark')) $('btn-theme-dark').addEventListener('click', () => applyTheme('dark'));
  if ($('btn-theme-light')) $('btn-theme-light').addEventListener('click', () => applyTheme('light'));


  // ==================== V4 THEME, LANGUAGE & SETTINGS EVENTS ====================
  if ($('btn-theme')) {
    $('btn-theme').addEventListener('click', () => applyTheme(getTheme() === 'dark' ? 'light' : 'dark'));
  }
  if ($('set-theme-dark')) $('set-theme-dark').addEventListener('click', () => applyTheme('dark'));
  if ($('set-theme-light')) $('set-theme-light').addEventListener('click', () => applyTheme('light'));

  function handleLangSelect(e) {
    if (window.KallubiI18n) {
      window.KallubiI18n.setLang(e.target.value);
    }
  }
  if ($('lang-select')) $('lang-select').addEventListener('change', handleLangSelect);
  if ($('set-ui-lang')) $('set-ui-lang').addEventListener('change', handleLangSelect);

  window.addEventListener('kallubi:langchange', () => {
    if (lastStatus) renderStatus(lastStatus);
    if (draftConfig) {
      renderSettingsServices();
      if (typeof renderSettingsProfiles === 'function') renderSettingsProfiles();
      if (typeof markDirty === 'function') markDirty();
    }
    if (typeof loadLocalModels === 'function') loadLocalModels();
    if (typeof loadTelemetryHistory === 'function') loadTelemetryHistory();
    if (typeof loadRemoteAccess === 'function') loadRemoteAccess();
    try {
      if (typeof loadFilesRoots === 'function' && $('files-root-select')) {
        const keepRoot = currentFileRoot, keepPath = currentFilePath, keepPreview = currentPreviewPath;
        Promise.resolve(loadFilesRoots()).then(() => {
          if (keepRoot !== undefined && keepRoot !== null && $('files-root-select') && [...$('files-root-select').options].some((o) => o.value === String(keepRoot))) {
            $('files-root-select').value = String(keepRoot);
            return loadDirectory(String(keepRoot), keepPath || '').then(() => { if (keepPreview && typeof loadFilePreview === 'function') return loadFilePreview(String(keepRoot), keepPreview); });
          }
        }).catch(() => {});
      }
      if (typeof loadSelectedLogs === 'function' && $('logs-viewer-box') && $('logs-viewer-box').textContent.trim() && $('logs-viewer-box').textContent.trim() !== '—') loadSelectedLogs();
      if (typeof loadQuickActions === 'function') loadQuickActions();
      if (typeof loadTerminalStatus === 'function') loadTerminalStatus();
      if (typeof loadSchedule === 'function') loadSchedule();
      if (typeof loadDiagnosticReport === 'function' && $('report-preview-box') && $('report-preview-box').textContent.trim()) loadDiagnosticReport();
      if (typeof renderProxyMap === 'function' && draftConfig) renderProxyMap();
      if (typeof updateWriteUiState === 'function') updateWriteUiState(currentDirWritable);
    } catch (e) {}
  });

  if ($('set-poll-interval')) {
    $('set-poll-interval').addEventListener('change', () => {
      if (!draftConfig) return;
      draftConfig.poll_interval_s = Number($('set-poll-interval').value) || 10;
      setPollingInterval(draftConfig.poll_interval_s);
      markDirty();
    });
  }
  if ($('set-host-override')) {
    $('set-host-override').addEventListener('input', () => {
      if (!draftConfig) return;
      draftConfig.host_override = $('set-host-override').value.trim();
      markDirty();
    });
  }


  // ==================== HANDY & TABLET (QR) MODAL ====================
  function openQrModal() {
    setDrawerOpen(false);
    const net = (lastStatus && lastStatus.network) ? lastStatus.network : null;
    const override = (lastStatus && lastStatus.host_override) ? lastStatus.host_override.trim() : '';
    const port = (net && net.port) ? net.port : (window.location.port || '3090');
    let targetUrl = (net && net.lan_url) ? net.lan_url : window.location.origin;
    if (override) {
      targetUrl = override.startsWith('http') ? override : ('http://' + override + ':' + port);
    }
    if ($('qr-url-code')) $('qr-url-code').textContent = targetUrl;
    if ($('qr-svg-box') && window.KallubiQR) {
      $('qr-svg-box').innerHTML = window.KallubiQR.renderSvg(targetUrl, { fg: '#111114', bg: '#FFFFFF', quiet: 3 });
    }
    openModal('qr-modal');
  }
  if ($('btn-open-qr')) $('btn-open-qr').addEventListener('click', openQrModal);
  if ($('btn-copy-qr-url')) {
    $('btn-copy-qr-url').addEventListener('click', async () => {
      const txt = $('qr-url-code') ? $('qr-url-code').textContent : '';
      if (!txt) return;
      try {
        await navigator.clipboard.writeText(txt);
        showToast(tKey('toast_url_copied', 'URL kopiert'), 'ok');
      } catch (e) {
        showToast(txt, 'ok');
      }
    });
  }


  // ==================== KALLUBI SUPPORT (PAY BUTTON) MODAL ====================
  let payAmt = '0.01';
  function payAddress() { const s = lastStatus && lastStatus.support; return (s && s.enabled && s.bsv_address) ? s.bsv_address : ''; }
  function renderPay() {
    const addr = payAddress();
    const uri = 'bitcoin:' + addr + (payAmt ? '?amount=' + payAmt : '');
    if ($('pay-addr-code')) $('pay-addr-code').textContent = addr || '—';
    if ($('pay-qr-box') && window.KallubiQR && addr) $('pay-qr-box').innerHTML = window.KallubiQR.renderSvg(uri, { fg: '#111114', bg: '#FFFFFF', quiet: 3 });
    document.querySelectorAll('.pay-amt').forEach((b) => b.classList.toggle('active', (b.dataset.amt || '') === payAmt));
  }
  document.querySelectorAll('.pay-amt').forEach((b) => b.addEventListener('click', () => { payAmt = b.dataset.amt || ''; renderPay(); }));
  if ($('btn-open-support')) $('btn-open-support').addEventListener('click', () => { setDrawerOpen(false); renderPay(); openModal('pay-modal'); });
  if ($('btn-copy-pay-addr')) $('btn-copy-pay-addr').addEventListener('click', async () => {
    const a = payAddress(); if (!a) return;
    try { await navigator.clipboard.writeText(a); showToast(tKey('toast_addr_copied', 'Adresse kopiert'), 'ok'); } catch (e) { showToast(a, 'ok'); }
  });
  function syncSupportBtn() { if ($('btn-open-support')) $('btn-open-support').classList.toggle('hidden', !payAddress()); }
  setInterval(syncSupportBtn, 1500);

  // Apply persisted theme & language immediately
  applyTheme(getTheme());
  if (window.KallubiI18n) {
    window.KallubiI18n.setLang(window.KallubiI18n.getLang());
  }

  // ==================== v1.1.0 AUTH OVERLAY & SESSION BOOT ====================

  function uiLang() {
    return (window.KallubiI18n && window.KallubiI18n.getLang) ? window.KallubiI18n.getLang() : 'de';
  }
  function translateAlertText(txt) {
    const v = String(txt || '');
    if (!v || uiLang() !== 'de') return v;
    let m;
    if ((m = v.match(/^GPU Temperature High \((.+) °C\)$/))) return 'GPU-Temperatur hoch (' + m[1] + ' °C)';
    if ((m = v.match(/^GPU temperature reached (.+) °C \(threshold: (.+) °C\)\.$/))) return 'GPU-Temperatur hat ' + m[1] + ' °C erreicht (Schwelle: ' + m[2] + ' °C).';
    if ((m = v.match(/^Disk Space High on (.+) \((.+)%\)$/))) return 'Wenig Speicherplatz auf ' + m[1] + ' (' + m[2] + ' %)';
    if ((m = v.match(/^Volume (.+) is (.+)% full \(threshold: (.+)%\)\.$/))) return 'Laufwerk ' + m[1] + ' ist zu ' + m[2] + ' % belegt (Schwelle: ' + m[3] + ' %).';
    return v;
  }
  const REPORT_DE = [
    ['# Kallubi AI Hub Diagnostic Report (Anonymized)', '# Kallubi AI Hub Diagnosebericht (anonymisiert)'],
    ['- **Hub Version:**', '- **Hub-Version:**'],
    ['- **Generated:**', '- **Erstellt:**'],
    ['- **OS / Arch:**', '- **OS / Architektur:**'],
    ['(Vendor: ', '(Hersteller: '],
    [', VRAM: ', ', VRAM: '],
    ['- **Thermals / Power:**', '- **Temperaturen / Leistung:**'],
    ['Power ', 'Leistung '],
    ['- **Security Posture:**', '- **Sicherheitsstatus:**'],
    ['Auth=configured', 'Anmeldung=eingerichtet'],
    ['Writes=enabled', 'Schreiben=aktiviert'],
    ['Writes=disabled', 'Schreiben=deaktiviert'],
    ['Terminal=enabled', 'Terminal=aktiviert'],
    ['Terminal=disabled', 'Terminal=deaktiviert'],
    ['Night Schedule=enabled', 'Nachtplan=aktiviert'],
    ['Night Schedule=disabled', 'Nachtplan=deaktiviert'],
    ['## Disks', '## Laufwerke'],
    ['## Services', '## Dienste'],
    ['## Active Alerts', '## Aktive Warnungen'],
    ['## Recent Audit Events (Redacted)', '## Letzte Audit-Ereignisse (geschwärzt)'],
    ['- None configured', '- Keine eingerichtet'],
    ['- None active', '- Keine aktiv'],
    ['- No recent audit entries', '- Keine aktuellen Audit-Einträge'],
  ];
  function localizeReport(md) {
    let out = String(md || '');
    out = out.split('\n').map((ln) => { const q = ln.lastIndexOf(' | '); return (ln.startsWith('- ') && ln.split(' | ').length >= 5) ? ln.slice(0, q + 3) + translateAuditDetail(ln.slice(q + 3)) : ln; }).join('\n');
    if (uiLang() !== 'de') return out;
    REPORT_DE.forEach(([a, b]) => { out = out.split(a).join(b); });
    out = out.replace(/\[(WARNING|CRITICAL)\] GPU Temperature High \(([^)]+)\)/g, (x, sev, t) => '[' + (sev === 'WARNING' ? 'WARNUNG' : 'KRITISCH') + '] GPU-Temperatur hoch (' + t + ')');
    out = out.replace(/\[(WARNING|CRITICAL)\] Disk Space High on (\S+) \(([^)]+)\)/g, (x, sev, mnt, pct) => '[' + (sev === 'WARNING' ? 'WARNUNG' : 'KRITISCH') + '] Wenig Speicherplatz auf ' + mnt + ' (' + pct + ')');
    return out;
  }


  // Server responses are English; translate known messages when the UI is German.
  const SERVER_MSG_DE = [
    ['Origin validation failed', 'Ursprungsprüfung fehlgeschlagen'],
    ['Too many failed login attempts.', 'Zu viele fehlgeschlagene Anmeldeversuche.'],
    ['Not found', 'Nicht gefunden'],
    ['Method not allowed', 'Methode nicht erlaubt'],
    ['systemctl is not available on this system', 'systemctl ist auf diesem System nicht verfügbar'],
    ['Times must be in HH:MM (24h) format', 'Uhrzeiten müssen im Format HH:MM (24 h) angegeben werden'],
    ['Target folder is read-only (not in writable_dirs)', 'Zielordner ist schreibgeschützt (nicht in writable_dirs)'],
    ['Target folder does not exist', 'Zielordner existiert nicht'],
    ['Service target is not whitelisted', 'Dienst ist nicht auf der Whitelist'],
    ['Profile ID missing', 'Profil-ID fehlt'],
    ['Permission denied on host filesystem', 'Zugriff auf dem Host-Dateisystem verweigert'],
    ['Permission denied', 'Zugriff verweigert'],
    ['Path traversal blocked', 'Pfadwechsel außerhalb des Ordners blockiert'],
    ['Overwriting symlinks is blocked', 'Überschreiben von Symlinks ist blockiert'],
    ['Only whitelisted systemd or Docker services can be restarted', 'Nur freigegebene systemd- oder Docker-Dienste können neu gestartet werden'],
    ['Missing file field in multipart upload', 'Dateifeld im Upload fehlt'],
    ['Invalid schedule payload', 'Ungültige Zeitplan-Daten'],
    ['Invalid password.', 'Falsches Passwort.'],
    ['Invalid or missing CSRF token', 'CSRF-Token ungültig oder fehlt'],
    ['Invalid base64 data', 'Ungültige Base64-Daten'],
    ['Invalid JSON upload', 'Ungültiger JSON-Upload'],
    ['Initial password setup required', 'Erstes Passwort muss eingerichtet werden'],
    ['Hub password is already configured', 'Hub-Passwort ist bereits eingerichtet'],
    ['Folder is read-only (not in writable_dirs)', 'Ordner ist schreibgeschützt (nicht in writable_dirs)'],
    ['File uploads are disabled by default (enable in Settings -> Security).', 'Datei-Uploads sind standardmäßig deaktiviert (aktivieren unter Einstellungen → Sicherheit).'],
    ['File not found', 'Datei nicht gefunden'],
    ['File exceeds 20 MB download limit', 'Datei überschreitet das Download-Limit von 20 MB'],
    ['File editing is disabled by default (enable in Settings -> Security).', 'Dateibearbeitung ist standardmäßig deaktiviert (aktivieren unter Einstellungen → Sicherheit).'],
    ['Empty upload body', 'Leerer Upload'],
    ['Docker CLI is not available on this system', 'Docker-CLI ist auf diesem System nicht verfügbar'],
    ['Current password is incorrect', 'Aktuelles Passwort ist falsch'],
    ['Content must be text', 'Inhalt muss Text sein'],
    ['Cannot overwrite a directory', 'Ein Ordner kann nicht überschrieben werden'],
    ['Binary content not allowed in text editor', 'Binärinhalt ist im Texteditor nicht erlaubt'],
    ['Authentication required', 'Anmeldung erforderlich'],
    ['Action not allowed', 'Aktion nicht erlaubt'],
    ['Action is not whitelisted', 'Aktion ist nicht freigegeben'],
    ['ttyd is not installed on this system.', 'ttyd ist auf diesem System nicht installiert.'],
    ['ttyd exited immediately on start.', 'ttyd wurde direkt nach dem Start beendet.'],
    ['Sensitive file blocked', 'Sensible Datei blockiert'],
    ['Webhook is disabled', 'Webhook ist deaktiviert'],
    ['Webhook not configured', 'Webhook ist nicht konfiguriert'],
  ];
  function translateServerMsg(msg) {
    let v = String(msg == null ? '' : msg);
    if (!v) return v;
    if (uiLang() !== 'de') {
      const de2en = [
        ['Webhook-Plugin ist in den Einstellungen deaktiviert.', 'Webhook plugin is disabled in Settings.'],
        ['Bitte eine Nachricht eingeben.', 'Please enter a message.'],
        ['Notify-Skript nicht gefunden oder nicht ausführbar.', 'Notify script not found or not executable.'],
        ['Gesendet.', 'Sent.'],
        ['Bitte zuerst eine gueltige Webhook-URL in den Einstellungen hinterlegen.', 'Please set a valid webhook URL in Settings first.'],
      ];
      for (const [de, en] of de2en) { if (v === de) return en; }
      return v.replace(/^Skript-Fehler \(Code (\d+)\)$/, 'Script error (code $1)').replace(/^Webhook antwortete mit HTTP (\d+)$/, 'Webhook responded with HTTP $1').replace(/^Verbindungsfehler: /, 'Connection error: ');
    }
    for (const [en, de] of SERVER_MSG_DE) { if (v === en || v.startsWith(en)) return de + v.slice(en.length); }
    let out = v;
    SERVER_MSG_DE.forEach(([en, de]) => { out = out.split(en).join(de); });
    return out.replace(/File exceeds upload limit \((\d+) MB\)\./, 'Datei überschreitet das Upload-Limit ($1 MB).');
  }

  function tKey(k, fallback) {
    return (window.KallubiI18n && window.KallubiI18n.t) ? window.KallubiI18n.t(k) : (fallback || k);
  }

  function uiLocale() {
    const l = (window.KallubiI18n && window.KallubiI18n.getLang) ? window.KallubiI18n.getLang() : 'de';
    return l === 'en' ? 'en-GB' : l;
  }
  function tFmt(key, vars, fallback) {
    let s = tKey(key, fallback || key);
    Object.keys(vars || {}).forEach((k) => { s = s.split('{' + k + '}').join(String(vars[k])); });
    return s;
  }
  function translateDefaultSubtitle(sub) {
    const v = String(sub || '').trim();
    if (!v) return '';
    const defaults = ['Nachrichten & Ereignisse per Webhook senden', 'Nachrichten & Aufgaben direkt per Webhook senden', 'Direkt eine Nachricht über dein Webhook-Plugin senden', 'Direkt eine Nachricht oder Aufgabe über dein verbundenes Webhook-Plugin senden'];
    if (defaults.includes(v)) return tKey('wh_default_subtitle', v);
    return v;
  }
  // Server-side diagnostics texts are German; translate known phrases for other UI languages.
  function translateDiagText(txt) {
    const v = String(txt || '');
    if (!v) return v;
    const lang = (window.KallubiI18n && window.KallubiI18n.getLang) ? window.KallubiI18n.getLang() : 'de';
    if (lang === 'de') return v;
    let m;
    if (v === 'Dienst aktiv') return tKey('diag_detail_active', v);
    if (v === 'Port erreichbar (TCP)') return tKey('diag_detail_tcp', v);
    if (v === 'Nicht erreichbar / pausiert') return tKey('diag_detail_unreachable', v);
    if (v === 'Noch keine Dienste eingerichtet') return tKey('diag_tip_none_title', v);
    if (v.startsWith("Klicke in den Einstellungen auf 'System jetzt neu scannen'")) return tKey('diag_tip_none_text', v);
    if (v.startsWith('Tipp fuer Open WebUI')) return tKey('diag_tip_owui_title', v);
    if (v.startsWith('Falls Open WebUI Ollama nicht findet')) return tKey('diag_tip_owui_text', v);
    if (v === 'CPU Mode detected') return tKey('diag_tip_cpu_title', v);
    if (v.startsWith('Es wurde keine dedizierte GPU')) return tKey('diag_tip_cpu_text', v);
    if (v.startsWith('Moeglicherweise durch ein anderes GPU-Profil')) return tKey('diag_tip_profile', v);
    if ((m = v.match(/^Status: (.+)$/))) return tFmt('diag_detail_status', { state: m[1] });
    if ((m = v.match(/^Aktiv \(HTTP (\d+), geschuetzt\)$/))) return tFmt('diag_detail_protected', { status: m[1] });
    if ((m = v.match(/^Modell: (.+)$/))) return tFmt('diag_detail_model', { model: m[1] });
    if ((m = v.match(/^Pruefe mit: systemctl status (.+)$/))) return tFmt('diag_tip_check_unit', { unit: m[1] });
    if ((m = v.match(/^Dienst laeuft nicht\. Pruefe im Terminal: systemctl status (.+)$/))) return tFmt('diag_tip_systemd', { unit: m[1] });
    if ((m = v.match(/^Container laeuft nicht\. Pruefe im Terminal: docker logs --tail 30 (.+)$/))) return tFmt('diag_tip_docker', { name: m[1] });
    if ((m = v.match(/^Auf Port :(\d+) antwortet nichts\. Ist die Anwendung gestartet\?$/))) return tFmt('diag_tip_port', { port: m[1] });
    return v;
  }
  function showAuthOverlay(mode) {
    authMode = mode === 'setup' ? 'setup' : 'login';
    const ov = $('auth-overlay');
    if (!ov) return;
    ov.classList.remove('hidden');
    if ($('btn-logout')) $('btn-logout').classList.add('hidden');
    const isSetup = authMode === 'setup';
    if ($('auth-title')) $('auth-title').textContent = tKey(isSetup ? 'auth_title_setup' : 'auth_title_login');
    if ($('auth-sub')) $('auth-sub').textContent = tKey(isSetup ? 'auth_sub_setup' : 'auth_sub_login');
    if ($('auth-submit-btn')) $('auth-submit-btn').textContent = tKey(isSetup ? 'auth_btn_setup' : 'auth_btn_login');
    if ($('auth-confirm-wrap')) $('auth-confirm-wrap').classList.toggle('hidden', !isSetup);
    if ($('auth-error')) { $('auth-error').textContent = ''; $('auth-error').classList.add('hidden'); }
    if ($('auth-password')) { $('auth-password').value = ''; $('auth-password').focus(); }
    if ($('auth-password-confirm')) $('auth-password-confirm').value = '';
  }
  function hideAuthOverlay() {
    if ($('auth-overlay')) $('auth-overlay').classList.add('hidden');
    if ($('btn-logout')) $('btn-logout').classList.remove('hidden');
  }
  function setAuthError(msg) {
    const el = $('auth-error');
    if (!el) return;
    el.textContent = msg;
    el.classList.toggle('hidden', !msg);
  }
  if ($('auth-form')) {
    $('auth-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      setAuthError('');
      const pw = $('auth-password') ? $('auth-password').value : '';
      if (pw.length < 8) { setAuthError(tKey('auth_err_short')); return; }
      if (authMode === 'setup') {
        const pw2 = $('auth-password-confirm') ? $('auth-password-confirm').value : '';
        if (pw !== pw2) { setAuthError(tKey('auth_err_mismatch')); return; }
      }
      const endpoint = authMode === 'setup' ? '/api/auth/setup' : '/api/auth/login';
      try {
        const r = await fetch(endpoint, {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ password: pw }),
        });
        const d = await r.json().catch(() => ({}));
        if (r.status === 429) { setAuthError(tKey('auth_err_locked')); return; }
        if (typeof updateWriteUiState === 'function' && d && typeof d.writable === 'boolean') updateWriteUiState(d.writable);
      if (!r.ok || !d.ok) { setAuthError(d.error ? translateServerMsg(d.error) : tKey('auth_err_invalid')); return; }
        csrfToken = d.csrf_token || '';
        isAuthenticated = true;
        hideAuthOverlay();
        fetchStatus(false);
        loadTelemetryHistory(); loadLocalModels(); loadRemoteAccess();
        setPollingInterval(10);
      } catch (err) {
        setAuthError(String(err));
      }
    });
  }
  if ($('btn-logout')) {
    $('btn-logout').addEventListener('click', async () => {
      try { await apiFetch('/api/auth/logout', { method: 'POST' }); } catch (e) {}
      isAuthenticated = false;
      csrfToken = '';
      showAuthOverlay('login');
    });
  }
  if ($('set-allowed-dirs')) {
    $('set-allowed-dirs').addEventListener('input', () => {
      if (!draftConfig) return;
      draftConfig.security = draftConfig.security || {};
      draftConfig.security.allowed_dirs = $('set-allowed-dirs').value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
      markDirty();
    });
  }
  // ==================== v1.1.0 READ-ONLY FILES & LOGS ====================
  let currentFileRoot = '';
  let currentFilePath = '';
  async function loadFilesRoots() {
    if (!isAuthenticated) return;
    const sel = $('files-root-select');
    const emptyHint = $('files-empty-hint');
    try {
      const r = await apiFetch('/api/files');
      const d = await r.json();
      const roots = (d && d.roots) || [];
      if (sel) sel.innerHTML = roots.map((rt) => '<option value="' + rt.id + '">' + esc(rt.name) + '</option>').join('');
      if (emptyHint) emptyHint.classList.toggle('hidden', roots.length > 0);
      if (roots.length > 0) {
        currentFileRoot = String(roots[0].id);
        currentFilePath = '';
        await loadDirectory(currentFileRoot, '');
      } else if ($('files-list')) {
        $('files-list').innerHTML = '';
      }
    } catch (e) {}
  }
  async function loadDirectory(rootId, relPath) {
    currentFileRoot = String(rootId);
    currentFilePath = relPath || '';
    const listEl = $('files-list');
    const bc = $('files-breadcrumb');
    if (bc) bc.textContent = '/' + currentFilePath;
    try {
      const r = await apiFetch('/api/files?root=' + encodeURIComponent(currentFileRoot) + '&path=' + encodeURIComponent(currentFilePath));
      const d = await r.json();
      if (typeof updateWriteUiState === 'function' && d && typeof d.writable === 'boolean') updateWriteUiState(d.writable);
      if (!r.ok || !d.ok) {
        if (listEl) listEl.innerHTML = '<div class="v11-empty">' + esc(d.error ? translateServerMsg(d.error) : tKey('generic_error', 'Error')) + '</div>';
        return;
      }
      const rows = [];
      if (currentFilePath) {
        const up = currentFilePath.split('/').slice(0, -1).join('/');
        rows.push('<button class="file-item" type="button" data-dir="' + esc(up) + '"><span>..</span><span class="file-item-meta">DIR</span></button>');
      }
      (d.entries || []).forEach((e) => {
        if (e.is_dir) {
          rows.push('<button class="file-item" type="button" data-dir="' + esc(e.path) + '"><span>📁 ' + esc(e.name) + '</span><span class="file-item-meta">DIR</span></button>');
        } else {
          const kb = e.size < 1024 ? e.size + ' B' : (e.size / 1024).toFixed(1) + ' KB';
          rows.push('<button class="file-item" type="button" data-file="' + esc(e.path) + '"><span>📄 ' + esc(e.name) + '</span><span class="file-item-meta">' + esc(kb) + '</span></button>');
        }
      });
      if (listEl) {
        listEl.innerHTML = rows.join('') || '<div class="v11-empty">' + esc(tKey('files_folder_empty', 'Empty folder')) + '</div>';
        listEl.querySelectorAll('[data-dir]').forEach((btn) => btn.addEventListener('click', () => loadDirectory(currentFileRoot, btn.dataset.dir)));
        listEl.querySelectorAll('[data-file]').forEach((btn) => btn.addEventListener('click', () => loadFilePreview(currentFileRoot, btn.dataset.file)));
      }
    } catch (e) {}
  }
  async function loadFilePreview(rootId, relPath) {
    const box = $('file-preview-box');
    const nameEl = $('file-preview-name');
    const dl = $('file-download-link');
    if (nameEl) nameEl.textContent = relPath;
    if (dl) {
      dl.href = '/api/files/download?root=' + encodeURIComponent(rootId) + '&path=' + encodeURIComponent(relPath);
      dl.classList.remove('hidden');
    }
    try {
      const r = await apiFetch('/api/files/content?root=' + encodeURIComponent(rootId) + '&path=' + encodeURIComponent(relPath));
      const d = await r.json();
      if (!r.ok || !d.ok) { if (box) box.textContent = d.error ? translateServerMsg(d.error) : tKey('logs_access_denied', 'Access denied'); return; }
      currentPreviewPath = relPath;
      currentPreviewText = d.is_binary ? '' : (d.content || '');
      if ($('file-editor-box')) $('file-editor-box').classList.add('hidden');
      if (box) box.classList.remove('hidden');
      if ($('btn-file-save')) $('btn-file-save').classList.add('hidden');
      if ($('btn-file-cancel')) $('btn-file-cancel').classList.add('hidden');
      if ($('btn-file-edit')) $('btn-file-edit').classList.toggle('hidden', !(currentDirWritable && !d.is_binary && !d.truncated));
      if (d.is_binary) {
        if (box) box.textContent = tFmt('files_binary', { size: d.size }, '[Binary file · {size} bytes — use Download]');
      } else {
        if (box) box.textContent = d.content + (d.truncated ? '\n\n' + tKey('files_truncated', '[Truncated at 256 KB]') : '');
      }
    } catch (e) { if (box) box.textContent = String(e); }
  }
  if ($('files-root-select')) $('files-root-select').addEventListener('change', (e) => loadDirectory(e.target.value, ''));
  if ($('btn-files-refresh')) $('btn-files-refresh').addEventListener('click', () => loadFilesRoots());
  async function loadLogSources() {
    if (!isAuthenticated) return;
    const sel = $('logs-source-select');
    try {
      const r = await apiFetch('/api/logs');
      const d = await r.json();
      const sources = (d && d.sources) || [];
      if (sel) sel.innerHTML = sources.map((s) => '<option value="' + esc(s.id) + '">' + esc(s.id === 'hub-audit' ? tKey('logs_hub_audit', s.name) : s.name) + '</option>').join('');
      if (sources.length > 0) await loadSelectedLogs();
    } catch (e) {}
  }
  async function loadSelectedLogs() {
    const sel = $('logs-source-select');
    const linesSel = $('logs-lines-select');
    const box = $('logs-viewer-box');
    if (!sel || !sel.value) return;
    try {
      const r = await apiFetch('/api/logs?source=' + encodeURIComponent(sel.value) + '&lines=' + encodeURIComponent(linesSel ? linesSel.value : '100'));
      const d = await r.json();
      if (box) { let lt = d.text || ''; if (d.ok && uiLang() === 'de' && (($('logs-source-select') && $('logs-source-select').value) || '') === 'hub-audit') lt = lt.split('\n').map((ln) => { const i = ln.lastIndexOf('  '); return i > 0 ? ln.slice(0, i + 2) + translateAuditDetail(ln.slice(i + 2)) : ln; }).join('\n'); box.textContent = d.ok ? lt : (d.error ? translateServerMsg(d.error) : tKey('generic_error', 'Error')); }
    } catch (e) { if (box) box.textContent = String(e); }
  }
  if ($('btn-logs-load')) $('btn-logs-load').addEventListener('click', loadSelectedLogs);
  if ($('logs-source-select')) $('logs-source-select').addEventListener('change', loadSelectedLogs);
  // ==================== v1.1.0 1-CLICK QUICK ACTIONS & AUDIT ====================
  async function loadQuickActions() {
    if (!isAuthenticated) return;
    try {
      const r = await apiFetch('/api/actions');
      const d = await r.json();
      const grid = $('qa-services-grid');
      if (grid) {
        const svcs = d.services || [];
        grid.innerHTML = svcs.map((s) => {
          const meta = esc(s.kind) + (s.unit ? ' · ' + esc(s.unit) : '') + (s.container ? ' · ' + esc(s.container) : '');
          const logBtn = s.log_source ? '<button class="btn btn-sm qa-btn" type="button" data-act="view_logs" data-target="' + esc(s.log_source) + '">' + esc(tKey('actions_logs')) + '</button>' : '';
          const rstBtn = s.can_restart ? '<button class="btn btn-sm qa-btn" type="button" data-act="service_restart" data-target="' + esc(s.id) + '">' + esc(tKey('actions_restart')) + '</button>' : '';
          return '<div class="qa-card"><div><div class="qa-card-title">' + esc(s.name) + '</div><div class="qa-card-meta">' + meta + '</div></div><div class="v11-row"><button class="btn btn-sm qa-btn" type="button" data-act="service_status" data-target="' + esc(s.id) + '">' + esc(tKey('actions_status')) + '</button>' + logBtn + rstBtn + '</div></div>';
        }).join('') || '<div class="v11-empty">' + esc(tKey('qa_no_services', uiLang() === 'de' ? 'Noch keine Dienste eingerichtet.' : 'No services configured yet.')) + '</div>';
        grid.querySelectorAll('.qa-btn').forEach((btn) => btn.addEventListener('click', () => runQuickAction(btn.dataset.act, btn.dataset.target)));
      }
      renderAuditTable(d.audit || []);
    } catch (e) {}
  }
  const AUDIT_DETAIL_DE = [
    ['Writes disabled', 'Schreiben deaktiviert'],
    ['ttyd not installed', 'ttyd nicht installiert'],
    ['ttyd exited immediately', 'ttyd sofort beendet'],
    ['systemctl unavailable', 'systemctl nicht verfügbar'],
    ['single-client opt-in terminal started', 'Opt-in-Terminal für einen Client gestartet'],
    ['docker unavailable', 'Docker nicht verfügbar'],
    ['Symlink overwrite blocked', 'Überschreiben von Symlink blockiert'],
    ['Size limit exceeded', 'Größenlimit überschritten'],
    ['Session created', 'Sitzung erstellt'],
    ['Session cleared', 'Sitzung beendet'],
    ['Service not in whitelist', 'Dienst nicht auf der Whitelist'],
    ['Service kind not restartable', 'Diensttyp kann nicht neu gestartet werden'],
    ['Path escape blocked', 'Pfad außerhalb des Ordners blockiert'],
    ['Password updated', 'Passwort aktualisiert'],
    ['Not in writable_dirs', 'Nicht in writable_dirs'],
    ['Directory not in writable_dirs', 'Ordner nicht in writable_dirs'],
    ['Non-whitelisted service', 'Nicht freigegebener Dienst'],
    ['Missing or invalid CSRF token', 'CSRF-Token fehlt oder ungültig'],
    ['Invalid password', 'Ungültiges Passwort'],
    ['Initial password configured', 'Erstes Passwort eingerichtet'],
    ['Current password mismatch', 'Aktuelles Passwort stimmt nicht'],
    ['Config updated', 'Konfiguration aktualisiert'],
    ['Action not whitelisted', 'Aktion nicht freigegeben'],
  ];
  function translateAuditDetail(d) {
    const v = String(d || '');
    if (!v || uiLang() !== 'de') return v;
    for (const [en, de] of AUDIT_DETAIL_DE) { if (v === en) return de; }
    let m;
    if ((m = v.match(/^(\d+)\/(\d+) checks ok$/))) return m[1] + '/' + m[2] + ' Prüfungen ok';
    if ((m = v.match(/^(\d+) services$/))) return m[1] + ' Dienste';
    if ((m = v.match(/^(\d+) bytes$/))) return m[1] + ' Bytes';
    if ((m = v.match(/^(\d+) lines$/))) return m[1] + ' Zeilen';
    if ((m = v.match(/^Rate limited \((\d+)s\)$/))) return 'Ratenlimit (' + m[1] + ' s)';
    return v;
  }
  function renderAuditTable(entries) {
    const tb = $('audit-tbody');
    if (!tb) return;
    tb.innerHTML = entries.slice().reverse().map((e) => '<tr><td class="mono">' + esc(e.ts || '') + '</td><td class="mono">' + esc(e.action || '') + '</td><td class="mono">' + esc(e.target || '') + '</td><td>' + esc(e.result || '') + '</td><td>' + esc(translateAuditDetail(e.detail)) + '</td></tr>').join('') || '<tr><td colspan="5">—</td></tr>';
  }
  async function runQuickAction(action, target) {
    if (action === 'service_restart' && !window.confirm(tKey('actions_confirm_restart'))) return;
    const box = $('qa-result-box');
    try {
      const r = await apiFetch('/api/actions/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: action, target: target || '' }),
      });
      const d = await r.json();
      if (box) {
        box.classList.remove('hidden');
        box.textContent = d.logs ? d.logs.text : JSON.stringify(d, null, 2);
      }
      showToast(d.ok ? tKey('toast_action_done', 'Action completed') : (d.error ? translateServerMsg(d.error) : tKey('toast_action_failed', 'Action failed')), d.ok ? 'ok' : 'err');
      loadQuickActions();
    } catch (e) { showToast(String(e), 'err'); }
  }
  if ($('btn-qa-hw')) $('btn-qa-hw').addEventListener('click', () => runQuickAction('refresh_hardware', ''));
  if ($('btn-qa-diag')) $('btn-qa-diag').addEventListener('click', () => runQuickAction('check_diagnostics', ''));
  if ($('btn-audit-refresh')) $('btn-audit-refresh').addEventListener('click', loadQuickActions);
  // ==================== v1.1.0 OPT-IN WEB TERMINAL ====================
  async function loadTerminalStatus() {
    if (!isAuthenticated) return;
    try {
      const r = await apiFetch('/api/terminal/status');
      const d = await r.json();
      renderTerminalState(d);
    } catch (e) {}
  }
  function renderTerminalState(d) {
    const running = Boolean(d && d.running);
    const installed = Boolean(d && d.ttyd_installed);
    if ($('term-status-badge')) $('term-status-badge').textContent = tKey(running ? 'term_running_badge' : 'term_disabled_badge');
    if ($('btn-term-start')) $('btn-term-start').classList.toggle('hidden', running);
    if ($('btn-term-stop')) $('btn-term-stop').classList.toggle('hidden', !running);
    if ($('btn-term-open')) $('btn-term-open').classList.toggle('hidden', !running);
    if ($('term-missing-box')) $('term-missing-box').classList.toggle('hidden', installed);
    if ($('term-install-hint') && d && d.install_hint) $('term-install-hint').textContent = d.install_hint;
    const frame = $('terminal-frame');
    if (frame) {
      if (running) {
        if (frame.getAttribute('src') !== '/terminal/') frame.setAttribute('src', '/terminal/');
        frame.classList.remove('hidden');
      } else {
        frame.classList.add('hidden');
        frame.removeAttribute('src');
      }
    }
  }
  if ($('btn-term-start')) {
    $('btn-term-start').addEventListener('click', async () => {
      try {
        const r = await apiFetch('/api/terminal/start', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
        const d = await r.json();
        renderTerminalState(d);
        if (!d.ok) showToast(d.error ? translateServerMsg(d.error) : tKey('term_missing_ttyd'), 'err');
      } catch (e) { showToast(String(e), 'err'); }
    });
  }
  if ($('btn-term-stop')) {
    $('btn-term-stop').addEventListener('click', async () => {
      try {
        const r = await apiFetch('/api/terminal/stop', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
        const d = await r.json();
        renderTerminalState(d);
      } catch (e) {}
    });
  }
  // ==================== STARTUP AUTH CHECK ====================
  async function bootApp() {
    try {
      const r = await fetch('/api/auth/status', { credentials: 'same-origin', cache: 'no-store' });
      const st = await r.json();
      if (st.authenticated) {
        csrfToken = st.csrf_token || '';
        isAuthenticated = true;
        hideAuthOverlay();
        fetchStatus(false);
        loadTelemetryHistory(); loadLocalModels(); loadRemoteAccess();
        setPollingInterval(10);
      } else {
        isAuthenticated = false;
        showAuthOverlay(st.setup_required ? 'setup' : 'login');
      }
    } catch (e) {
      showAuthOverlay('login');
    }
  }

  // ==================== KALLUBI AI HUB v1.2.0 FEATURES ====================
  let currentDirWritable = false;
  let currentPreviewPath = '';
  let currentPreviewText = '';

  function renderAlertsBanner(alerts) {
    const box = $('alerts-banner');
    if (!box) return;
    if (!alerts || alerts.length === 0) {
      box.classList.add('hidden');
      box.innerHTML = '';
      return;
    }
    box.innerHTML = alerts.map((a) => (
      '<div class="alert-item ' + (a.severity === 'critical' ? 'critical' : 'warning') + '">' +
      '<div><strong>' + esc(tKey('alerts_banner_title') || 'Hardware Alert') + ':</strong> ' + esc(translateAlertText(a.title)) +
      ' <span class="muted-sm">(' + esc(translateAlertText(a.detail || '')) + ')</span></div>' +
      '</div>'
    )).join('');
    box.classList.remove('hidden');
  }

  async function loadTelemetryHistory() {
    if (!isAuthenticated) return;
    const wrap = $('telemetry-chart-wrap');
    if (!wrap) return;
    try {
      const r = await apiFetch('/api/telemetry/history?points=180');
      const d = await r.json();
      const samples = (d && d.samples) || [];
      if ($('history-sample-count')) $('history-sample-count').textContent = samples.length + ' ' + historySampleWord(samples.length);
      renderTelemetrySvg(wrap, samples);
    } catch (e) {}
  }

  // Singular/plural label for the sample counter (e.g. "1 Sample" / "5 Samples", "1 Messwert" / "5 Messwerte").
  function historySampleWord(n) {
    const many = tKey('history_samples') || 'Samples';
    if (n === 1) return tKey('history_sample_one') || 'Sample';
    const lang = (window.KallubiI18n && window.KallubiI18n.getLang) ? window.KallubiI18n.getLang() : 'de';
    if (lang === 'pl') {
      const m10 = n % 10, m100 = n % 100;
      if (!(m10 >= 2 && m10 <= 4 && !(m100 >= 12 && m100 <= 14))) return tKey('history_samples_many') || many;
    }
    return many;
  }

  function renderTelemetrySvg(wrap, samples) {
    // Plot fills the whole SVG; axis numbers and the power label are crisp HTML outside the stretched SVG.
    const W = 1000, H = 200;
    const pts = samples.length === 1 ? [samples[0], samples[0]] : samples;
    const maxVal = 100;
    const xAt = (i) => (pts.length > 1 ? (i / (pts.length - 1)) * W : 0);
    const yAt = (v) => H - (Math.max(0, Math.min(maxVal, Number(v))) / maxVal) * H;

    const makePath = (key) => {
      let path = '';
      pts.forEach((s, i) => {
        if (s[key] === null || s[key] === undefined) return;
        const cmd = path ? 'L' : 'M';
        path += cmd + xAt(i).toFixed(1) + ',' + yAt(s[key]).toFixed(1) + ' ';
      });
      return path.trim();
    };

    const ticks = [100, 75, 50, 25, 0];
    const gridLines = ticks.map((v) => {
      const y = yAt(v).toFixed(1);
      return '<line x1="0" y1="' + y + '" x2="' + W + '" y2="' + y + '" class="telemetry-grid-line" stroke-width="1" vector-effect="non-scaling-stroke"/>';
    }).join('');
    const yLabels = ticks.map((v) => '<span style="top:' + (100 - v) + '%">' + v + '</span>').join('');

    const pGpu = makePath('gpu_temp');
    const pCpu = makePath('cpu_temp');
    const pRam = makePath('ram_pct');
    const pVram = makePath('vram_pct');
    const last = samples[samples.length - 1] || {};
    const pwrTxt = last.power_w !== null && last.power_w !== undefined ? (tKey('history_power_w') || 'Power W') + ': ' + last.power_w + ' W' : '';

    wrap.innerHTML =
      '<div class="telemetry-chart">' +
        '<div class="telemetry-chart-yaxis" aria-hidden="true">' + yLabels + '</div>' +
        '<div class="telemetry-chart-plot">' +
          '<svg class="telemetry-chart-svg" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" aria-hidden="true">' +
          gridLines +
          (pRam ? '<path d="' + pRam + '" fill="none" stroke="#38BDF8" stroke-width="2" opacity="0.85" vector-effect="non-scaling-stroke"/>' : '') +
          (pVram ? '<path d="' + pVram + '" fill="none" stroke="#10B981" stroke-width="2" opacity="0.85" vector-effect="non-scaling-stroke"/>' : '') +
          (pCpu ? '<path d="' + pCpu + '" fill="none" stroke="#F97316" stroke-width="1.8" stroke-dasharray="4,3" vector-effect="non-scaling-stroke"/>' : '') +
          (pGpu ? '<path d="' + pGpu + '" fill="none" stroke="#EAB308" stroke-width="2.4" vector-effect="non-scaling-stroke"/>' : '') +
          '</svg>' +
        '</div>' +
        (pwrTxt ? '<div class="telemetry-chart-foot">' + esc(pwrTxt) + '</div>' : '') +
      '</div>';
  }

  async function loadLocalModels() {
    if (!isAuthenticated) return;
    const list = $('models-list');
    if (!list) return;
    try {
      const r = await apiFetch('/api/models');
      const d = await r.json();
      if ($('models-vram-pill')) {
        $('models-vram-pill').textContent = d.gpu_vram_gb > 0 ? ('VRAM ' + d.gpu_vram_gb + ' GB') : ('RAM ' + (d.total_ram_gb || 0) + ' GB');
      }
      const models = (d && d.models) || [];
      if (models.length === 0) {
        list.innerHTML = '<div class="v11-empty">' + esc(tKey('models_empty') || 'No local models detected yet.') + '</div>';
        return;
      }
      const fitLabels = {
        fits: tKey('models_fits') || 'Fits GPU',
        tight: tKey('models_tight') || 'Tight / Partial',
        too_large: tKey('models_too_large') || 'CPU / Too Large',
        cpu: tKey('models_too_large') || 'CPU / Too Large',
        unknown: '—'
      };
      list.innerHTML = models.slice(0, 12).map((m) => {
        const est = m.est_vram_gb !== null && m.est_vram_gb !== undefined ? ('~' + m.est_vram_gb + ' GB') : '—';
        const meta = [m.source, m.size_gb ? m.size_gb + ' GB' : '', (tKey('models_vram_est') || 'Est. VRAM') + ': ' + est].filter(Boolean).join(' · ');
        return '<div class="model-row"><div class="model-row-main"><span class="model-row-name">' + esc(m.name) +
               '</span><span class="model-row-meta">' + esc(meta) + '</span></div>' +
               '<span class="fit-badge fit-' + esc(m.fit || 'unknown') + '">' + esc(fitLabels[m.fit] || '—') + '</span></div>';
      }).join('');
    } catch (e) {}
  }

  async function loadRemoteAccess() {
    if (!isAuthenticated) return;
    const badgesEl = $('remote-badges');
    const urlEl = $('remote-url-text');
    const qrBox = $('remote-qr-box');
    const hintEl = $('remote-hint-text');
    if (!urlEl) return;
    try {
      const r = await apiFetch('/api/remote-access');
      const d = await r.json();
      if (!r.ok || d.ok === false) throw new Error(d.error || 'remote-access failed');
      const badges = [];
      if (d.tailscale && d.tailscale.active) {
        badges.push('<span class="fit-badge fit-fits">' + esc(tKey('remote_ts_active') || 'Tailscale active') + ' · ' + esc(d.tailscale.ip || d.tailscale.dns_name) + '</span>');
      }
      if (d.wireguard && d.wireguard.active) {
        badges.push('<span class="fit-badge fit-fits">' + esc(tKey('remote_wg_active') || 'WireGuard active') + ' · ' + esc(d.wireguard.interface) + '</span>');
      }
      if (badgesEl) badgesEl.innerHTML = badges.join('');
      const targetUrl = d.preferred_url || window.location.origin;
      urlEl.textContent = targetUrl;
      if (hintEl) hintEl.classList.toggle('hidden', badges.length > 0);
      if (qrBox && window.KallubiQR) {
        qrBox.innerHTML = window.KallubiQR.renderSvg(targetUrl, { fg: '#111114', bg: '#FFFFFF', quiet: 2 });
      }
    } catch (e) {
      const msg = tKey('remote_error', uiLang() === 'de' ? 'Remote-Zugriff konnte nicht geladen werden.' : 'Remote access could not be loaded.');
      if (urlEl) urlEl.textContent = '—';
      if (badgesEl) badgesEl.innerHTML = '';
      if (hintEl) {
        hintEl.classList.remove('hidden');
        hintEl.textContent = msg;
      }
      if (qrBox) {
        qrBox.innerHTML = '<div class="v11-empty remote-error">' + esc(msg) + '</div>';
      }
    }
  }

  if ($('btn-remote-copy')) {
    $('btn-remote-copy').addEventListener('click', async () => {
      const txt = $('remote-url-text') ? $('remote-url-text').textContent : '';
      if (txt && navigator.clipboard) {
        try { await navigator.clipboard.writeText(txt); showToast(tKey('toast_url_copied', 'URL copied'), 'ok'); } catch (e) {}
      }
    });
  }
  if ($('btn-models-refresh')) $('btn-models-refresh').addEventListener('click', loadLocalModels);
  if ($('btn-remote-refresh')) $('btn-remote-refresh').addEventListener('click', loadRemoteAccess);

  function updateWriteUiState(writable) {
    currentDirWritable = !!writable;
    const badge = $('files-write-badge');
    const hint = $('files-upload-hint');
    const ctrls = $('files-upload-controls');
    if (badge) badge.textContent = writable ? (tKey('files_writable_badge') || 'Writable') : (tKey('files_readonly_badge') || 'Read-only');
    if (hint) hint.textContent = writable ? (tKey('files_upload_drop') || 'Drop a file here or tap Upload (max. 25 MB)') : (tKey('files_upload_disabled') || 'Uploads & editing are disabled by default.');
    if (ctrls) ctrls.classList.toggle('hidden', !writable);
    if ($('btn-file-edit')) $('btn-file-edit').classList.toggle('hidden', !(writable && currentPreviewPath));
  }

  async function uploadSingleFile(file) {
    if (!file || !currentDirWritable) return;
    const fd = new FormData();
    fd.append('root', String(currentFileRoot || '0'));
    fd.append('path', String(currentFilePath || ''));
    fd.append('file', file, file.name);
    try {
      const r = await apiFetch('/api/files/upload', { method: 'POST', body: fd });
      const d = await r.json();
      if (r.ok && d.ok) {
        showToast((tKey('files_upload_ok') || 'File uploaded') + ': ' + d.name, 'ok');
        await loadDirectory(currentFileRoot, currentFilePath);
      } else {
        showToast(d.error ? translateServerMsg(d.error) : tKey('toast_upload_failed', 'Upload failed'), 'err');
      }
    } catch (e) { showToast(String(e), 'err'); }
  }

  if ($('btn-files-upload') && $('files-upload-input')) {
    $('btn-files-upload').addEventListener('click', () => $('files-upload-input').click());
    $('files-upload-input').addEventListener('change', (e) => {
      const f = e.target.files && e.target.files[0];
      if (f) uploadSingleFile(f);
      e.target.value = '';
    });
  }
  if ($('files-upload-bar')) {
    const dz = $('files-upload-bar');
    dz.addEventListener('dragover', (e) => { if (currentDirWritable) { e.preventDefault(); dz.classList.add('dragover'); } });
    dz.addEventListener('dragleave', () => dz.classList.remove('dragover'));
    dz.addEventListener('drop', (e) => {
      e.preventDefault(); dz.classList.remove('dragover');
      if (currentDirWritable && e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
        uploadSingleFile(e.dataTransfer.files[0]);
      }
    });
  }
  if ($('btn-file-edit')) {
    $('btn-file-edit').addEventListener('click', () => {
      if (!currentDirWritable || !currentPreviewPath) return;
      if ($('file-preview-box')) $('file-preview-box').classList.add('hidden');
      if ($('file-editor-box')) {
        $('file-editor-box').value = currentPreviewText;
        $('file-editor-box').classList.remove('hidden');
      }
      $('btn-file-edit').classList.add('hidden');
      if ($('btn-file-save')) $('btn-file-save').classList.remove('hidden');
      if ($('btn-file-cancel')) $('btn-file-cancel').classList.remove('hidden');
    });
  }
  if ($('btn-file-cancel')) {
    $('btn-file-cancel').addEventListener('click', () => {
      if ($('file-editor-box')) $('file-editor-box').classList.add('hidden');
      if ($('file-preview-box')) $('file-preview-box').classList.remove('hidden');
      if ($('btn-file-save')) $('btn-file-save').classList.add('hidden');
      $('btn-file-cancel').classList.add('hidden');
      if ($('btn-file-edit')) $('btn-file-edit').classList.toggle('hidden', !currentDirWritable);
    });
  }
  if ($('btn-file-save')) {
    $('btn-file-save').addEventListener('click', async () => {
      if (!currentPreviewPath || !$('file-editor-box')) return;
      const content = $('file-editor-box').value;
      try {
        const r = await apiFetch('/api/files/save', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ root: Number(currentFileRoot || 0), path: currentPreviewPath, content }),
        });
        const d = await r.json();
        if (r.ok && d.ok) {
          currentPreviewText = content;
          if ($('file-preview-box')) $('file-preview-box').textContent = content;
          if ($('btn-file-cancel')) $('btn-file-cancel').click();
          showToast(tKey('files_save_ok') || 'File saved', 'ok');
        } else {
          showToast(d.error ? translateServerMsg(d.error) : tKey('toast_file_save_failed', 'Save failed'), 'err');
        }
      } catch (e) { showToast(String(e), 'err'); }
    });
  }

  async function loadDiagnosticReport() {
    if (!isAuthenticated || !$('report-preview-box')) return;
    try {
      const r = await apiFetch('/api/report');
      const d = await r.json();
      if (d && d.ok) $('report-preview-box').textContent = localizeReport(d.report || '');
    } catch (e) {}
  }
  if ($('btn-report-gen')) $('btn-report-gen').addEventListener('click', loadDiagnosticReport);
  if ($('btn-report-dl')) {
    $('btn-report-dl').addEventListener('click', async (ev) => {
      if (uiLang() !== 'de') return;
      ev.preventDefault();
      try {
        const r = await apiFetch('/api/report');
        const d = await r.json();
        const blob = new Blob([localizeReport((d && d.report) || '')], { type: 'text/markdown;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url; a.download = (d && d.filename) || 'kallubi-ai-hub-diagnostic-report.md';
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 2000);
      } catch (e) {}
    });
  }
  if ($('btn-report-copy')) {
    $('btn-report-copy').addEventListener('click', async () => {
      const txt = $('report-preview-box') ? $('report-preview-box').textContent : '';
      if (txt && navigator.clipboard) {
        try { await navigator.clipboard.writeText(txt); showToast(tKey('toast_report_copied', 'Report copied'), 'ok'); } catch (e) {}
      }
    });
  }

  async function loadSchedule() {
    if (!isAuthenticated || !$('sched-services-list')) return;
    try {
      const r = await apiFetch('/api/schedule');
      const d = await r.json();
      if (!d || !d.ok) return;
      const sch = d.schedule || {};
      if ($('sched-enabled')) $('sched-enabled').checked = !!sch.enabled;
      if ($('sched-start')) $('sched-start').value = sch.quiet_start || '23:00';
      if ($('sched-end')) $('sched-end').value = sch.quiet_end || '07:00';
      if ($('sched-status-pill')) {
        $('sched-status-pill').textContent = d.in_quiet_window ? (tKey('sched_active_now') || 'Quiet hours active') : (tKey('sched_inactive_now') || 'Normal operation');
      }
      const chosen = new Set(sch.services || []);
      const elig = d.eligible_services || [];
      $('sched-services-list').innerHTML = elig.length
        ? elig.map((s) => '<label class="check-inline"><input type="checkbox" class="sched-svc-cb" value="' + esc(s.id) + '"' + (chosen.has(s.id) ? ' checked' : '') + '><span>' + esc(s.name) + ' (' + esc(s.kind) + ')</span></label>').join('')
        : '<span class="muted-sm">No systemd/docker services configured.</span>';
    } catch (e) {}
  }
  if ($('btn-sched-save')) {
    $('btn-sched-save').addEventListener('click', async () => {
      const svcs = Array.from(document.querySelectorAll('.sched-svc-cb:checked')).map((el) => el.value);
      const body = {
        enabled: !!($('sched-enabled') && $('sched-enabled').checked),
        quiet_start: ($('sched-start') && $('sched-start').value) || '23:00',
        quiet_end: ($('sched-end') && $('sched-end').value) || '07:00',
        services: svcs,
      };
      try {
        const r = await apiFetch('/api/schedule', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        const d = await r.json();
        if (r.ok && d.ok) {
          showToast(tKey('sched_saved') || 'Schedule saved', 'ok');
          loadSchedule();
        } else {
          showToast(d.error ? translateServerMsg(d.error) : tKey('generic_error', 'Error'), 'err');
        }
      } catch (e) { showToast(String(e), 'err'); }
    });
  }

  if ($('set-allow-writes')) $('set-allow-writes').addEventListener('change', (e) => { draftConfig.security = draftConfig.security || {}; draftConfig.security.allow_writes = e.target.checked; markDirty(); });
  if ($('set-writable-dirs')) $('set-writable-dirs').addEventListener('input', (e) => { draftConfig.security = draftConfig.security || {}; draftConfig.security.writable_dirs = e.target.value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean); markDirty(); });
  if ($('set-model-dirs')) $('set-model-dirs').addEventListener('input', (e) => { draftConfig.models = draftConfig.models || {}; draftConfig.models.model_dirs = e.target.value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean); markDirty(); });
  if ($('set-alert-gpu-temp')) $('set-alert-gpu-temp').addEventListener('input', (e) => { draftConfig.alerts = draftConfig.alerts || {}; draftConfig.alerts.gpu_temp_c = Number(e.target.value || 82); markDirty(); });
  if ($('set-alert-disk-pct')) $('set-alert-disk-pct').addEventListener('input', (e) => { draftConfig.alerts = draftConfig.alerts || {}; draftConfig.alerts.disk_percent = Number(e.target.value || 85); markDirty(); });
  if ($('set-alert-webhook')) $('set-alert-webhook').addEventListener('input', (e) => { draftConfig.alerts = draftConfig.alerts || {}; draftConfig.alerts.webhook_url = e.target.value.trim(); markDirty(); });

  if ($('tab-btn-actions')) {
    $('tab-btn-actions').addEventListener('click', () => { loadDiagnosticReport(); loadSchedule(); });
  }

  bootApp();
})();
