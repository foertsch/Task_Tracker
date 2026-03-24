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

  initSortable();
  syncShortlistHeight();
});

document.addEventListener('htmx:afterSettle', function() {
  if (preservedTaskWindowScroll !== null) {
    restorePreservedTaskWindowScroll();
    preservedTaskWindowScroll = null;
  }

  initSortable();
  syncShortlistHeight();
});

/* ── Init on page load ───────────────────────── */

document.addEventListener('DOMContentLoaded', function() {
  initDarkMode();
  initSortable();
  syncShortlistHeight();
});

window.addEventListener('resize', syncShortlistHeight);
