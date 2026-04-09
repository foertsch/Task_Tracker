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
