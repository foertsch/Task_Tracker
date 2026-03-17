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
});

document.addEventListener('htmx:afterSettle', function() {
  if (preservedTaskWindowScroll !== null) {
    restorePreservedTaskWindowScroll();
    preservedTaskWindowScroll = null;
  }

  initSortable();
});

/* ── Inactivity auto-shutdown ────────────────── */

var lastActivity = Date.now();
document.addEventListener('click', function() { lastActivity = Date.now(); });
document.addEventListener('keydown', function() { lastActivity = Date.now(); });
document.addEventListener('mousemove', function() { lastActivity = Date.now(); });

setInterval(function() {
  var elapsed = Date.now() - lastActivity;
  if (elapsed > 30 * 60 * 1000) {
    fetch('/shutdown', { method: 'POST' }).then(function() {
      window.close();
    });
  }
}, 10000);

/* ── Init on page load ───────────────────────── */

document.addEventListener('DOMContentLoaded', function() {
  initDarkMode();
  initSortable();
});
