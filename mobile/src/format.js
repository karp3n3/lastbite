const pad = (n) => String(n).padStart(2, '0');

export function money(n) {
  return `${String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ' ')} ₸`;
}

function dayLabel(d) {
  const today = new Date();
  const tomorrow = new Date();
  tomorrow.setDate(today.getDate() + 1);
  const same = (a, b) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
  if (same(d, today)) return 'Сегодня';
  if (same(d, tomorrow)) return 'Завтра';
  return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}`;
}

export function time(d) {
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function pickupWindow(startIso, endIso) {
  const s = new Date(startIso);
  const e = new Date(endIso);
  return `${dayLabel(s)}, ${time(s)}–${time(e)}`;
}

export const STATUS = {
  active: { label: 'Активна', tone: 'primary' },
  picked_up: { label: 'Получена', tone: 'muted' },
  cancelled: { label: 'Отменена', tone: 'danger' },
  expired: { label: 'Время вышло', tone: 'muted' },
};

export const VENUE_STATUS = {
  pending: { label: 'На модерации', tone: 'accent' },
  approved: { label: 'Опубликовано', tone: 'primary' },
  rejected: { label: 'Отклонено', tone: 'danger' },
};

/** "18:30" → [18, 30] или null */
export function parseHHMM(value) {
  const m = /^(\d{1,2})[:.](\d{2})$/.exec(value.trim());
  if (!m) return null;
  const h = Number(m[1]);
  const min = Number(m[2]);
  if (h > 23 || min > 59) return null;
  return [h, min];
}
