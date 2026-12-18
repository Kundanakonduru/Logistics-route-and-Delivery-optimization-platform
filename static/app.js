const all = s => document.querySelectorAll(s);

// Highlight the current page and add a responsive mobile menu button
const nav = document.querySelector('.topbar nav');
if (nav) {
  nav.querySelectorAll('a').forEach(a => {
    a.classList.toggle('active', a.pathname === location.pathname);
  });
  const btn = Object.assign(document.createElement('button'), {
    className: 'menu-btn',
    type: 'button',
    innerHTML: '&#9776; Menu',
  });
  btn.setAttribute('aria-expanded', 'false');
  btn.setAttribute('aria-label', 'Toggle navigation menu');
  btn.onclick = () => {
    const isOpen = nav.classList.toggle('open');
    btn.setAttribute('aria-expanded', String(isOpen));
  };
  nav.before(btn);
}

// Dismiss flash notifications on click
all('.flash').forEach(f => {
  f.setAttribute('role', 'alert');
  f.onclick = () => f.remove();
});

// Search toolbar above tables with 3 or more data rows
all('main table').forEach(table => {
  const rows = [...table.querySelectorAll('tbody tr')].filter(r => r.querySelector('td'));
  if (rows.length < 3) return;

  const toolbar = document.createElement('div');
  toolbar.className = 'table-toolbar';

  const searchWrap = document.createElement('div');
  searchWrap.className = 'table-search-wrap';
  searchWrap.innerHTML =
    '<svg class="table-search-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>';

  const box = Object.assign(document.createElement('input'), {
    type: 'search',
    className: 'table-search',
    placeholder: 'Search table...',
  });
  box.setAttribute('aria-label', 'Search this table');
  searchWrap.append(box);

  const count = document.createElement('span');
  count.className = 'table-match-count';
  count.textContent = `${rows.length} entries`;

  box.oninput = () => {
    const q = box.value.trim().toLowerCase();
    let visible = 0;
    rows.forEach(r => {
      const match = r.textContent.toLowerCase().includes(q);
      r.hidden = !match;
      if (match) visible++;
    });
    count.textContent = q ? `${visible} of ${rows.length} matching` : `${rows.length} entries`;
  };

  toolbar.append(searchWrap, count);
  const wrapper = table.closest('.table-wrapper') || table;
  wrapper.before(toolbar);
});

// Clean inline password visibility toggle
all('input[type=password]').forEach(input => {
  if (input.parentElement && input.parentElement.classList.contains('pw-wrap')) return;
  const wrap = document.createElement('div');
  wrap.className = 'pw-wrap';
  input.before(wrap);
  wrap.append(input);

  const btn = Object.assign(document.createElement('button'), {
    type: 'button',
    className: 'pw-toggle',
    textContent: 'Show',
  });
  btn.setAttribute('aria-label', 'Show password');
  btn.onclick = () => {
    const hidden = input.type === 'password';
    input.type = hidden ? 'text' : 'password';
    btn.textContent = hidden ? 'Hide' : 'Show';
    btn.setAttribute('aria-label', hidden ? 'Hide password' : 'Show password');
  };
  wrap.append(btn);
});

// Confirm destructive actions and prevent double submits
all('form[method=post i]').forEach(form => form.addEventListener('submit', e => {
  const action = form.getAttribute('action') || '';
  const cancelling = new FormData(form, e.submitter).get('status') === 'Cancelled';
  if ((/\/(delete|reject)$/.test(action) || cancelling) && !confirm('Are you sure? This cannot be undone.')) {
    e.preventDefault();
  } else if (!e.defaultPrevented) {
    form.classList.add('busy');
  }
}));
window.addEventListener('pageshow', () => all('.busy').forEach(f => f.classList.remove('busy')));

// Smooth count-up animation for integer dashboard KPIs
if (!matchMedia('(prefers-reduced-motion: reduce)').matches) all('.stat-card h2').forEach(el => {
  const end = Number(el.textContent.trim());
  if (!Number.isInteger(end) || end <= 0) return;
  let step = 0;
  const timer = setInterval(() => {
    el.textContent = Math.round(end * ++step / 20);
    if (step === 20) clearInterval(timer);
  }, 24);
});
