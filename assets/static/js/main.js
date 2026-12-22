/* ===========================================================
   PokeDatabase — Site Interactions
   Loaded on every page via base.html. Hero-specific effects
   check that their elements exist before running, so this is
   safe on pages that don't have a .hero section.
   All effects respect prefers-reduced-motion.
   =========================================================== */

document.addEventListener('DOMContentLoaded', () => {
  hexChart(); 
  initLazyMovePanels();
  initCompetitiveDropdown();
  initCompetitiveNavigation();
  initPokemonPickers();
  initNavSearch();
  initFloodHero();

  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduceMotion) return;

  initCardEntrance();
  
});

/* Navbar search. Below 992px the input is collapsed to just the icon button (CSS hides it until the form has
   .search-open): the button opens and focuses it; with text typed it submits; empty, it collapses again.
   On desktop the input is always visible, so the button simply submits (or focuses an empty input). */
function initNavSearch() {
  const form = document.querySelector('.search-form-nav');
  const toggle = document.getElementById('searchToggle');
  const input = form && form.querySelector('.search-input-nav');
  if (!form || !toggle || !input) return;

  const collapsible = window.matchMedia('(max-width: 991.98px)');
  const setOpen = (open) => {
    form.classList.toggle('search-open', open);
    toggle.setAttribute('aria-expanded', String(open));
  };
  setOpen(false);

  toggle.addEventListener('click', () => {
    if (input.value.trim()) {
      form.submit();
    } else if (collapsible.matches && form.classList.contains('search-open')) {
      setOpen(false);
    } else {
      setOpen(true);
      input.focus();
    }
  });
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && collapsible.matches) {
      setOpen(false);
      toggle.focus();
    }
  });
}

function initCompetitiveDropdown() {
  const dropdown = document.querySelector('.nav-dropdown');
  if (!dropdown) return;

  const toggle = dropdown.querySelector('button.competitive');
  const setOpen = (open) => {
    dropdown.classList.toggle('is-open', open);
    toggle.setAttribute('aria-expanded', String(open));
  };

  dropdown.addEventListener('pointerenter', (event) => {
    if (event.pointerType === 'mouse') {
      dropdown.classList.remove('is-dismissed');
      setOpen(true);
    }
  });
  dropdown.addEventListener('pointerleave', (event) => {
    if (event.pointerType === 'mouse' && !dropdown.contains(event.relatedTarget)) {
      setOpen(false);
    }
  });
  dropdown.addEventListener('focusin', () => {
    dropdown.classList.remove('is-dismissed');
    setOpen(true);
  });
  dropdown.addEventListener('focusout', (event) => {
    if (!dropdown.contains(event.relatedTarget)) setOpen(false);
  });
  // A tap focuses the button (opening the menu) before the click fires, so remember the state from pointerdown;
  // tapping an already-open menu closes it. Mouse clicks never close it (hover already opened it).
  let wasOpen = false;
  toggle.addEventListener('pointerdown', () => { wasOpen = dropdown.classList.contains('is-open'); });
  toggle.addEventListener('click', (event) => {
    const close = wasOpen && event.pointerType !== 'mouse';
    wasOpen = false;
    dropdown.classList.toggle('is-dismissed', close);
    setOpen(!close);
  });
  dropdown.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && dropdown.classList.contains('is-open')) {
      toggle.focus();
      dropdown.classList.add('is-dismissed');
      setOpen(false);
    }
  });
  document.addEventListener('click', (event) => {
    if (!dropdown.contains(event.target)) setOpen(false);
  });
}

/* Pokémon pickers (Compare / Team builder): a native <select> can't show images in its options, so each
   select[data-pokemon-picker] is enhanced with a searchable list. The select stays as the form control
   (it still submits and works without JS). */
function initPokemonPickers() {
  document.querySelectorAll('select[data-pokemon-picker]').forEach((select) => {
    const options = [...select.options].map((o) => ({
      text: o.textContent.trim(),
      image: o.dataset.image || '',
    }));
    const label = select.labels[0];
    if (label && !label.id) label.id = `${select.id}-label`;
    const wrap = document.createElement('div');
    const button = document.createElement('button');
    const popup = document.createElement('div');
    const search = document.createElement('input');
    const list = document.createElement('ul');
    const status = document.createElement('p');
    let activeRows = [];
    let active = -1;
    let rows = [];

    wrap.className = 'picker';
    button.type = 'button';
    button.className = 'picker-button';
    button.setAttribute('aria-haspopup', 'listbox');
    button.setAttribute('aria-expanded', 'false');
    button.setAttribute('aria-controls', `${select.id}-popup`);
    if (label) button.setAttribute('aria-labelledby', label.id);

    popup.id = `${select.id}-popup`;
    popup.className = 'picker-popup';
    popup.hidden = true;
    search.type = 'search';
    search.className = 'picker-search';
    search.placeholder = 'Type a Pokémon name...';
    search.autocomplete = 'off';
    search.setAttribute('role', 'combobox');
    search.setAttribute('aria-label', 'Search Pokémon by name');
    search.setAttribute('aria-autocomplete', 'list');
    search.setAttribute('aria-haspopup', 'listbox');
    search.setAttribute('aria-expanded', 'false');
    search.setAttribute('aria-controls', `${select.id}-list`);
    list.id = `${select.id}-list`;
    list.className = 'picker-list';
    list.setAttribute('role', 'listbox');
    status.className = 'picker-no-results';
    status.setAttribute('role', 'status');
    status.hidden = true;
    select.classList.add('picker-native');
    select.tabIndex = -1;
    select.setAttribute('aria-hidden', 'true');
    select.after(wrap);
    popup.append(search, list, status);
    wrap.append(select, button, popup);

    const content = (o, classes) => {
      const frag = document.createDocumentFragment();
      if (o.image) {
        const img = new Image(36, 36);
        img.alt = '';
        img.loading = 'lazy';
        img.src = o.image;
        frag.append(img);
      }
      const text = document.createElement('span');
      text.textContent = o.text;
      if (classes) text.className = classes;
      frag.append(text);
      return frag;
    };
    const showSelected = () => {
      const o = options[select.selectedIndex];
      button.replaceChildren(content(o, select.value ? '' : 'picker-placeholder'));
    };
    const setActive = (i) => {
      if (!activeRows.length) return;
      active = Math.max(0, Math.min(activeRows.length - 1, i));
      rows.forEach((row) => row.classList.toggle('is-active', row === activeRows[active]));
      search.setAttribute('aria-activedescendant', activeRows[active].id);
      activeRows[active].scrollIntoView({ block: 'nearest' });
    };
    const filterOptions = () => {
      const query = search.value.trim().toLocaleLowerCase();
      activeRows = [];
      rows.forEach((row) => {
        const option = options[Number(row.dataset.index)];
        const name = option.text.replace(/^#\d+\s*/, '').toLocaleLowerCase();
        const matches = !query || name.includes(query);
        row.hidden = !matches;
        if (matches) activeRows.push(row);
      });
      status.hidden = activeRows.length > 0;
      status.textContent = activeRows.length ? '' : `No Pokémon found for "${search.value}".`;
      search.removeAttribute('aria-activedescendant');
      active = -1;
      const selectedRow = activeRows.findIndex(
        (row) => Number(row.dataset.index) === select.selectedIndex,
      );
      if (activeRows.length) setActive(selectedRow >= 0 ? selectedRow : 0);
    };
    const buildRows = () => {
      if (!rows.length) {
        options.forEach((o, i) => {
          const li = document.createElement('li');
          li.id = `${select.id}-opt-${i}`;
          li.setAttribute('role', 'option');
          li.setAttribute('aria-selected', String(i === select.selectedIndex));
          li.dataset.index = i;
          li.append(content(o));
          list.append(li);
          rows.push(li);
        });
      }
    };
    const positionPopup = () => {
      const rect = button.getBoundingClientRect();
      const gap = 4;
      const edge = 8;
      const below = Math.max(0, window.innerHeight - rect.bottom - gap - edge);
      const above = Math.max(0, rect.top - gap - edge);
      const placeAbove = below < 280 && above > below;
      const available = placeAbove ? above : below;
      const height = Math.min(384, available);
      const width = Math.min(rect.width, window.innerWidth - edge * 2);

      popup.style.left = `${Math.max(edge, Math.min(rect.left, window.innerWidth - width - edge))}px`;
      popup.style.top = `${placeAbove ? rect.top - gap - height : rect.bottom + gap}px`;
      popup.style.width = `${width}px`;
      popup.style.maxHeight = `${height}px`;
    };
    const open = (query = '') => {
      buildRows();
      popup.hidden = false;
      document.body.append(popup);
      positionPopup();
      button.setAttribute('aria-expanded', 'true');
      search.setAttribute('aria-expanded', 'true');
      search.value = query;
      filterOptions();
      search.focus();
    };
    const close = () => {
      popup.hidden = true;
      wrap.append(popup);
      button.setAttribute('aria-expanded', 'false');
      search.setAttribute('aria-expanded', 'false');
      search.removeAttribute('aria-activedescendant');
    };
    const choose = (i) => {
      if (i < 0 || i >= options.length) return;
      select.selectedIndex = i;
      select.dispatchEvent(new Event('change', { bubbles: true }));
      rows.forEach((row, n) => row.setAttribute('aria-selected', String(n === i)));
      showSelected();
      close();
    };

    showSelected();
    select.addEventListener('focus', () => button.focus()); // label clicks and required-field errors land here
    button.addEventListener('click', () => (popup.hidden ? open() : close()));
    search.addEventListener('input', filterOptions);
    list.addEventListener('mousedown', (e) => e.preventDefault()); // keep focus on the search field
    list.addEventListener('click', (e) => {
      const row = e.target.closest('li');
      if (row && !row.hidden) choose(Number(row.dataset.index));
    });
    button.addEventListener('keydown', (e) => {
      if (e.key.length === 1 && e.key !== ' ' && !e.ctrlKey && !e.metaKey && !e.altKey) {
        e.preventDefault();
        open(e.key);
      }
    });
    search.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        setActive(active + (e.key === 'ArrowDown' ? 1 : -1));
      } else if (e.key === 'Home' || e.key === 'End') {
        e.preventDefault();
        setActive(e.key === 'Home' ? 0 : activeRows.length - 1);
      } else if (e.key === 'Enter') {
        e.preventDefault();
        if (active >= 0) choose(Number(activeRows[active].dataset.index));
      } else if (e.key === 'Escape') {
        e.preventDefault();
        close();
        button.focus();
      } else if (e.key === 'Tab') {
        close();
      }
    });
    document.addEventListener('click', (e) => {
      if (!wrap.contains(e.target) && !popup.contains(e.target)) close();
    });
    window.addEventListener('resize', () => {
      if (!popup.hidden) positionPopup();
    });
    window.addEventListener('scroll', () => {
      if (!popup.hidden) positionPopup();
    }, true);
  });
}

/* -----------------------------------------------------------
   Home hero: one full-width slide per Pokémon, flooded with its type colour. The next slide is uncovered
   by wiping the current one away while its layers drift at different speeds (data-shift). Reduced motion
   swaps instantly. Without JS the first slide shows and the controls stay hidden.
----------------------------------------------------------- */
function initFloodHero() {
  const hero = document.querySelector('.flood');
  const slides = hero ? [...hero.querySelectorAll('.flood-slide')] : [];
  if (!slides.length) return;

  // Size each giant name to fill the width (the CSS fallback only estimates it from the letter count).
  const fitWords = () => {
    slides.forEach((slide) => {
      const word = slide.querySelector('.flood-word span');
      word.style.fontSize = '100px';
      word.style.fontSize = `${Math.min((hero.clientWidth * 93) / word.offsetWidth, hero.clientHeight * 0.58)}px`;
    });
  };
  fitWords();
  document.fonts.ready.then(fitWords);
  window.addEventListener('resize', fitWords);

  const controls = hero.querySelector('.flood-controls');
  if (!controls) return;
  controls.hidden = false;

  const dots = [...controls.querySelectorAll('.flood-dot')];
  const status = hero.querySelector('.flood-status');
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const layers = (slide) => [...slide.querySelectorAll('.flood-layer')];
  const DURATION = 970;
  // Share of the old slide covered over time: a slow start, a rush through the middle, a soft landing.
  const TIMES = [0, 0.134, 0.278, 0.412, 0.546, 0.583, 0.62, 0.69, 0.79, 0.93, 1];
  const COVER = [0, 0.012, 0.047, 0.105, 0.246, 0.55, 0.825, 0.9, 0.94, 0.975, 1];
  let current = 0;
  let busy = false;

  const coverAt = (t) => {
    let i = 1;
    while (i < TIMES.length - 1 && TIMES[i] < t) i += 1;
    const k = (t - TIMES[i - 1]) / (TIMES[i] - TIMES[i - 1]);
    return COVER[i - 1] + (COVER[i] - COVER[i - 1]) * k * k * (3 - 2 * k);
  };

  const show = (index, direction) => {
    const next = (index + slides.length) % slides.length;
    if (busy || next === current) return;
    const from = slides[current];
    const to = slides[next];
    const moveFocus = from.contains(document.activeElement);

    current = next;
    from.classList.remove('is-active');
    to.classList.add('is-active');
    dots.forEach((dot, i) => dot.setAttribute('aria-current', String(i === next)));
    status.textContent = `Showing ${to.dataset.name}`;
    if (moveFocus) to.querySelector('.flood-open').focus({ preventScroll: true });
    if (reduceMotion.matches) return;

    busy = true;
    hero.classList.add('is-busy');
    from.classList.add('is-leaving');
    const start = performance.now();
    const step = (now) => {
      const t = Math.min(Math.max((now - start) / DURATION, 0), 1);
      const covered = coverAt(t) * 100;
      const settle = Math.min(Math.max((t - 0.5) / 0.42, 0), 1);
      const remaining = (1 - settle) ** 2;

      from.style.clipPath = direction > 0 ? `inset(0 ${covered}% 0 0)` : `inset(0 0 0 ${covered}%)`;
      layers(from).forEach((layer) => { layer.style.transform = `translateX(${-direction * covered * 0.14}%)`; });
      layers(to).forEach((layer) => {
        layer.style.transform = `translateX(${direction * remaining * layer.dataset.shift * 100}%)`;
      });

      if (t < 1) {
        requestAnimationFrame(step);
        return;
      }
      from.classList.remove('is-leaving');
      from.style.clipPath = '';
      [...layers(from), ...layers(to)].forEach((layer) => { layer.style.transform = ''; });
      hero.classList.remove('is-busy');
      busy = false;
    };
    requestAnimationFrame(step);
  };

  controls.querySelector('.flood-prev').addEventListener('click', () => show(current - 1, -1));
  controls.querySelector('.flood-next').addEventListener('click', () => show(current + 1, 1));
  dots.forEach((dot, i) => dot.addEventListener('click', () => show(i, i > current ? 1 : -1)));

  hero.addEventListener('keydown', (event) => {
    if (event.target.matches('input')) return;
    if (event.key === 'ArrowRight') show(current + 1, 1);
    if (event.key === 'ArrowLeft') show(current - 1, -1);
  });

  let swipeStart = null;
  hero.addEventListener('pointerdown', (event) => {
    swipeStart = event.pointerType === 'touch' && !event.target.matches('input') ? event.clientX : null;
  });
  hero.addEventListener('pointerup', (event) => {
    if (swipeStart === null) return;
    const distance = event.clientX - swipeStart;
    swipeStart = null;
    if (Math.abs(distance) > 50) show(current + (distance < 0 ? 1 : -1), distance < 0 ? 1 : -1);
  });
}

/* -----------------------------------------------------------
   5. Card entrance — Featured Pokémon cards fade/slide up in a
      staggered wave as the grid scrolls into view.   
----------------------------------------------------------- */
function initCardEntrance() {
  const cards = document.querySelectorAll('.poke-card');
  if (!cards.length) return;

  cards.forEach((card) => {
    card.style.opacity = '0';
    card.style.transform = 'translateY(24px)';
    card.style.transition = 'opacity 500ms ease, transform 500ms ease';
  });

  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      const card = entry.target;
      const index = Array.from(cards).indexOf(card);
      card.style.transitionDelay = `${(index % 4) * 80}ms`;
      card.style.opacity = '1';
      card.style.transform = 'translateY(0)';
      observer.unobserve(card);
    });
  }, { threshold: 0.15 });

  cards.forEach((card) => observer.observe(card));
}

/* -----------------------------------------------------------
   6. Stat Graph - Renders a 6-axis hexagonal stat chart (HP/Atk/Def/SpA/SpD/Spe) as inline SVG
----------------------------------------------------------- */

function hexChart() {
  "use strict";

  // ---- tunables ----
  const RINGS = 4;
  const STAT_MAX = 255;   // shared ceiling so chart size is comparable across pokemon
  const SIZE = 260;
  const CENTER = SIZE / 2;
  const RADIUS = SIZE * 0.36;
  const STAT_LABELS = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"];

  const TYPE_COLORS = {
    fire: "#ee8130", water: "#6390f0", grass: "#7ac74c",
    electric: "#f7d02c", normal: "#a8a77a", psychic: "#f95587",
    ice: "#96d9d6", fighting: "#c22e28", poison: "#a33ea1",
    ground: "#e2bf65", flying: "#a98ff3", bug: "#a6b91a",
    rock: "#b6a136", ghost: "#735797", dragon: "#6f35fc",
    dark: "#705746", steel: "#b7b7ce", fairy: "#d685ad",
  };

  function pointFor(index, valueFraction) {
    const angle = (Math.PI / 3) * index - Math.PI / 2; // 60° steps, start at top
    const r = RADIUS * valueFraction;
    return [CENTER + r * Math.cos(angle), CENTER + r * Math.sin(angle)];
  }

  function polyStr(fractions) {
    return fractions
      .map((f, i) => pointFor(i, f))
      .map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`)
      .join(" ");
  }

  /**
   * Build the chart's inner SVG markup.
   * @param {{hp:number, atk:number, def:number, spa:number, spd:number, spe:number}} stats
   * @param {string} color - hex or CSS color for the data polygon
   * @returns {string} SVG markup (no outer <svg> wrapper — caller supplies that)
   */
  function buildHexChart(stats, color) {
    const values = [stats.hp, stats.atk, stats.def, stats.spa, stats.spd, stats.spe];

    let grid = "";
    for (let r = 1; r <= RINGS; r++) {
      const frac = r / RINGS;
      grid += `<polygon points="${polyStr(Array(6).fill(frac))}"
        fill="none" stroke="var(--hex-grid)" stroke-width="1"
        opacity="${r === RINGS ? 0.9 : 0.45}"/>`;
    }

    let axes = "";
    for (let i = 0; i < 6; i++) {
      const [x, y] = pointFor(i, 1);
      axes += `<line x1="${CENTER}" y1="${CENTER}" x2="${x}" y2="${y}"
        stroke="var(--hex-grid)" stroke-width="1" opacity="0.45"/>`;
    }

    const dataPoints = values.map((v, i) => pointFor(i, Math.min(v / STAT_MAX, 1)));
    const dataPoly = `<polygon points="${dataPoints
      .map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`)
      .join(" ")}" fill="${color}" fill-opacity="0.28"
      stroke="${color}" stroke-width="2.5" stroke-linejoin="round"/>`;

    let dots = "";
    let labels = "";
    values.forEach((v, i) => {
      const [x, y] = dataPoints[i];
      dots += `<circle cx="${x}" cy="${y}" r="3.2" fill="${color}"/>`;

      const [lx, ly] = pointFor(i, 1.24);
      labels += `
        <text x="${lx}" y="${ly - 4}" text-anchor="middle"
          font-size="10.5" font-weight="700" fill="var(--hex-muted)"
          letter-spacing="0.04em">${STAT_LABELS[i]}</text>
        <text x="${lx}" y="${ly + 9}" text-anchor="middle"
          font-size="11" font-weight="700" fill="var(--hex-text)">${v}</text>`;
    });

    return `${grid}${axes}${dataPoly}${dots}${labels}`;
  }

  /**
   * Render a chart into a container element.
   * @param {HTMLElement} container
   * @param {object} stats
   * @param {string} type - pokemon type, used to pick a color from TYPE_COLORS
   */
  function renderHexChart(container, stats, type) {
    const color = TYPE_COLORS[(type || "").toLowerCase()] || "#a8a77a";
    const total = Object.values(stats).reduce((a, b) => a + b, 0);

    container.innerHTML = `
      <svg class="hex-chart" viewBox="0 0 ${SIZE} ${SIZE}">
        ${buildHexChart(stats, color)}
      </svg>
      <div class="hex-chart-total">Base stat total: <b>${total}</b></div>
    `;
  }

  /**
   * Auto-init: finds every element with [data-hex-chart] and renders it,
   * reading stats from data-stats (JSON) and type from data-type.
   * Markup example:
   *   <div data-hex-chart data-type="fire"
   *        data-stats='{"hp":78,"atk":84,"def":78,"spa":109,"spd":85,"spe":100}'></div>
   */
  function initAll(root) {
  (root || document).querySelectorAll("[data-hex-chart]").forEach((el) => {
    try {
      const dataEl = document.getElementById(el.dataset.statsId);
      const raw = JSON.parse(dataEl.textContent);
      const stats = {
        hp: raw.HP, atk: raw.Attack, def: raw.Defense,
        spa: raw["Special Attack"], spd: raw["Special Defense"], spe: raw.Speed,
      };
      renderHexChart(el, stats, el.dataset.type);
    } catch (err) {
      console.error("hex-chart: invalid stats data on", el, err);
    }
  });
  }

  initAll();

  // Expose for manual use (e.g. re-render after an AJAX search result swap)
  window.HexChart = { renderHexChart, buildHexChart, initAll };
}


/* -----------------------------------------------------------
   Lazy move tables — the Moves tab only renders the visible game;
   the other games' tables are fetched when their tab is first shown.
   (Runs regardless of reduced-motion: it is functional, not decorative.)
   ----------------------------------------------------------- */
function initLazyMovePanels() {
  const loadPane = async (pane) => {
    const src = pane.dataset.src;
    if (!src || pane.dataset.loading) return;
    pane.dataset.loading = '1';
    try {
      const response = await fetch(src, { headers: { 'X-Requested-With': 'fetch' } });
      if (!response.ok) throw new Error(response.status);
      pane.innerHTML = await response.text();
      delete pane.dataset.src;
    } catch (err) {
      pane.innerHTML = '<p class="detail-empty">Couldn\u2019t load these moves. Switch tabs and back to try again.</p>';
    } finally {
      delete pane.dataset.loading;
    }
  };

  document.addEventListener('shown.bs.tab', (event) => {
    const target = event.target.getAttribute('data-bs-target');
    const pane = target && document.querySelector(target);
    if (!pane) return;
    // The shown pane is either a game pane, or a generation pane whose active game may still be unloaded.
    pane.querySelectorAll('.moves-lazy[data-src]').forEach((el) => {
      // Active AND on screen: every generation has an "active" first game, but only the shown generation's is visible.
      if (el.closest('.tab-pane').classList.contains('active') && el.offsetParent !== null) loadPane(el);
    });
  });
}

/* -----------------------------------------------------------
   Competitive rankings — update same-page filters, sorting,
   and pagination without a full document navigation.
----------------------------------------------------------- */
function initCompetitiveNavigation() {
  let activeRequest = null;

  const navigate = async (url, addHistoryEntry = true) => {
    if (activeRequest) activeRequest.abort();
    const controller = new AbortController();
    activeRequest = controller;
    const currentPage = document.querySelector('[data-async-page="competitive"]');
    const status = document.querySelector('[data-navigation-status]');
    if (!currentPage) return;

    currentPage.setAttribute('aria-busy', 'true');
    if (status) status.textContent = 'Updating rankings…';

    try {
      const response = await fetch(url, {
        headers: { 'X-Requested-With': 'fetch' },
        signal: controller.signal,
      });
      if (!response.ok) throw new Error(`Rankings request failed (${response.status})`);
      const html = await response.text();
      const documentFromResponse = new DOMParser().parseFromString(html, 'text/html');
      const nextPage = documentFromResponse.querySelector('[data-async-page="competitive"]');
      if (!nextPage) throw new Error('Rankings content was missing from the response');

      if (activeRequest !== controller) return;
      currentPage.replaceWith(nextPage);
      if (status) status.textContent = 'Rankings updated.';
      if (addHistoryEntry) {
        window.history.pushState({}, '', url);
      }
    } catch (error) {
      if (error.name === 'AbortError' || activeRequest !== controller) return;
      console.error('Could not update competitive rankings:', error);
      if (status) status.textContent = 'Rankings could not update in place. Loading the selected view instead.';
      window.location.assign(url);
    } finally {
      if (activeRequest === controller) {
        activeRequest = null;
        const page = document.querySelector('[data-async-page="competitive"]');
        if (page) page.removeAttribute('aria-busy');
      }
    }
  };

  document.addEventListener('click', (event) => {
    const link = event.target.closest('[data-async-page="competitive"] a');
    if (!link || event.defaultPrevented || event.button !== 0 ||
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

    const url = new URL(link.href, window.location.href);
    if (url.origin !== window.location.origin || url.pathname !== window.location.pathname) return;
    event.preventDefault();
    navigate(url);
  });

  document.addEventListener('submit', (event) => {
    const form = event.target.closest('[data-async-page="competitive"] .filters-rank');
    if (!form) return;
    event.preventDefault();

    const url = new URL(form.action, window.location.href);
    url.search = new URLSearchParams(new FormData(form)).toString();
    navigate(url);
  });

  window.addEventListener('popstate', () => {
    if (document.querySelector('[data-async-page="competitive"]')) {
      navigate(new URL(window.location.href), false);
    }
  });
}
