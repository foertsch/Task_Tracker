/* ── Task filter ─────────────────────────────── */

function filterTaskCards(query) {
  var term = (query || '').trim().toLowerCase();
  var cards = document.querySelectorAll('#task-sections .task-card-wrapper');
  cards.forEach(function(card) {
    var text = (card.querySelector('.task-title') || card).textContent.toLowerCase();
    card.style.display = (!term || text.includes(term)) ? '' : 'none';
  });
}

// Re-apply the current filter after HTMX swaps in new task cards
function reapplyTaskFilter() {
  var input = document.getElementById('task-filter-input');
  if (input && input.value) {
    filterTaskCards(input.value);
  }
}

/* ── Settings ────────────────────────────────── */

var SIDEBAR_WIDTHS = { narrow: '300px', default: '380px', wide: '460px' };

/* ── Category management ─────────────────────── */

// Each palette entry has light and dark variants that switch automatically with the theme
var CATEGORY_PALETTES = [
  { name: 'blue',   light: '#d9e4f5', dark: '#1f3d5a' },
  { name: 'green',  light: '#d8f1e4', dark: '#1f5a3d' },
  { name: 'amber',  light: '#f6e3cf', dark: '#5a3b1e' },
  { name: 'purple', light: '#eadcf8', dark: '#433550' },
  { name: 'rose',   light: '#f5d8e4', dark: '#5a1e35' },
  { name: 'teal',   light: '#d0f0f0', dark: '#1a4545' },
  { name: 'slate',  light: '#e8e8f0', dark: '#2a2a3a' },
  { name: 'yellow', light: '#f8f2d0', dark: '#4a3c10' },
];

var CAT_CSS_VARS = {
  'Personal':      '--ann-personal',
  'Official':      '--ann-official',
  'Work':          '--ann-work',
  'Misc':          '--ann-misc',
  'Shopping list': '--ann-shopping'
};

var CAT_DEFAULT_PALETTES = {
  'Personal':      'blue',
  'Official':      'amber',
  'Work':          'green',
  'Misc':          'slate',
  'Shopping list': 'slate'
};

function isDarkMode() {
  return document.documentElement.getAttribute('data-theme') === 'dark';
}

function getCategoryPalettes() {
  try { return JSON.parse(localStorage.getItem('categoryPalettes') || '{}'); } catch(e) { return {}; }
}

function getCustomCategories() {
  try { return JSON.parse(localStorage.getItem('customCategories') || '[]'); } catch(e) { return []; }
}

function getPaletteByName(name) {
  return CATEGORY_PALETTES.find(function(p) { return p.name === name; }) || null;
}

function applyCategoryColors() {
  var dark = isDarkMode();
  var saved = getCategoryPalettes();

  Object.keys(CAT_CSS_VARS).forEach(function(name) {
    var palName = saved[name] || CAT_DEFAULT_PALETTES[name] || 'slate';
    var pal = getPaletteByName(palName);
    if (pal) {
      document.documentElement.style.setProperty(CAT_CSS_VARS[name], dark ? pal.dark : pal.light);
    }
  });

  var existing = document.getElementById('custom-category-styles');
  if (existing) existing.remove();
  var customs = getCustomCategories();
  if (customs.length) {
    var css = customs.map(function(c) {
      var pal = getPaletteByName(c.palette);
      var color = pal ? (dark ? pal.dark : pal.light) : (dark ? '#2a2a3a' : '#e8e8f0');
      var safe = c.name.replace(/\\/g, '\\\\').replace(/"/g, '\\"');
      return '.task-card-wrapper[data-annotation="' + safe + '"] { background-color: ' + color + ' !important; }';
    }).join('\n');
    var style = document.createElement('style');
    style.id = 'custom-category-styles';
    style.textContent = css;
    document.head.appendChild(style);
  }
}

function setCategoryPalette(categoryName, paletteName) {
  var saved = getCategoryPalettes();
  saved[categoryName] = paletteName;
  localStorage.setItem('categoryPalettes', JSON.stringify(saved));
  applyCategoryColors();
  renderCategorySettings();
}

function resetCategoryPalette(categoryName) {
  var saved = getCategoryPalettes();
  delete saved[categoryName];
  localStorage.setItem('categoryPalettes', JSON.stringify(saved));
  applyCategoryColors();
  renderCategorySettings();
}

function setCustomCategoryPalette(name, paletteName) {
  var customs = getCustomCategories();
  var cat = customs.find(function(c) { return c.name === name; });
  if (cat) {
    cat.palette = paletteName;
    localStorage.setItem('customCategories', JSON.stringify(customs));
    applyCategoryColors();
    renderCategorySettings();
  }
}

function addCustomCategory() {
  var nameInput = document.getElementById('new-category-name');
  if (!nameInput) return;
  var name = nameInput.value.trim();
  if (!name) return;

  var forbidden = Object.keys(CAT_CSS_VARS).concat(['Time Sensitive', 'Shopping list']);
  if (forbidden.some(function(f) { return f.toLowerCase() === name.toLowerCase(); })) {
    alert('A category with this name already exists.');
    return;
  }
  var customs = getCustomCategories();
  if (customs.some(function(c) { return c.name.toLowerCase() === name.toLowerCase(); })) {
    alert('A category with this name already exists.');
    return;
  }

  var activeBtn = document.querySelector('#new-category-swatches .cat-swatch.active');
  var paletteName = activeBtn ? activeBtn.getAttribute('data-palette') : 'blue';
  customs.push({ name: name, palette: paletteName });
  localStorage.setItem('customCategories', JSON.stringify(customs));
  nameInput.value = '';
  applyCategoryColors();
  renderCategorySettings();
  initAnnotationButtons();
}

function removeCustomCategory(name) {
  var customs = getCustomCategories().filter(function(c) { return c.name !== name; });
  localStorage.setItem('customCategories', JSON.stringify(customs));
  applyCategoryColors();
  renderCategorySettings();
  initAnnotationButtons();
}

function selectNewCatSwatch(btn) {
  var container = document.getElementById('new-category-swatches');
  if (!container) return;
  container.querySelectorAll('.cat-swatch').forEach(function(s) { s.classList.remove('active'); });
  btn.classList.add('active');
}

function _buildSwatches(currentPalette, onclickTpl) {
  var dark = isDarkMode();
  return CATEGORY_PALETTES.map(function(p) {
    var color = dark ? p.dark : p.light;
    var active = p.name === currentPalette ? ' active' : '';
    // onclickTpl contains PALETTE as a placeholder replaced with the palette name
    var onclick = onclickTpl.replace(/PALETTE/g, p.name);
    return '<button class="cat-swatch' + active + '" data-palette="' + p.name + '" ' +
      'style="background:' + color + '" onclick="' + onclick + '" title="' + p.name + '"></button>';
  }).join('');
}

function renderCategorySettings() {
  var colorsContainer = document.getElementById('category-colors-list');
  var customsContainer = document.getElementById('custom-categories-list');
  var addSwatches = document.getElementById('new-category-swatches');
  if (!colorsContainer) return;

  var saved = getCategoryPalettes();
  colorsContainer.innerHTML = Object.keys(CAT_CSS_VARS).map(function(name) {
    var currentPalette = saved[name] || CAT_DEFAULT_PALETTES[name];
    var isCustomized = !!saved[name];
    var safeName = name.replace(/'/g, "\\'");
    var resetBtn = isCustomized
      ? '<button class="category-reset-btn" onclick="resetCategoryPalette(\'' + safeName + '\')" title="Reset to default">↺</button>'
      : '';
    var swatches = _buildSwatches(currentPalette, 'setCategoryPalette(\'' + safeName + '\',\'PALETTE\')');
    return '<div class="category-color-row">' +
      '<div class="category-color-header"><span class="category-color-label">' + name + '</span>' + resetBtn + '</div>' +
      '<div class="cat-swatches">' + swatches + '</div>' +
      '</div>';
  }).join('');

  if (customsContainer) {
    var customs = getCustomCategories();
    customsContainer.innerHTML = customs.map(function(c) {
      var safe = c.name.replace(/'/g, "\\'");
      var currentPalette = c.palette || 'blue';
      var swatches = _buildSwatches(currentPalette, 'setCustomCategoryPalette(\'' + safe + '\',\'PALETTE\')');
      return '<div class="custom-category-item">' +
        '<div class="category-color-header"><span class="custom-category-name">' + c.name + '</span>' +
        '<button class="category-delete-btn" onclick="removeCustomCategory(\'' + safe + '\')" title="Remove">✕</button></div>' +
        '<div class="cat-swatches">' + swatches + '</div>' +
        '</div>';
    }).join('');
  }

  if (addSwatches) {
    addSwatches.innerHTML = _buildSwatches('blue', 'selectNewCatSwatch(this)');
    // Ensure first swatch is active if none selected
    if (!addSwatches.querySelector('.cat-swatch.active')) {
      var first = addSwatches.querySelector('.cat-swatch');
      if (first) first.classList.add('active');
    }
  }
}

function initAnnotationButtons() {
  var container = document.getElementById('annotation-btns');
  if (!container) return;
  container.querySelectorAll('[data-custom-category]').forEach(function(btn) { btn.remove(); });
  var tsBtn = Array.from(container.querySelectorAll('.btn')).find(function(b) {
    return b.textContent.trim() === 'Time Sensitive';
  });
  getCustomCategories().forEach(function(cat) {
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn';
    btn.setAttribute('data-custom-category', 'true');
    btn.textContent = cat.name;
    btn.onclick = function() { if (typeof selectAnnotation === 'function') selectAnnotation(btn, cat.name); };
    if (tsBtn) { container.insertBefore(btn, tsBtn); } else { container.appendChild(btn); }
  });
}

function toggleSettingsDrawer() {
  var drawer = document.getElementById('settings-drawer');
  var overlay = document.getElementById('settings-overlay');
  if (!drawer || !overlay) return;
  var opening = !drawer.classList.contains('open');
  drawer.classList.toggle('open', opening);
  overlay.classList.toggle('open', opening);
  if (opening) { syncSettingsUI(); renderCategorySettings(); }
}

function applyAccent(name) {
  document.documentElement.setAttribute('data-accent', name);
  localStorage.setItem('accent', name);
  syncSettingsUI();
}

function applyDensity(name) {
  document.documentElement.setAttribute('data-density', name);
  localStorage.setItem('density', name);
  syncSettingsUI();
}

function applySidebarWidth(name) {
  document.documentElement.style.setProperty('--sidebar-width', SIDEBAR_WIDTHS[name] || '380px');
  localStorage.setItem('sidebarWidth', name);
  syncSettingsUI();
}

function syncSettingsUI() {
  var accent = localStorage.getItem('accent') || 'purple';
  var density = localStorage.getItem('density') || 'default';
  var sidebar = localStorage.getItem('sidebarWidth') || 'default';

  document.querySelectorAll('.swatch[data-accent]').forEach(function(el) {
    el.classList.toggle('active', el.dataset.accent === accent);
  });
  document.querySelectorAll('[data-density]').forEach(function(el) {
    el.classList.toggle('active', el.dataset.density === density);
  });
  document.querySelectorAll('[data-sidebar]').forEach(function(el) {
    el.classList.toggle('active', el.dataset.sidebar === sidebar);
  });

  // 3/3/3 planner settings
  var pairs = [
    ['dp-focus-count',       'dailyPlanFocusCount',       1],
    ['dp-short-count',       'dailyPlanShortCount',       3],
    ['dp-maintenance-count', 'dailyPlanMaintenanceCount', 3],
    ['dp-rollover-hour',     'dailyPlanRolloverHour',     16]
  ];
  pairs.forEach(function(p) {
    var el = document.getElementById(p[0]);
    if (!el) return;
    var stored = parseInt(localStorage.getItem(p[1]), 10);
    el.value = isNaN(stored) ? p[2] : stored;
  });
}

function setDailyPlanCount(kind, value) {
  var key = kind === 'focus' ? 'dailyPlanFocusCount'
          : kind === 'short' ? 'dailyPlanShortCount'
          : 'dailyPlanMaintenanceCount';
  var n = parseInt(value, 10);
  if (isNaN(n) || n < 0) return;
  if (kind === 'focus' && n < 1) n = 1;
  if (n > 10) n = 10;
  localStorage.setItem(key, String(n));
}

function setDailyPlanRolloverHour(value) {
  var n = parseInt(value, 10);
  if (isNaN(n) || n < 0 || n > 23) return;
  localStorage.setItem('dailyPlanRolloverHour', String(n));
  // Refresh summary strip since target date may change
  var summary = document.getElementById('daily-plan-summary');
  if (summary && window.htmx) {
    window.htmx.ajax('GET', '/daily-plan/summary', {
      target: '#daily-plan-summary',
      swap: 'outerHTML'
    });
  }
}

function initSettings() {
  var accent = localStorage.getItem('accent') || 'purple';
  var density = localStorage.getItem('density') || 'default';
  var sw = localStorage.getItem('sidebarWidth') || 'default';
  document.documentElement.setAttribute('data-accent', accent);
  document.documentElement.setAttribute('data-density', density);
  document.documentElement.style.setProperty('--sidebar-width', SIDEBAR_WIDTHS[sw] || '380px');
  applyCategoryColors();
}

/* ── 3/3/3 daily plan drawer ─────────────────── */

function _dailyPlanDrawerQuery() {
  var f = parseInt(localStorage.getItem('dailyPlanFocusCount'), 10);
  var s = parseInt(localStorage.getItem('dailyPlanShortCount'), 10);
  var m = parseInt(localStorage.getItem('dailyPlanMaintenanceCount'), 10);
  var r = parseInt(localStorage.getItem('dailyPlanRolloverHour'), 10);
  var params = [];
  if (!isNaN(f) && f > 0) params.push('focus_count=' + f);
  if (!isNaN(s) && s >= 0) params.push('short_count=' + s);
  if (!isNaN(m) && m >= 0) params.push('maintenance_count=' + m);
  if (!isNaN(r) && r >= 0 && r <= 23) params.push('rollover_hour=' + r);
  return params.length ? '?' + params.join('&') : '';
}

function _openDailyPlanPanel(panel, loadAjax) {
  panel.hidden = false;
  requestAnimationFrame(function() { panel.classList.add('open'); });
  if (loadAjax && window.htmx) {
    window.htmx.ajax('GET', '/daily-plan/drawer' + _dailyPlanDrawerQuery(), {
      target: '#daily-plan-drawer-body',
      swap: 'innerHTML'
    });
  }
}

function toggleDailyPlanDrawer() {
  var panel = document.getElementById('daily-plan-panel');
  if (!panel) return;
  var opening = !panel.classList.contains('open');
  if (opening) {
    localStorage.setItem('dailyPlanPanelOpen', '1');
    _openDailyPlanPanel(panel, true);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  } else {
    localStorage.setItem('dailyPlanPanelOpen', '0');
    panel.classList.remove('open');
    setTimeout(function() {
      if (!panel.classList.contains('open')) panel.hidden = true;
    }, 400);
  }
}

// Restore open state on page load
document.addEventListener('DOMContentLoaded', function() {
  if (localStorage.getItem('dailyPlanPanelOpen') === '1') {
    var panel = document.getElementById('daily-plan-panel');
    if (panel) _openDailyPlanPanel(panel, true);
  }
});

/* ── 3/3/3 drag-and-drop ─────────────────────── */

function dpDragOver(e) {
  e.preventDefault();
  e.currentTarget.classList.add('dp-drag-over');
  e.dataTransfer.dropEffect = 'copy';
}

function dpDragLeave(e) {
  e.currentTarget.classList.remove('dp-drag-over');
}

function _dpEscape(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, function(c) {
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
  });
}

function _dpRenderChip(data, slotType, slotIndex) {
  var ann = _dpEscape(data.annotation || '');
  var parent = data.parent_task ? '<div class="dp-chip-parent">' + _dpEscape(data.parent_task) + '</div>' : '';
  return '<div class="dp-chip-card"' +
           ' data-task-id="' + _dpEscape(data.task_id || '') + '"' +
           ' data-subtask-id="' + _dpEscape(data.subtask_id || '') + '">' +
           '<button type="button" class="dp-chip-check" disabled title="Save first">☐</button>' +
           '<span class="dp-chip-stripe" data-annotation="' + ann + '"></span>' +
           '<div class="dp-chip-body">' + parent +
             '<div class="dp-chip-title">' + _dpEscape(data.label || '') + '</div>' +
           '</div>' +
           '<button type="button" class="dp-chip-clear"' +
                   ' onclick="dpClearSlot(this, \'' + slotType + '\', ' + slotIndex + ')"' +
                   ' title="Remove">✕</button>' +
         '</div>';
}

function dpDrop(e, slotType, slotIndex) {
  e.preventDefault();
  e.currentTarget.classList.remove('dp-drag-over');
  var raw = e.dataTransfer.getData('application/x-tt-task')
         || e.dataTransfer.getData('text/plain');
  if (!raw) return;
  var data;
  try { data = JSON.parse(raw); } catch (err) { return; }
  var slot = e.currentTarget.closest('.dp-slot');
  if (!slot) return;
  var prefix = slotType + '_' + slotIndex + '_';
  var form = document.getElementById('daily-plan-form');
  if (!form) return;
  var setHidden = function(name, value) {
    var inp = form.querySelector('input[name="' + name + '"]');
    if (inp) inp.value = value == null ? '' : String(value);
  };
  setHidden(prefix + 'text',       data.label || '');
  setHidden(prefix + 'task_id',    data.task_id || '');
  setHidden(prefix + 'subtask_id', data.subtask_id || '');

  // Instant visual feedback — replace dropzone contents with a preview chip
  e.currentTarget.innerHTML = _dpRenderChip(data, slotType, slotIndex);
  slot.classList.add('is-filled');

  dpAutoSave();
}

function dpClearSlot(btn, slotType, slotIndex) {
  var form = document.getElementById('daily-plan-form');
  if (!form) return;
  var prefix = slotType + '_' + slotIndex + '_';
  ['text', 'task_id', 'subtask_id', 'goal'].forEach(function(k) {
    var inp = form.querySelector('input[name="' + prefix + k + '"]');
    if (inp) inp.value = '';
  });
  dpAutoSave();
}

var _dpAutoSaveTimer = null;
function dpAutoSave() {
  if (_dpAutoSaveTimer) clearTimeout(_dpAutoSaveTimer);
  _dpAutoSaveTimer = setTimeout(function() {
    var form = document.getElementById('daily-plan-form');
    if (form && window.htmx) window.htmx.trigger(form, 'submit');
  }, 300);
}

// Reindex all slots to match current DOM order — rename hidden inputs and
// handler attrs so saved slot_type/slot_index match visible position.
function dpReindexSlots() {
  document.querySelectorAll('.dp-slot-container').forEach(function(container) {
    var type = container.getAttribute('data-slot-type');
    container.querySelectorAll('.dp-slot').forEach(function(slot, idx) {
      slot.setAttribute('data-slot-type', type);
      slot.setAttribute('data-slot-index', idx);
      slot.className = slot.className
        .replace(/dp-slot-(focus|short|maintenance)/, 'dp-slot-' + type);
      slot.querySelectorAll('input[name], [name]').forEach(function(inp) {
        var m = (inp.getAttribute('name') || '').match(/^(focus|short|maintenance)_\d+_(.+)$/);
        if (m) inp.setAttribute('name', type + '_' + idx + '_' + m[2]);
      });
      var dz = slot.querySelector('.dp-dropzone');
      if (dz) dz.setAttribute('ondrop', "dpDrop(event, '" + type + "', " + idx + ")");
      var clear = slot.querySelector('.dp-chip-clear');
      if (clear) clear.setAttribute('onclick', "dpClearSlot(this, '" + type + "', " + idx + ")");
    });
  });
}

window.initDailyPlanPanel = function() {
  var form = document.getElementById('daily-plan-form');
  if (!form) return;
  form.querySelectorAll('[data-dp-autosave]').forEach(function(inp) {
    if (inp._dpBound) return;
    inp._dpBound = true;
    inp.addEventListener('change', dpAutoSave);
    inp.addEventListener('blur', dpAutoSave);
  });
  // Slot↔slot drag via SortableJS. Focus is its own group (single slot,
  // different shape); short+maintenance share a group so items move between.
  if (window.Sortable) {
    document.querySelectorAll('.dp-slot-container').forEach(function(c) {
      if (c._dpSortable) return;
      var type = c.getAttribute('data-slot-type');
      var group = (type === 'focus') ? 'dp-focus' : 'dp-tasks';
      c._dpSortable = new Sortable(c, {
        group: group,
        animation: 150,
        handle: '.dp-chip-card',
        draggable: '.dp-slot',
        ghostClass: 'dp-slot-ghost',
        onEnd: function() {
          dpReindexSlots();
          dpAutoSave();
        }
      });
    });
  }
  // Autofocus the Focus goal input when the panel opens with an empty plan
  var firstGoal = form.querySelector('.dp-goal-input');
  if (firstGoal && !firstGoal.value && !form._dpFocused) {
    form._dpFocused = true;
    setTimeout(function() { firstGoal.focus(); }, 50);
  }
};

// Make task/subtask cards draggable as sources for the plan.
// Tasks: drag only from the ☰ handle to avoid conflict with clicks / text select.
// Subtasks: drag the whole row (no dedicated handle).
function _dpBindDragSource(dragEl, dataEl) {
  if (dragEl._dpDragBound) return;
  dragEl._dpDragBound = true;
  dragEl.setAttribute('draggable', 'true');
  dragEl.addEventListener('dragstart', function(ev) {
    var payload = {
      task_id: dataEl.getAttribute('data-task-id') || '',
      subtask_id: dataEl.getAttribute('data-subtask-id') || '',
      label: (dataEl.querySelector('.task-title, .subtask-title, .task-text') || {}).textContent || '',
      annotation: dataEl.getAttribute('data-annotation') || ''
    };
    if (payload.label) payload.label = payload.label.trim();
    var s = JSON.stringify(payload);
    ev.dataTransfer.setData('application/x-tt-task', s);
    ev.dataTransfer.setData('text/plain', s);
    ev.dataTransfer.effectAllowed = 'copy';
    dataEl.classList.add('dp-dragging');
  });
  dragEl.addEventListener('dragend', function() {
    dataEl.classList.remove('dp-dragging');
  });
}

function dpInitTaskDragSources(root) {
  root = root || document;
  // Tasks → handle only
  root.querySelectorAll('.task-card-wrapper[data-task-id]').forEach(function(card) {
    var handle = card.querySelector('.drag-handle');
    if (handle) _dpBindDragSource(handle, card);
  });
  // Subtasks → whole row
  root.querySelectorAll('.subtask-card[data-subtask-id]').forEach(function(row) {
    _dpBindDragSource(row, row);
  });
}
document.addEventListener('DOMContentLoaded', function() { dpInitTaskDragSources(document); });
document.body && document.body.addEventListener('htmx:afterSwap', function(ev) {
  dpInitTaskDragSources(ev.target || document);
  if (window.initDailyPlanPanel) window.initDailyPlanPanel();
});

/* ── Focus mode ──────────────────────────────── */

function toggleFocusMode() {
  var active = document.documentElement.getAttribute('data-focus') === 'true';
  document.documentElement.setAttribute('data-focus', active ? 'false' : 'true');
  var btn = document.getElementById('focus-mode-btn');
  if (btn) btn.classList.toggle('active', !active);
}

/* ── Keyboard shortcuts ──────────────────────── */

document.addEventListener('keydown', function(e) {
  if (e.metaKey || e.ctrlKey || e.altKey) return;

  var tag = (e.target.tagName || '').toLowerCase();
  var isTyping = tag === 'input' || tag === 'textarea' || tag === 'select' || e.target.isContentEditable;

  if (e.key === 'Escape') {
    var dpPanel = document.getElementById('daily-plan-panel');
    if (dpPanel && dpPanel.classList.contains('open')) { toggleDailyPlanDrawer(); return; }
    var drawer = document.getElementById('settings-drawer');
    if (drawer && drawer.classList.contains('open')) { toggleSettingsDrawer(); return; }
    if (document.documentElement.getAttribute('data-focus') === 'true') { toggleFocusMode(); return; }
    if (isTyping) { e.target.blur(); return; }
    return;
  }

  if (isTyping) return;

  if (e.key === 'n') {
    e.preventDefault();
    var taskInput = document.querySelector('input[name="task"]');
    if (taskInput) taskInput.focus();
  } else if (e.key === '/') {
    e.preventDefault();
    var filterInput = document.getElementById('task-filter-input');
    if (filterInput) filterInput.focus();
  } else if (e.key === 'f') {
    e.preventDefault();
    toggleFocusMode();
  } else if (e.key === '3') {
    e.preventDefault();
    toggleDailyPlanDrawer();
  }
});

/* ── Dark mode toggle ─────────────────────────── */

function initDarkMode() {
  const saved = localStorage.getItem('darkMode');
  const isDark = saved === null ? true : saved === 'true';
  document.documentElement.setAttribute('data-theme', isDark ? 'dark' : 'light');

  const checkbox = document.getElementById('dark-mode-toggle');
  if (checkbox) {
    checkbox.checked = isDark;
  }
}

function toggleDarkMode(checkbox) {
  const isDark = checkbox.checked;
  document.documentElement.setAttribute('data-theme', isDark ? 'dark' : 'light');
  localStorage.setItem('darkMode', isDark);
  applyCategoryColors();
}

/* ── Workout form behavior ─────────────────── */

function setWorkoutGroupEnabled(group, enabled) {
  if (!group) return;
  group.querySelectorAll('input, select, textarea').forEach(function(field) {
    field.disabled = !enabled;
  });
}

function syncWorkoutFormVisibility(root) {
  var scope = root || document;
  var typeSelect = scope.querySelector('#workout-type-select');
  var gymExerciseSelect = scope.querySelector('#gym-exercise-select');
  var homeFields = scope.querySelector('#home-workout-fields');
  var gymFields = scope.querySelector('#gym-workout-fields');
  var gymStrengthFields = scope.querySelector('#gym-strength-fields');
  var rowingFields = scope.querySelector('#rowing-fields');
  var durationFields = scope.querySelector('#duration-fields');

  if (!typeSelect || !homeFields || !durationFields) return;

  homeFields.style.display = 'none';
  if (gymFields) gymFields.style.display = 'none';
  if (gymStrengthFields) gymStrengthFields.style.display = 'none';
  if (rowingFields) rowingFields.style.display = 'none';
  durationFields.style.display = 'none';
  setWorkoutGroupEnabled(homeFields, false);
  setWorkoutGroupEnabled(gymFields, false);
  setWorkoutGroupEnabled(gymStrengthFields, false);
  setWorkoutGroupEnabled(rowingFields, false);
  setWorkoutGroupEnabled(durationFields, false);

  if (typeSelect.value === 'Home workout') {
    homeFields.style.display = 'block';
    setWorkoutGroupEnabled(homeFields, true);
    return;
  }

  if (typeSelect.value === 'Gym workout') {
    if (gymFields) gymFields.style.display = 'block';
    setWorkoutGroupEnabled(gymFields, true);
    if (gymExerciseSelect && gymExerciseSelect.value === 'Rowing') {
      if (rowingFields) {
        rowingFields.style.display = 'block';
        setWorkoutGroupEnabled(gymStrengthFields, false);
        setWorkoutGroupEnabled(rowingFields, true);
      }
    } else if (gymStrengthFields) {
      gymStrengthFields.style.display = 'block';
      setWorkoutGroupEnabled(gymStrengthFields, true);
      setWorkoutGroupEnabled(rowingFields, false);
    }
    return;
  }

  if (typeSelect.value === 'Basketball') {
    durationFields.style.display = 'block';
    setWorkoutGroupEnabled(durationFields, true);
  }
}

function initWorkoutFormBehavior(root) {
  var scope = root || document;
  var typeSelect = scope.querySelector('#workout-type-select');
  var gymExerciseSelect = scope.querySelector('#gym-exercise-select');
  if (!typeSelect || typeSelect.dataset.workoutInit === 'true') {
    syncWorkoutFormVisibility(scope);
    return;
  }

  typeSelect.addEventListener('change', function() {
    syncWorkoutFormVisibility(scope);
  });
  if (gymExerciseSelect) {
    gymExerciseSelect.addEventListener('change', function() {
      syncWorkoutFormVisibility(scope);
    });
  }
  typeSelect.dataset.workoutInit = 'true';
  if (gymExerciseSelect) {
    gymExerciseSelect.dataset.workoutInit = 'true';
  }
  syncWorkoutFormVisibility(scope);
}

/* ── Workout chart behavior ────────────────── */

var currentTaskChartRange = '2weeks';

function buildTaskChartUrl(range) {
  return '/analytics/task-history?range=' + range + '&t=' + Date.now();
}

function syncTaskChart(root) {
  var scope = root || document;
  var container = scope.querySelector('.chart-preview-container') || document.querySelector('.chart-preview-container');
  if (!container) return;

  container.querySelectorAll('[data-task-range]').forEach(function(button) {
    button.classList.toggle('active', button.getAttribute('data-task-range') === currentTaskChartRange);
  });

  var chart = container.querySelector('#task-chart');
  var thumbnail = container.querySelector('#task-chart-thumbnail-img');
  if (!chart || !thumbnail) return;

  var chartUrl = buildTaskChartUrl(currentTaskChartRange);
  chart.innerHTML = '<img src="' + chartUrl + '" alt="Task history" style="width:100%; border-radius:8px;">';
  thumbnail.src = chartUrl;
}

function initTaskChartControls(root) {
  var scope = root || document;
  var container = scope.querySelector('.chart-preview-container');
  if (!container) {
    if (!root) {
      syncTaskChart(document);
    }
    return;
  }

  container.querySelectorAll('[data-task-range]').forEach(function(button) {
    if (button.dataset.chartInit === 'true') return;
    button.addEventListener('click', function() {
      currentTaskChartRange = button.getAttribute('data-task-range') || '2weeks';
      syncTaskChart(container);
    });
    button.dataset.chartInit = 'true';
  });

  syncTaskChart(container);
}

var currentWorkoutChartRange = '2weeks';

function buildWorkoutChartUrl(range) {
  return '/analytics/workout-history?range=' + range + '&t=' + Date.now();
}

function syncWorkoutChart(root) {
  var scope = root || document;
  var panel = scope.querySelector('#workout-chart-panel') || document.querySelector('#workout-chart-panel');
  if (!panel) return;

  panel.querySelectorAll('[data-workout-range]').forEach(function(button) {
    button.classList.toggle('active', button.getAttribute('data-workout-range') === currentWorkoutChartRange);
  });

  var chart = panel.querySelector('#workout-chart');
  var thumbnail = panel.querySelector('#workout-chart-thumbnail-img');
  if (!chart || !thumbnail) return;

  var chartUrl = buildWorkoutChartUrl(currentWorkoutChartRange);
  chart.innerHTML = '<img src="' + chartUrl + '" alt="Workout history" style="width:100%; border-radius:8px;">';
  thumbnail.src = chartUrl;
}

function initWorkoutChartControls(root) {
  var scope = root || document;
  var panel = scope.querySelector('#workout-chart-panel');
  if (!panel) {
    if (!root) {
      syncWorkoutChart(document);
    }
    return;
  }

  panel.querySelectorAll('[data-workout-range]').forEach(function(button) {
    if (button.dataset.chartInit === 'true') return;
    button.addEventListener('click', function() {
      currentWorkoutChartRange = button.getAttribute('data-workout-range') || '2weeks';
      syncWorkoutChart(panel);
    });
    button.dataset.chartInit = 'true';
  });

  syncWorkoutChart(panel);
}

/* ── Sidebar layout sizing ──────────────────── */

function syncShortlistHeight() {
  var shortlistList = document.querySelector('.shortlist-list');
  if (!shortlistList) return;

  var baseHeight = 280;
  var calendarSection = document.getElementById('calendar-section');
  var chartContainer = document.querySelector('.chart-preview-container');

  if (!calendarSection || !chartContainer) {
    shortlistList.style.setProperty('--shortlist-max-height', baseHeight + 'px');
    return;
  }

  var calendarRect = calendarSection.getBoundingClientRect();
  var chartRect = chartContainer.getBoundingClientRect();
  var extraSpace = Math.floor(calendarRect.bottom - chartRect.bottom);
  var maxHeight = baseHeight + Math.max(0, extraSpace);

  shortlistList.style.setProperty('--shortlist-max-height', maxHeight + 'px');
}

/* ── SortableJS initialization ───────────────── */

function initSortable() {
  document.querySelectorAll('.sortable-list').forEach(function(el) {
    if (el._sortableInstance) return;
    el._sortableInstance = new Sortable(el, {
      handle: '.drag-handle',
      animation: 150,
      ghostClass: 'sortable-ghost',
      onEnd: function(evt) {
        const annotation = el.getAttribute('data-annotation');
        const items = [];
        el.querySelectorAll('.task-card-wrapper').forEach(function(card) {
          items.push(parseInt(card.getAttribute('data-id')));
        });
        // Send reorder to server
        fetch('/tasks/reorder', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({annotation: annotation, ids: items})
        });
      }
    });
  });
}

/* ── HTMX hooks ──────────────────────────────── */

var preservedTaskWindowScroll = null;

function isTaskSectionsTarget(target) {
  if (!target) return false;
  if (typeof target === 'string') {
    return target === '#task-sections';
  }
  return target.id === 'task-sections';
}

function preserveTaskWindowScrollFromElement(el) {
  if (!el) return;
  var taskWindow = el.closest('.task-columns-window');
  if (!taskWindow) return;

  var windows = Array.from(document.querySelectorAll('#task-sections .task-columns-window'));
  var index = windows.indexOf(taskWindow);
  if (index === -1) return;

  preservedTaskWindowScroll = {
    index: index,
    scrollTop: taskWindow.scrollTop
  };
}

function restorePreservedTaskWindowScroll() {
  if (preservedTaskWindowScroll === null) return false;

  var windows = document.querySelectorAll('#task-sections .task-columns-window');
  var taskWindow = windows[preservedTaskWindowScroll.index];
  if (!taskWindow) return false;

  taskWindow.scrollTop = preservedTaskWindowScroll.scrollTop;
  return true;
}

function maybePreserveTaskWindowScroll(el) {
  if (!el) return;
  preserveTaskWindowScrollFromElement(el);
}

document.addEventListener('click', function(evt) {
  maybePreserveTaskWindowScroll(evt.target.closest('[hx-target="#task-sections"]'));
});

document.addEventListener('submit', function(evt) {
  if (evt.target && evt.target.matches('[hx-target="#task-sections"]')) {
    maybePreserveTaskWindowScroll(evt.target);
  }
});

document.addEventListener('htmx:afterSwap', function(evt) {
  var target = evt && evt.detail ? evt.detail.target : null;
  if (preservedTaskWindowScroll !== null && isTaskSectionsTarget(target)) {
    restorePreservedTaskWindowScroll();
  }

  if (isTaskSectionsTarget(target)) {
    syncTaskChart(document);
  }
  initWorkoutFormBehavior(target);
  initTaskChartControls(target);
  initWorkoutChartControls(target);
  initSortable();
  syncShortlistHeight();
  reapplyTaskFilter();
});

document.addEventListener('htmx:afterSettle', function() {
  if (preservedTaskWindowScroll !== null) {
    restorePreservedTaskWindowScroll();
    preservedTaskWindowScroll = null;
  }

  initWorkoutFormBehavior();
  initTaskChartControls();
  initWorkoutChartControls();
  initSortable();
  syncShortlistHeight();
  reapplyTaskFilter();
});

/* ── Init on page load ───────────────────────── */

document.addEventListener('DOMContentLoaded', function() {
  initDarkMode();
  initSettings();
  syncSettingsUI();
  initAnnotationButtons();
  initWorkoutFormBehavior();
  initTaskChartControls();
  initWorkoutChartControls();
  initSortable();
  syncShortlistHeight();
});

window.addEventListener('resize', syncShortlistHeight);
