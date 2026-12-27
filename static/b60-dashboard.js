/* Kallubi AI Hub v1.3.0 - B60 Dashboard (DE/EN, follows hub language) */
(() => {
  'use strict';
  const T = {
    de: {
      nav: 'B60 Cockpit', title: 'B60 Cockpit', nav_generic: 'Cockpit', gpu_mode_k: 'GPU-Modus', mode_img_short: 'Bild (ComfyUI)', ports_show: 'Ports & Details anzeigen', ports_hide: 'Ports & Details ausblenden', svc_active: 'aktiv', mode_llm_short: 'LLM (xe-serve)', mode_img_long: 'Bild (ComfyUI)',
      refresh: 'Aktualisieren', gpu_title: 'GPU', vram: 'VRAM', temp: 'Temperatur', power: 'Leistung', util: 'Auslastung',
      disk_title: 'Speicher', disk_root: 'System /', disk_card: 'Laufwerke', disk_models_note: 'Daten & Modelle',
      svc_title: 'KI-Dienste', hw_title: 'Hardware-Telemetrie', sys_title: 'CPU & RAM', sys_card: 'Prozessor & Arbeitsspeicher',
      cpu_load: 'CPU-Last', ram: 'RAM', cores: 'Kerne', live: 'Live', live_interval: '· alle {s} s',
      health_k: 'Gesamtstatus', ai_svc_k: 'Dienste aktiv', health_ok: 'Alles in Ordnung', health_warn: 'Hinweis', health_crit: 'Störung',
      health_ok_sub: 'Keine Auffälligkeiten erkannt', health_issues: 'Hinweise',
      sensors_missing: 'GPU-Sensoren hier nicht erkannt', no_sensor: 'kein Sensorwert', temp_cool: 'normal', temp_warm: 'erhöht', temp_hot: 'heiß',
      uptime: 'Laufzeit', open: 'Öffnen', port_open: 'Port offen', ai_sub_all: 'Alle Dienste des B60-Stacks',
      mode_title: 'GPU-Modus (b60-mode)', mode_sub: 'LLM (xe-serve) oder Bildmodus (ComfyUI). Der jeweils andere GPU-Dienst wird kontrolliert gestoppt.',
      mode_comfy: 'Bild · ComfyUI', sec_title: 'Sicherheit', sec_ts_ssh: 'Tailscale SSH', sec_fw: 'Firewall (UFW)',
      sec_hub: 'Hub-Bindung', sec_ports: 'Lauschende Ports', sec_watchdog: 'Watchdog',
      node_title: 'Kallubi Node', node_ro: 'nur lesend', node_height: 'Blockhöhe',
      node_sync: 'Sync', node_peers: 'Peers',
      active: 'aktiv', inactive: 'gestoppt', failed: 'Fehler', unknown: 'unbekannt', unavailable: 'nicht verfügbar',
      on: 'an', off: 'aus', yes: 'ja', no: 'nein', reachable: 'erreichbar', unreachable: 'nicht erreichbar',
      synced: 'synchron', syncing: 'synchronisiert', port_closed: 'Port zu', free: 'frei', used: 'belegt',
      root_warn: 'Achtung: Die Systempartition / ist zu {p} % belegt. Große Daten gehören auf ein separates Datenlaufwerk.',
      load_err: 'Dashboard konnte nicht geladen werden.', updated: 'Stand',
      confirm_llm: 'GPU-Modus auf LLM (xe-serve) umschalten? ComfyUI wird dabei gestoppt.',
      confirm_comfy: 'GPU-Modus auf ComfyUI umschalten? xe-serve wird dabei gestoppt.',
      switching: 'Schalte um …', switched: 'GPU-Modus umgeschaltet.', switch_failed: 'Umschalten fehlgeschlagen',
      mode_missing: 'b60-mode ist auf diesem Rechner nicht installiert.',
      mode_llm: 'Modus: LLM', mode_img: 'Modus: ComfyUI', mode_conflict: 'Konflikt', mode_idle: 'Leerlauf',
      problems: 'Probleme', no_problems: 'keine offenen Probleme', loopback: 'nur lokal', exposed: 'im Netz',
      not_installed: 'nicht installiert', wd_timer: 'Timer', check: 'Hinweis',
      root_full: 'System / über 80 %',
    },
    en: {
      nav: 'B60 Cockpit', title: 'B60 Cockpit', nav_generic: 'Cockpit', gpu_mode_k: 'GPU mode', mode_img_short: 'Image (ComfyUI)', ports_show: 'Show ports & details', ports_hide: 'Hide ports & details', svc_active: 'active', mode_llm_short: 'LLM (xe-serve)', mode_img_long: 'Image (ComfyUI)',
      refresh: 'Refresh', gpu_title: 'GPU', vram: 'VRAM', temp: 'Temperature', power: 'Power', util: 'Utilization',
      disk_title: 'Storage', disk_root: 'System /', disk_card: 'Drives', disk_models_note: 'Data & models',
      svc_title: 'AI services', hw_title: 'Hardware telemetry', sys_title: 'CPU & RAM', sys_card: 'Processor & memory',
      cpu_load: 'CPU load', ram: 'RAM', cores: 'cores', live: 'Live', live_interval: '· every {s} s',
      health_k: 'Overall status', ai_svc_k: 'Services active', health_ok: 'All good', health_warn: 'Attention', health_crit: 'Issue',
      health_ok_sub: 'No issues detected', health_issues: 'Notes',
      sensors_missing: 'GPU sensors not detected here', no_sensor: 'no sensor reading', temp_cool: 'normal', temp_warm: 'elevated', temp_hot: 'hot',
      uptime: 'Uptime', open: 'Open', port_open: 'port open', ai_sub_all: 'All services of the B60 stack',
      mode_title: 'GPU mode (b60-mode)', mode_sub: 'LLM (xe-serve) or image mode (ComfyUI). The other GPU service is stopped in a controlled way.',
      mode_comfy: 'Image · ComfyUI', sec_title: 'Security', sec_ts_ssh: 'Tailscale SSH', sec_fw: 'Firewall (UFW)',
      sec_hub: 'Hub binding', sec_ports: 'Listening ports', sec_watchdog: 'Watchdog',
      node_title: 'Kallubi Node', node_ro: 'read-only', node_height: 'Block height',
      node_sync: 'Sync', node_peers: 'Peers',
      active: 'active', inactive: 'stopped', failed: 'failed', unknown: 'unknown', unavailable: 'unavailable',
      on: 'on', off: 'off', yes: 'yes', no: 'no', reachable: 'reachable', unreachable: 'unreachable',
      synced: 'synced', syncing: 'syncing', port_closed: 'port closed', free: 'free', used: 'used',
      root_warn: 'Warning: the system partition / is {p}% full. Large data belongs on a separate data drive.',
      load_err: 'Dashboard could not be loaded.', updated: 'Updated',
      confirm_llm: 'Switch GPU mode to LLM (xe-serve)? ComfyUI will be stopped.',
      confirm_comfy: 'Switch GPU mode to ComfyUI? xe-serve will be stopped.',
      switching: 'Switching …', switched: 'GPU mode switched.', switch_failed: 'Switch failed',
      mode_missing: 'b60-mode is not installed on this machine.',
      mode_llm: 'Mode: LLM', mode_img: 'Mode: ComfyUI', mode_conflict: 'Conflict', mode_idle: 'Idle',
      problems: 'problems', no_problems: 'no open problems', loopback: 'local only', exposed: 'network',
      not_installed: 'not installed', wd_timer: 'timer', check: 'Attention',
      root_full: 'System / above 80%',
    },
  };
  const $ = (id) => document.getElementById(id);
  const lang = () => ((document.documentElement.lang || 'de').toLowerCase().startsWith('de') ? 'de' : 'en');
  const t = (k) => (T[lang()][k] != null ? T[lang()][k] : k);
  const fmt = (n, d = 1) => (n == null || isNaN(Number(n)) ? '—' : Number(n).toLocaleString(lang() === 'de' ? 'de-DE' : 'en-US', { maximumFractionDigits: d }));
  const fmtGb = (n) => (n == null || isNaN(Number(n)) ? '—' : Number(n).toLocaleString(lang() === 'de' ? 'de-DE' : 'en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }));
  const num = (n) => (n == null || n === '' || isNaN(Number(n)) ? null : Number(n));
  const setText = (id, text) => { const el = $(id); if (el) el.textContent = text; };

  // Live refresh interval follows the hub setting (poll_interval_s, default 10 s).
  let pollSec = 10;
  let pollTimer = null;
  let pollTick = null;
  const INTERVAL_TXT = {
    de: '· alle {s} s', en: '· every {s} s', es: '· cada {s} s', fr: '· toutes les {s} s',
    it: '· ogni {s} s', pt: '· a cada {s} s', nl: '· elke {s} s', pl: '· co {s} s',
    tr: '· her {s} sn', ja: '· {s} 秒ごと',
  };
  const uiLang = () => (document.documentElement.lang || 'de').toLowerCase().slice(0, 2);
  function intervalText() {
    const tpl = INTERVAL_TXT[uiLang()] || (lang() === 'de' ? INTERVAL_TXT.de : INTERVAL_TXT.en);
    return tpl.replace('{s}', String(pollSec));
  }
  function renderInterval() {
    document.querySelectorAll('.b60-live-int').forEach((el) => { el.textContent = intervalText(); });
  }
  function setPollInterval(sec) {
    const s = Math.max(3, Math.min(60, Math.round(Number(sec) || 10)));
    renderInterval();
    if (s === pollSec && pollTimer) return;
    pollSec = s;
    renderInterval();
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(() => {
      const p = $('panel-b60');
      if (p && p.classList.contains('active') && !document.hidden && typeof pollTick === 'function') pollTick();
    }, pollSec * 1000);
  }

  function applyI18n() {
    document.querySelectorAll('[data-b60-i18n]').forEach((el) => { if (el.getAttribute('data-b60-i18n') === 'live_interval') return; el.textContent = t(el.getAttribute('data-b60-i18n')); });
    renderInterval();
    document.querySelectorAll('[data-b60-i18n-aria]').forEach((el) => { el.setAttribute('aria-label', t(el.getAttribute('data-b60-i18n-aria'))); });
  }

  function csrf() {
    const m = document.cookie.split(';').map((s) => s.trim()).find((s) => s.startsWith('hub_csrf='));
    return m ? decodeURIComponent(m.slice(9)) : '';
  }

  async function api(url, opts) {
    const o = Object.assign({ credentials: 'same-origin', cache: 'no-store' }, opts || {});
    o.headers = Object.assign({}, o.headers || {});
    if (o.method && o.method !== 'GET') {
      o.headers['Content-Type'] = 'application/json';
      const tok = window.__kallubiCsrf || csrf();
      if (tok) o.headers['X-CSRF-Token'] = tok;
    }
    return fetch(url, o);
  }

  function setDD(id, text, cls) {
    const el = $(id); if (!el) return;
    el.textContent = text;
    el.className = cls || '';
  }
  function setBar(id, pct, level) {
    const el = $(id); if (!el) return;
    const p = Math.max(0, Math.min(100, Number(pct) || 0));
    el.style.width = p + '%';
    el.parentElement.classList.toggle('warn', level === 'warn');
    el.parentElement.classList.toggle('crit', level === 'crit');
    el.parentElement.classList.toggle('empty', pct == null);
  }
  const stateLabel = (s) => t({ active: 'active', inactive: 'inactive', failed: 'failed', unavailable: 'unavailable' }[s] || 'unknown');
  const levelOf = (pct, warn, crit) => (pct == null ? '' : pct >= crit ? 'crit' : pct >= warn ? 'warn' : 'ok');

  let last = null;

  function setDot(id, cls) {
    const el = $(id); if (!el) return;
    el.className = 'b60-dot' + (cls ? ' ' + cls : '');
  }
  function setMeta(id, text, cls) {
    const el = $(id); if (!el) return;
    el.textContent = text;
    el.className = 'b60-block-meta' + (cls ? ' ' + cls : '');
  }
  function setChip(id, text, cls) {
    const el = $(id); if (!el) return;
    el.textContent = text;
    el.className = 'b60-chip' + (cls ? ' ' + cls : '');
  }
  function fmtUptime(s) {
    s = num(s);
    if (s == null || s <= 0) return '';
    const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60);
    if (d > 0) return d + ' d ' + h + ' h';
    if (h > 0) return h + ' h ' + m + ' min';
    return m + ' min';
  }


  function serviceOpenHref(svc) {
    const port = svc && svc.port;
    const fallback = location.protocol + '//' + location.hostname + ':' + port + '/';
    if (!port) return fallback;
    const ctx = window.KallubiLinkContext || {};
    const dashHasMap = last && last.proxy_port_map && typeof last.proxy_port_map === 'object';
    const override = String((last && last.host_override) || ctx.host_override || '').trim();
    const host = override || location.hostname || '127.0.0.1';
    const proto = location.protocol === 'https:' ? 'https:' : 'http:';
    const map = dashHasMap ? last.proxy_port_map : (ctx.proxy_port_map || {});
    const isLocal = host === '127.0.0.1' || host === 'localhost';
    const mapped = (!isLocal && map && map[String(port)]) ? map[String(port)] : port;
    return proto + '//' + host + ':' + mapped + '/';
  }

  const AI_IDS = ['xe-serve', 'open-webui', 'comfyui', 'b60-voice', 'api-proxy', 'hub'];
  const OPEN_PORTS = { 3000: 1, 8188: 1, 8002: 1, 3090: 1 };

  function renderServices(services) {
    const ul = $('b60-services');
    ul.textContent = '';
    // KI-Dienste shows only the 6 AI & Hub services; Tailscale and b60-watchdog live once in Sicherheit.
    services = services.filter((s) => AI_IDS.includes(s.id));
    let activeCount = 0;
    services.forEach((s) => {
      if (s.state === 'active') activeCount++;
      const li = document.createElement('li');
      li.className = 'b60-svc-card' + (AI_IDS.includes(s.id) ? ' ai' : '') + (s.state === 'active' ? ' is-active' : '');
      li.dataset.svc = s.id || '';
      const top = document.createElement('div');
      top.className = 'b60-svc-top';
      const name = document.createElement('div');
      name.className = 'b60-svc-name';
      const dot = document.createElement('i');
      dot.className = 'b60-dot ' + (s.health === 'ok' ? 'ok' : s.health === 'warn' ? 'warn' : s.health === 'crit' ? 'crit' : '');
      const label = document.createElement('span');
      label.textContent = s.name;
      name.append(dot, label);
      top.append(name);
      if (s.port) {
        const port = document.createElement('span');
        port.className = 'b60-port-badge';
        port.textContent = ':' + s.port;
        top.append(port);
      }
      const bottom = document.createElement('div');
      bottom.className = 'b60-svc-bottom';
      const metaEl = document.createElement('span');
      metaEl.className = 'b60-svc-meta' + (s.health === 'warn' ? ' warn' : s.health === 'crit' ? ' crit' : s.health === 'ok' ? ' ok' : '');
      let txt = stateLabel(s.state);
      if (s.port && s.state === 'active') txt += ' · ' + (s.port_open === false ? t('port_closed') : s.port_open === true ? t('port_open') : '');
      metaEl.textContent = txt.replace(/ · $/, '');
      bottom.append(metaEl);
      // No self-link: the Kallubi AI Hub card never links to the page the user is already on.
      const isSelf = s.id === 'hub' || Number(s.port) === 3090;
      if (!isSelf && s.port && OPEN_PORTS[s.port] && s.state === 'active' && s.port_open !== false) {
        const a = document.createElement('a');
        a.className = 'b60-svc-open';
        a.href = serviceOpenHref(s);
        a.target = '_blank';
        a.rel = 'noopener';
        a.textContent = t('open') + ' →';
        bottom.append(a);
      }
      li.append(top, bottom);
      ul.append(li);
    });
    return activeCount;
  }

  function render(d) {
    last = d;
    const gm = d.gpu_mode || {};
    const g = d.gpu || {};
    const sys = d.system || {};
    const gpuKnown = !!(g.name && g.vendor && g.vendor !== 'cpu');
    setText('b60-gpu-name', gpuKnown ? g.name : 'GPU');
    // Single start entry: "B60 Cockpit" on the B60, plain "Cockpit" on other machines.
    const isB60 = /\bb60\b/i.test(String(g.name || '')) || /b60/i.test(String((d.gpu_mode || {}).mode || '') + String(d.host_kind || ''));
    const startLabel = (!isB60 && gm.switch_available === false && g.vendor !== 'intel') ? t('nav_generic') : t('nav');
    // Exactly one GPU mode switcher on the B60: the integrated one inside the GPU-MODUS card.
    // On non-B60 machines (no b60-mode helper, no Intel GPU) the profile switcher stays available.
    const b60ModeActive = isB60 || g.vendor === 'intel' || gm.switch_available === true;
    const slot = $('b60-profile-slot');
    if (slot) {
      slot.classList.toggle('b60-dup-hidden', b60ModeActive);
      slot.setAttribute('aria-hidden', b60ModeActive ? 'true' : 'false');
    }
    document.documentElement.classList.toggle('b60-hw', b60ModeActive);
    document.querySelectorAll('[data-b60-i18n="nav"], [data-b60-i18n="title"]').forEach((el) => { el.textContent = startLabel; });
    const modeText = { llm: t('mode_llm_short'), comfy: t('mode_img_long'), conflict: t('mode_conflict'), idle: t('mode_idle') };
    setText('b60-mode-text', modeText[gm.mode] || t('unknown'));
    setDot('b60-mode-dot', gm.mode === 'llm' || gm.mode === 'comfy' ? 'ok' : gm.mode === 'conflict' ? 'crit' : gm.mode === 'idle' ? 'warn' : '');
    const badge = $('b60-mode-badge');
    if (badge) badge.className = 'b60-mode-badge' + (gm.mode === 'conflict' ? ' crit' : '');
    ['llm', 'comfy'].forEach((mode) => {
      const b = $('b60-mode-' + mode);
      if (!b) return;
      b.classList.toggle('active', gm.mode === mode);
      b.setAttribute('aria-pressed', gm.mode === mode ? 'true' : 'false');
      b.disabled = !gm.switch_available;
      b.title = gm.switch_available ? '' : t('mode_missing');
    });

    // GPU telemetry
    let vu = num(g.vram_used_gb);
    const vt = num(g.vram_total_gb);
    let vp = num(g.vram_pct);
    if (vp == null && vu != null && vt) vp = vu * 100 / vt;
    // Total known but no live usage (e.g. all GPU apps stopped): show a clean 0.0 / total.
    if (vu == null && vt != null && vt > 0) { vu = 0; if (vp == null) vp = 0; }
    if (vu != null && vt != null) setText('b60-vram-val', fmtGb(vu) + ' / ' + fmtGb(vt) + ' GB');
    else if (vp != null) setText('b60-vram-val', fmt(vp, 0) + ' %');
    else setText('b60-vram-val', '—');
    setBar('b60-vram-bar', vp, levelOf(vp, 85, 95));
    setText('b60-vram-detail', vp != null ? fmt(vp, 0) + ' % ' + t('used') + (vt != null && vu != null ? ' · ' + fmt(Math.max(0, vt - vu)) + ' GB ' + t('free') : '') : t('no_sensor'));
    const util = num(g.util_pct);
    setText('b60-util-val', util != null ? fmt(util, 0) + ' %' : '—');
    setBar('b60-util-bar', util, '');
    const temp = num(g.temp_c);
    const tempEl = $('b60-temp-val');
    if (tempEl) {
      tempEl.textContent = temp != null ? fmt(temp, 0) + ' °C' : '—';
      const tl = temp == null ? '' : temp >= 85 ? 'crit' : temp >= 75 ? 'warn' : 'ok';
      tempEl.className = 'b60-kpi-v' + (tl ? ' ' + tl : '');
      setText('b60-temp-state', temp == null ? t('no_sensor') : tl === 'crit' ? t('temp_hot') : tl === 'warn' ? t('temp_warm') : t('temp_cool'));
    }
    const pw = num(g.power_w);
    setText('b60-power-val', pw != null ? fmt(pw, 1) + ' W' : '—');
    setText('b60-power-state', pw != null ? '' : t('no_sensor'));
    const meta = [];
    if (!gpuKnown) meta.push(t('sensors_missing'));
    setText('b60-gpu-meta', meta.join(' · '));
    // Top-right card pills removed: the same values already sit under the progress bars.

    // CPU & RAM
    const cpu = num(sys.cpu_pct);
    const cores = num(sys.cpu_cores);
    setText('b60-cpu-val', cpu != null ? fmt(cpu, 0) + ' %' : '—');
    setBar('b60-cpu-bar', cpu, levelOf(cpu, 80, 90));
    const cpuDetail = [];
    if (cores != null) cpuDetail.push(fmt(cores, 0) + ' ' + t('cores'));
    if (num(sys.cpu_temp_c) != null) cpuDetail.push(fmt(sys.cpu_temp_c, 0) + ' °C');
    setText('b60-cpu-detail', cpuDetail.join(' · ') || '—');

    const rp = num(sys.ram_pct), ru = num(sys.ram_used_gb), rt = num(sys.ram_total_gb);
    setText('b60-ram-val', rp != null ? fmt(rp, 0) + ' %' : '—');
    setBar('b60-ram-bar', rp, levelOf(rp, 80, 90));
    setText('b60-ram-detail', ru != null && rt != null ? fmt(ru) + ' / ' + fmt(rt) + ' GB · ' + fmt(Math.max(0, rt - ru)) + ' GB ' + t('free') : '—');
    const up = fmtUptime(sys.uptime_s);
    setText('b60-uptime', up ? t('uptime') + ' ' + up : '—');

    // Storage
    const disks = d.disks || {};
    const r = disks.root || {};
    const m = disks.models2 || {};
    if (m.mount) setText('b60-m2-mount', m.mount);
    setText('b60-root-val', r.available ? fmt(r.pct, 0) + ' %' : t('unavailable'));
    setBar('b60-root-bar', r.available ? r.pct : null, r.level);
    setText('b60-root-detail', r.available ? fmt(r.used_gb) + ' / ' + fmt(r.total_gb) + ' GB · ' + fmt(r.free_gb) + ' GB ' + t('free') : '—');
    setText('b60-m2-val', m.available ? fmt(m.pct, 0) + ' %' : t('unavailable'));
    setBar('b60-m2-bar', m.available ? m.pct : null, m.level);
    setText('b60-m2-detail', m.available ? fmt(m.used_gb) + ' / ' + fmt(m.total_gb) + ' GB · ' + fmt(m.free_gb) + ' GB ' + t('free') : '—');
    const rootHot = r.available && (r.level === 'warn' || r.level === 'crit');

    const diskCard = $('b60-stat-disk');
    if (diskCard) diskCard.classList.toggle('attention', !!rootHot);
    const warn = $('b60-root-warning');
    if (rootHot) {
      warn.textContent = t('root_warn').replace('{p}', fmt(r.pct, 0));
      warn.classList.remove('hidden');
      warn.classList.toggle('crit', r.level === 'crit');
    } else {
      warn.classList.add('hidden');
    }

    // Node (subtle footer)
    const n = d.node || {};
    const loc = lang() === 'de' ? 'de-DE' : 'en-US';
    setText('b60-node-height', n.blockheight != null ? Number(n.blockheight).toLocaleString(loc) : '—');
    const sp = n.sync_progress;
    setText('b60-node-sync', sp != null ? fmt(sp, sp >= 99.95 ? 0 : 1) + ' %' : '—');
    setText('b60-node-peers', n.peers != null ? String(n.peers) : '—');
    setText('b60-node-state', n.reachable ? (sp != null && sp >= 99.9 ? t('synced') : t('reachable')) : t('unreachable'));
    setText('b60-node-detail', n.reachable ? 'kallubi-bsv-explorer.de' : (n.error ? String(n.error) : '—'));
    setDot('b60-node-dot', n.reachable ? 'ok' : '');

    // Services
    const services = d.services || [];
    // Count only the 6 AI & Hub services shown under KI-Dienste, so the top KPI matches the grid.
    const ai = services.filter((s) => AI_IDS.includes(s.id));
    const activeCount = renderServices(services);
    setText('b60-svc-count', '');
    setText('b60-ai-count', String(activeCount));
    setText('b60-ai-total', '/ ' + ai.length);
    setBar('b60-ai-bar', ai.length ? activeCount * 100 / ai.length : 0, '');
    setText('b60-ai-sub', lang() === 'de' ? 'KI-Stack' : 'AI stack');

    // Security
    const sec = d.security || {};
    const ts = sec.tailscale || {};
    if (ts.ssh === true) { setDD('b60-sec-ssh', t('active')); setDot('b60-sec-ssh-dot', 'ok'); }
    else if (ts.ssh === false) { setDD('b60-sec-ssh', t('off')); setDot('b60-sec-ssh-dot', 'warn'); }
    else { setDD('b60-sec-ssh', (ts.service === 'active' ? 'Tailscale ' + t('active') + ' · SSH ' : '') + t('unknown')); setDot('b60-sec-ssh-dot', ts.service === 'active' ? '' : 'warn'); }
    const fw = sec.firewall || {};
    if (!fw.installed) { setDD('b60-sec-fw', t('not_installed')); setDot('b60-sec-fw-dot', 'warn'); }
    else if (fw.active === true) { setDD('b60-sec-fw', t('active')); setDot('b60-sec-fw-dot', 'ok'); }
    else if (fw.active === false) { setDD('b60-sec-fw', t('inactive')); setDot('b60-sec-fw-dot', 'warn'); }
    else { setDD('b60-sec-fw', t('unknown')); setDot('b60-sec-fw-dot', ''); }
    const bind = sec.hub_bind || '—';
    const scope = sec.hub_listener_scope;
    setDD('b60-sec-hub', bind + (scope ? ' · ' + (scope === 'loopback' ? t('loopback') : t('exposed')) : ''));
    setDot('b60-sec-hub-dot', scope && scope !== 'loopback' ? 'warn' : 'ok');
    const wd = sec.watchdog || {};
    let wdTxt = t('wd_timer') + ' ' + stateLabel(wd.timer);
    if (wd.state_readable) wdTxt += ' · ' + ((wd.problems || []).length ? t('problems') + ': ' + wd.problems.join(', ') : t('no_problems'));
    setDD('b60-sec-wd', wdTxt);
    setDot('b60-sec-wd-dot', wd.timer === 'active' && !(wd.problems || []).length ? 'ok' : 'warn');
    const secOk = ts.service === 'active' && fw.active === true && wd.timer === 'active';
    setMeta('b60-sec-badge', secOk ? 'OK' : t('check'), secOk ? 'ok' : 'warn');

    const ls = sec.listeners || [];
    setText('b60-sec-ports', ls.length + ' · ' + String(sec.exposed_count || 0) + ' ' + t('exposed'));
    const ll = $('b60-listeners');
    ll.textContent = '';
    ls.forEach((l) => {
      const li = document.createElement('li');
      const a = document.createElement('span');
      a.textContent = ':' + l.port + (l.service ? '  ' + l.service : '');
      const b = document.createElement('span');
      b.textContent = l.scope === 'loopback' ? t('loopback') : t('exposed');
      li.append(a, b);
      ll.append(li);
    });

    // Overall status
    const issues = [];
    let crit = false;
    const failed = services.filter((s) => s.state === 'failed');
    if (failed.length) { crit = true; issues.push(failed.map((s) => s.name).join(', ') + ': ' + t('failed')); }
    if (gm.mode === 'conflict') { crit = true; issues.push('GPU: ' + t('mode_conflict')); }
    if (rootHot) issues.push(t('root_full'));
    if (r.level === 'crit') crit = true;
    if (rp != null && rp >= 90) issues.push('RAM ' + fmt(rp, 0) + ' %');
    if (temp != null && temp >= 85) { crit = true; issues.push('GPU ' + fmt(temp, 0) + ' °C'); }
    const unknownSvc = services.filter((s) => s.state === 'unknown' || s.state === 'unavailable');
    if (unknownSvc.length === services.length && services.length) issues.push(lang() === 'de' ? 'Dienststatus hier nicht ermittelbar' : 'Service status not available here');
    const portWarn = services.filter((s) => s.state === 'active' && s.port_open === false);
    if (portWarn.length) issues.push(portWarn.map((s) => s.name).join(', ') + ': ' + t('port_closed'));
    const lvl = crit ? 'crit' : issues.length ? 'warn' : 'ok';
    setText('b60-overall-text', lvl === 'ok' ? t('health_ok') : lvl === 'warn' ? t('health_warn') : t('health_crit'));
    setDot('b60-overall-dot', lvl);
    const pill = $('b60-overall');
    if (pill) pill.className = 'b60-status-pill ' + lvl;
    setText('b60-overall-sub', issues.length ? issues.slice(0, 3).join(' · ') : t('health_ok_sub'));

    const upd = $('b60-updated');
    if (d.generated_at) upd.textContent = t('updated') + ' ' + new Date(d.generated_at * 1000).toLocaleTimeString(loc);
  }

  async function load() {
    const err = $('b60-error');
    const btn = $('b60-refresh');
    if (btn) btn.classList.add('busy');
    try {
      const res = await api('/api/b60/dashboard');
      if (res.status === 401) return;
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const d = await res.json();
      err.classList.add('hidden');
      if (d && d.poll_interval_s) setPollInterval(d.poll_interval_s);
      render(d);
    } catch (e) {
      err.textContent = t('load_err');
      err.classList.remove('hidden');
    } finally {
      if (btn) setTimeout(() => btn.classList.remove('busy'), 300);
    }
  }

  async function ensureCsrf() {
    try {
      const r = await fetch('/api/auth/status', { credentials: 'same-origin', cache: 'no-store' });
      const d = await r.json();
      if (d && d.csrf_token) window.__kallubiCsrf = d.csrf_token;
    } catch (_) {}
  }

  async function switchMode(mode) {
    if (mode !== 'llm' && mode !== 'comfy') return;
    if (!window.confirm(t(mode === 'llm' ? 'confirm_llm' : 'confirm_comfy'))) return;
    const msg = $('b60-mode-msg');
    msg.textContent = t('switching');
    await ensureCsrf();
    try {
      const res = await api('/api/b60/mode', { method: 'POST', body: JSON.stringify({ mode }) });
      const d = await res.json().catch(() => ({}));
      if (res.ok && d.ok) msg.textContent = t('switched');
      else msg.textContent = t('switch_failed') + ': ' + (d.error === 'b60_mode_missing' ? t('mode_missing') : (d.detail || d.error || ('HTTP ' + res.status)));
    } catch (e) {
      msg.textContent = t('switch_failed');
    }
    load();
  }

  function init() {
    if (!$('panel-b60')) return;
    applyI18n();
    $('b60-refresh').addEventListener('click', load);
    $('b60-mode-llm').addEventListener('click', () => switchMode('llm'));
    $('b60-mode-comfy').addEventListener('click', () => switchMode('comfy'));
    const pd = $('b60-ports-details');
    if (pd) pd.addEventListener('toggle', () => {
      const s = pd.querySelector('summary span[data-b60-i18n]');
      if (s) { s.setAttribute('data-b60-i18n', pd.open ? 'ports_hide' : 'ports_show'); s.textContent = t(pd.open ? 'ports_hide' : 'ports_show'); }
    });
    new MutationObserver(() => { applyI18n(); if (last) render(last); })
      .observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
    const tryLoad = () => {
      const ov = $('auth-overlay');
      if (!ov || ov.classList.contains('hidden')) load();
    };
    setTimeout(tryLoad, 600);
    const ov = $('auth-overlay');
    if (ov) new MutationObserver(tryLoad).observe(ov, { attributes: true, attributeFilter: ['class'] });
    pollTick = tryLoad;
    setPollInterval(pollSec);
    window.addEventListener('kallubi:poll-interval', (ev) => {
      if (ev && ev.detail != null) setPollInterval(ev.detail);
    });
    window.KallubiB60 = Object.assign(window.KallubiB60 || {}, {
      setPollInterval,
      getPollInterval: () => pollSec,
      reload: load,
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
