(() => {
  'use strict';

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
    if (meta) meta.setAttribute('content', clean === 'light' ? '#F6F4EE' : '#08080a');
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

  function setPollingInterval(seconds) {
    const s = Math.max(3, Math.min(60, Number(seconds) || 10));
    const ms = s * 1000;
    if (pollTimer && currentPollMs === ms) return;
    currentPollMs = ms;
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(() => fetchStatus(false), currentPollMs);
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
    return (d ? d + 'T ' : '') + (h ? h + 'h ' : '') + m + 'm';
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
    $('last-updated').textContent = new Date().toLocaleTimeString('de-DE');

    // Optional Webhook Tab
    const wh = data.webhook || {};
    const whBtn = $('tab-btn-webhook');
    const bentoRightBtn = $('btn-bento-right');
    const bentoRightTxt = $('btn-bento-right-text');
    if (wh.enabled) {
      whBtn.classList.remove('hidden');
      $('tab-label-webhook').textContent = wh.name || 'Webhook';
      $('wh-panel-title').textContent = (wh.name || 'Webhook') + ' – Nachricht senden';
      $('wh-panel-sub').textContent = wh.subtitle || 'Direkt eine Nachricht über dein Webhook-Plugin senden';
      bentoRightTxt.textContent = 'An ' + (wh.name || 'Webhook') + ' senden';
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
    $('hero-hardware').textContent = (hw.display_label || hw.label || 'Lokales System').toUpperCase();
    const hb = $('hero-badge');

    const profilesBox = $('hero-right-profiles');
    const actionsBox = $('hero-right-actions');

    if (data.show_mode_switcher && data.profiles && data.profiles.length > 0) {
      profilesBox.classList.remove('hidden');
      actionsBox.classList.add('hidden');
      hb.className = 'eyebrow-pill';
      hb.textContent = activeProfile ? activeProfile.name.toUpperCase() : 'PROFIL BEREIT';
      $('hero-title').textContent = activeProfile
        ? activeProfile.name + ' aktiv'
        : 'Arbeitsprofil wählen';
      $('hero-sub').textContent = activeProfile && activeProfile.description
        ? activeProfile.description
        : 'Wechsle per Klick zwischen deinen konfigurierten GPU- & Arbeitsprofilen.';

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
      const stLabel = isOnline ? 'Online' : (isPaused ? 'Pausiert' : 'Offline');
      const iconSvg = ICONS[s.icon] || ICONS.server;

      if (isPaused && s.profile_id) {
        return '<button class="quick-tile" type="button" data-paused-svc="' + esc(s.id) + '" data-target-profile="' + esc(s.profile_id) + '" data-direct-href="' + esc(res.href || '') + '">'
          + '<div class="quick-tile-top"><div class="quick-icon">' + iconSvg + '</div>'
          + '<span class="state-pill inactive">' + esc(stLabel) + '</span></div>'
          + '<div><h3 class="quick-name">' + esc(s.name) + '</h3><p class="quick-desc">' + esc(localizeDesc(s.description || s.category)) + '</p></div>'
          + '<div class="quick-foot"><span>1-Klick Umschalten</span><span class="quick-arrow">Aktivieren →</span></div>'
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
        $('profile-modal-title').textContent = (svc ? svc.name : 'Dienst') + ' pausiert';
        $('profile-modal-sub').textContent = 'Gehört zum Profil „' + (targetProf ? targetProf.name : pendingSwitchProfileId) + '“';
        $('profile-modal-copy').textContent = 'Möchtest du jetzt mit 1 Klick in das Profil „' + (targetProf ? targetProf.name : pendingSwitchProfileId) + '“ wechseln, damit genügend Grafikspeicher frei ist?';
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
      listEl.innerHTML = '<div class="empty-msg">Keine Dienste aktiviert. Nutze oben „System scannen“ oder füge in den Einstellungen einen Dienst hinzu.</div>';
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
    $('uptime-pill').textContent = 'Uptime ' + formatUptime(sys.uptime_s);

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
    $('sub-cpu').textContent = 'Load ' + (sys.load_1m || 0) + ' · ' + (sys.cpus || 1) + ' Threads';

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
      const r = await fetch('/api/status?t=' + Date.now(), { cache: 'no-store' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const data = await r.json();
      if (mySeq !== statusSeq) return; // newer request in flight: drop stale result
      renderStatus(data);
    } catch (e) {
      if (mySeq !== statusSeq) return;
      $('status-pill').className = 'sidebar-status warn';
      $('status-pill-text').textContent = 'OFFLINE';
    } finally {
      if (spin) setTimeout(() => btn.classList.remove('spin'), 320);
    }
  }

  async function handleProfileSwitch(profileId) {
    if (!profileId) return;
    document.querySelectorAll('[data-switch-profile]').forEach((b) => { b.disabled = true; });
    showToast('Schalte Profil um…', 'ok');
    try {
      const r = await fetch('/api/profile/switch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: profileId }),
      });
      const res = await r.json();
      if (res.ok) {
        showToast('Profil erfolgreich umgeschaltet.', 'ok');
        await fetchStatus(true);
      } else {
        showToast(res.error || 'Umschalten fehlgeschlagen.', 'err');
      }
    } catch (e) {
      showToast('Verbindungsfehler beim Umschalten.', 'err');
    } finally {
      document.querySelectorAll('[data-switch-profile]').forEach((b) => { b.disabled = false; });
    }
  }

  // ==================== DIAGNOSTICS ====================
  async function openDiagnostics() {
    openModal('diag-modal');
    $('diag-list').innerHTML = '<div class="empty-msg">Prüfe lokale Dienste…</div>';
    $('diag-tips').classList.add('hidden');
    try {
      const r = await fetch('/api/diagnostics', { cache: 'no-store' });
      const d = await r.json();
      $('diag-time').textContent = 'Geprüft ' + new Date().toLocaleTimeString('de-DE');
      if (!d.checks || d.checks.length === 0) {
        $('diag-list').innerHTML = '<div class="empty-msg">Noch keine aktivierten Dienste vorhanden.</div>';
      } else {
        $('diag-list').innerHTML = d.checks.map((c) => {
          return '<div class="diag-row"><div class="diag-row-top">'
            + '<div class="svc-left"><span class="dot ' + (c.ok ? 'active' : 'inactive') + '"></span>'
            + '<span class="svc-name">' + esc(c.name) + '</span>'
            + (c.port ? '<span class="svc-unit">:' + esc(c.port) + '</span>' : '')
            + '</div>'
            + '<div class="svc-right"><span class="muted-sm">' + esc(c.detail) + '</span>'
            + '<span class="mono-pill">' + esc(c.ms) + ' ms</span></div></div>'
            + (c.tip ? '<div class="diag-tip">Tipp: ' + esc(c.tip) + '</div>' : '')
            + '</div>';
        }).join('');
      }
      if (d.tips && d.tips.length > 0) {
        $('diag-tips').classList.remove('hidden');
        $('diag-tips').innerHTML = d.tips.map((t) =>
          '<div class="tip-box"><strong>' + esc(t.title) + '</strong><p>' + esc(t.text) + '</p></div>'
        ).join('');
      }
    } catch (e) {
      $('diag-list').innerHTML = '<div class="empty-msg">Diagnose konnte nicht geladen werden.</div>';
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
    $('wh-feedback').textContent = 'Sende…';
    try {
      const r = await fetch('/api/webhook/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title, message: msg }),
      });
      const res = await r.json();
      if (res.ok) {
        $('wh-msg').value = '';
        $('wh-feedback').textContent = 'Gesendet (' + (res.detail || 'OK') + ')';
        showToast('Nachricht erfolgreich gesendet.', 'ok');
      } else {
        $('wh-feedback').textContent = res.detail || 'Fehler beim Senden';
        showToast(res.detail || 'Fehler beim Senden.', 'err');
      }
    } catch (err) {
      $('wh-feedback').textContent = 'Verbindungsfehler';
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
      ? 'Ungespeicherte Änderungen – bitte auf „Einstellungen speichern“ klicken'
      : 'Alle Änderungen gespeichert';
  }

  async function loadConfigIntoSettings() {
    try {
      const r = await fetch('/api/config', { cache: 'no-store' });
      const data = await r.json();
      draftConfig = JSON.parse(JSON.stringify(data.config));
      savedConfigJson = JSON.stringify(draftConfig);
      $('cfg-file-name').textContent = data.config_file || 'hub-config.json';
      renderSettingsForm();
      markDirty();
    } catch (e) {
      showToast('Konfiguration konnte nicht geladen werden.', 'err');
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
      list.innerHTML = '<div class="muted-sm">Kein Proxy-Mapping aktiv (Standard-Ports werden direkt genutzt).</div>';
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
      el.innerHTML = '<div class="empty-msg">Noch keine Dienste hinterlegt. Klicke auf „System jetzt neu scannen“ oder „+ Dienst hinzufügen“.</div>';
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
      el.innerHTML = '<div class="empty-msg">Keine GPU-/Arbeitsprofile angelegt. Das Cockpit bleibt ohne Profil-Umschalter maximal aufgeräumt – oder lege oben eigene Profile an (z. B. Chat, Bilder, Video).</div>';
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
        + '<button class="btn-mini" type="button" data-prof-edit="' + idx + '">Bearbeiten</button>'
        + '<button class="btn-danger-mini" type="button" data-prof-del="' + idx + '">Entfernen</button>'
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

    $('svc-modal-title').textContent = isNew ? 'Neuen Dienst hinzufügen' : 'Dienst bearbeiten';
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
    $('prof-modal-title').textContent = isNew ? 'Neues Profil anlegen' : 'Profil bearbeiten';
    $('prof-edit-idx').value = String(idx);
    $('prof-f-name').value = p.name || '';
    $('prof-f-icon').value = p.icon || 'spark';
    $('prof-f-desc').value = p.description || '';
    $('prof-f-cmd').value = p.command || '';

    const svcs = draftConfig.services || [];
    const renderChecks = (boxId, selected) => {
      const box = $(boxId);
      if (svcs.length === 0) {
        box.innerHTML = '<div class="muted-sm">Erst Dienste anlegen</div>';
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
    showToast('Scanne lokale Ports, systemd, Docker & Hardware…', 'ok');
    try {
      const r = await fetch('/api/discover', { cache: 'no-store' });
      const d = await r.json();
      lastDiscovery = d;
      $('discover-result').classList.remove('hidden');
      $('discover-summary').textContent = 'Hardware: ' + (d.hardware ? d.hardware.label : '—')
        + ' · ' + (d.services ? d.services.length : 0) + ' Dienste gefunden'
        + (d.profiles && d.profiles.length ? ' · ' + d.profiles.length + ' GPU-Profile vorgeschlagen' : '');

      const list = $('discover-list');
      if (!d.services || d.services.length === 0) {
        list.innerHTML = '<div class="empty-msg">Keine laufenden Standard-KI-Dienste auf diesem Host gefunden. Du kannst jederzeit unten über „+ Dienst hinzufügen“ eigene Tools eintragen.</div>';
      } else {
        list.innerHTML = d.services.map((s, idx) =>
          '<label class="discover-row">'
          + '<span class="check-inline"><input type="checkbox" data-disc-idx="' + idx + '" checked>'
          + '<strong>' + esc(s.name) + '</strong> <span class="tag-sm muted">' + esc(s.detected_via || s.kind) + '</span></span>'
          + '<span class="state-pill ' + esc(s.state || 'unknown') + '">' + (s.state === 'active' ? 'Aktiv' : 'Gefunden') + '</span>'
          + '</label>'
        ).join('');
      }
    } catch (e) {
      showToast('Auto-Erkennung fehlgeschlagen.', 'err');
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
      const r = await fetch('/api/discover/apply', {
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
        showToast('Erkannte Dienste übernommen & gespeichert.', 'ok');
        fetchStatus(true);
      } else {
        showToast(res.error || 'Übernehmen fehlgeschlagen.', 'err');
      }
    } catch (e) {
      showToast('Verbindungsfehler beim Übernehmen.', 'err');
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
    showToast('Änderungen verworfen.', 'ok');
  });

  $('btn-save-settings').addEventListener('click', async () => {
    const btn = $('btn-save-settings');
    btn.disabled = true;
    try {
      const r = await fetch('/api/config', {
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
        showToast('Einstellungen gespeichert.', 'ok');
        await fetchStatus(true);
      } else {
        showToast(res.error || 'Speichern fehlgeschlagen.', 'err');
      }
    } catch (e) {
      showToast('Verbindungsfehler beim Speichern.', 'err');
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
  $('btn-wh-to-settings').addEventListener('click', () => switchTab('settings'));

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
    if (draftConfig) renderSettingsServices();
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
        showToast('URL kopiert', 'ok');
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
    try { await navigator.clipboard.writeText(a); showToast('Adresse kopiert', 'ok'); } catch (e) { showToast(a, 'ok'); }
  });
  function syncSupportBtn() { if ($('btn-open-support')) $('btn-open-support').classList.toggle('hidden', !payAddress()); }
  setInterval(syncSupportBtn, 1500);

  // Apply persisted theme & language immediately
  applyTheme(getTheme());
  if (window.KallubiI18n) {
    window.KallubiI18n.setLang(window.KallubiI18n.getLang());
  }

  fetchStatus(false);
  setPollingInterval(10);
})();
