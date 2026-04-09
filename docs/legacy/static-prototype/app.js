const columns = Array.from(document.querySelectorAll('.column'));
let activeCard = null;
let placeholder = null;
let startColumn = null;
let pointerOffset = { x: 0, y: 0 };

const createPlaceholder = (height) => {
  const el = document.createElement('div');
  el.className = 'placeholder';
  el.style.height = `${height}px`;
  return el;
};

const getColumnFromPoint = (x, y) => {
  const element = document.elementFromPoint(x, y);
  return element?.closest('.column') ?? null;
};

const positionPlaceholder = (column, y) => {
  const children = Array.from(column.querySelectorAll('.card, .placeholder')).filter(
    (el) => el !== activeCard
  );

  if (children.length === 0) {
    column.appendChild(placeholder);
    return;
  }

  for (const child of children) {
    const rect = child.getBoundingClientRect();
    if (y < rect.top + rect.height / 2) {
      column.insertBefore(placeholder, child);
      return;
    }
  }

  column.appendChild(placeholder);
};

const handlePointerMove = (event) => {
  if (!activeCard) return;
  event.preventDefault();

  const { clientX, clientY } = event;
  const column = getColumnFromPoint(clientX, clientY) ?? startColumn;

  if (!column.contains(placeholder)) {
    column.appendChild(placeholder);
  }

  positionPlaceholder(column, clientY);

  activeCard.style.position = 'fixed';
  activeCard.style.left = `${clientX - pointerOffset.x}px`;
  activeCard.style.top = `${clientY - pointerOffset.y}px`;
  activeCard.style.width = `${placeholder.getBoundingClientRect().width}px`;
};

const cleanupDrag = () => {
  document.removeEventListener('pointermove', handlePointerMove);
  document.removeEventListener('pointerup', handlePointerUp);
  document.removeEventListener('pointercancel', handlePointerUp);

  if (!activeCard) return;

  activeCard.classList.remove('dragging');
  activeCard.style.position = '';
  activeCard.style.left = '';
  activeCard.style.top = '';
  activeCard.style.width = '';

  placeholder?.replaceWith(activeCard);

  activeCard = null;
  placeholder = null;
  startColumn = null;
};

const handlePointerUp = () => {
  cleanupDrag();
};

const handlePointerDown = (event) => {
  const handle = event.target.closest('.drag-handle');
  if (!handle) return;

  const card = handle.closest('.card');
  if (!card) return;

  event.preventDefault();

  activeCard = card;
  startColumn = card.closest('.column');
  const rect = card.getBoundingClientRect();
  pointerOffset = { x: event.clientX - rect.left, y: event.clientY - rect.top };

  placeholder = createPlaceholder(rect.height);
  card.classList.add('dragging');
  card.after(placeholder);

  document.addEventListener('pointermove', handlePointerMove);
  document.addEventListener('pointerup', handlePointerUp);
  document.addEventListener('pointercancel', handlePointerUp);
};

columns.forEach((column) => {
  column.addEventListener('pointerdown', handlePointerDown);
});
