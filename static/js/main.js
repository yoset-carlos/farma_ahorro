/* Progressive motion: native forms and content work without animation support. */
document.documentElement.classList.add('js');

document.addEventListener('DOMContentLoaded', () => {
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const mobile = window.matchMedia('(max-width: 900px)');
  const activeAnimations = new Set();
  const tokens = getComputedStyle(document.documentElement);
  const duration = name => parseFloat(tokens.getPropertyValue(`--motion-${name}`));
  const easing = tokens.getPropertyValue('--motion-ease').trim();
  let observer;

  const animate = (element, frames, milliseconds, delay = 0) => {
    if (!element?.animate || reducedMotion.matches) return null;
    const animation = element.animate(frames, { duration: milliseconds, delay, easing, fill: 'backwards' });
    activeAnimations.add(animation);
    const release = () => activeAnimations.delete(animation);
    animation.finished.then(release, release);
    return animation;
  };
  const stopMotion = () => {
    activeAnimations.forEach(animation => animation.cancel());
    activeAnimations.clear();
  };
  reducedMotion.addEventListener('change', () => {
    if (reducedMotion.matches) { stopMotion(); observer?.disconnect(); }
  });

  const menu = document.querySelector('.menu-toggle');
  const nav = document.getElementById('main-nav');
  const setMenu = open => {
    if (!menu || !nav) return;
    const shouldOpen = mobile.matches && open;
    // Remove closed links from the focus order immediately, independent of the visual exit.
    if (!shouldOpen && nav.contains(document.activeElement)) menu.focus();
    menu.setAttribute('aria-expanded', String(shouldOpen));
    nav.classList.toggle('is-open', shouldOpen);
    nav.inert = mobile.matches && !shouldOpen;
  };
  setMenu(false);
  mobile.addEventListener('change', () => setMenu(false));
  menu?.addEventListener('click', () => setMenu(menu.getAttribute('aria-expanded') !== 'true'));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && menu?.getAttribute('aria-expanded') === 'true') {
      setMenu(false); menu.focus();
    }
  });
  document.addEventListener('click', event => {
    if (!event.target.closest('.navbar')) setMenu(false);
  });

  // Staged hero entrance. Inputs stay interactive throughout the sequence.
  document.querySelectorAll('[data-motion="hero"]').forEach(element => {
    animate(element, [ { opacity: .15, transform: 'translateY(24px)' }, { opacity: 1, transform: 'translateY(0)' } ], duration('hero'), Number(element.dataset.motionOrder) * 90);
  });
  document.querySelectorAll('[data-motion="photo"]').forEach(element => {
    animate(element, [ { opacity: .4, transform: 'translateY(16px)' }, { opacity: 1, transform: 'translateY(0)' } ], duration('photo'), 90);
  });
  if ('IntersectionObserver' in window && !reducedMotion.matches) {
    observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        const element = entry.target;
        observer.unobserve(element);
        const delay = element.dataset.motion === 'category' ? Math.min(Number(element.dataset.motionOrder) * 70, 210) : 0;
        animate(element, [ { opacity: .15, transform: 'translateY(20px)' }, { opacity: 1, transform: 'translateY(0)' } ], duration('reveal'), delay);
      });
    }, { threshold: .12 });
    document.querySelectorAll('[data-motion="reveal"], [data-motion="category"]').forEach(element => observer.observe(element));
  }
  document.querySelectorAll('.alert').forEach(element => {
    animate(element, [ { opacity: .4, transform: 'translateY(-6px)' }, { opacity: 1, transform: 'translateY(0)' } ], duration('feedback'));
  });

  const cardsButton = document.getElementById('btn-view-cards');
  const tableButton = document.getElementById('btn-view-table');
  const cards = document.getElementById('view-cards');
  const table = document.getElementById('view-table');
  let viewAnimation;
  let tableSelected = false;
  if (cardsButton && tableButton && cards && table) {
    const setView = (isTable, feedback = true) => {
      const changed = tableSelected !== isTable;
      tableSelected = isTable;
      viewAnimation?.cancel();
      cards.hidden = isTable; table.hidden = !isTable;
      cardsButton.setAttribute('aria-pressed', String(!isTable));
      tableButton.setAttribute('aria-pressed', String(isTable));
      [cardsButton, tableButton].forEach(button => { button.classList.remove('btn-primary'); button.classList.add('btn-secondary'); });
      if (feedback && changed) viewAnimation = animate(isTable ? table : cards, [{ opacity: .6 }, { opacity: 1 }], duration('press'));
    };
    cardsButton.addEventListener('click', () => setView(false));
    tableButton.addEventListener('click', () => setView(true));
    setView(false, false);
  }
  document.getElementById('btn-reset-filters')?.addEventListener('click', () => { window.location.href = window.location.pathname; });

  // Keep the original button box intact; progress is an overlay inside that same box.
  const pendingForms = new Map();
  const restoreForms = () => {
    pendingForms.forEach((state, form) => {
      state.button.replaceChildren(...state.originalNodes);
      state.button.classList.remove('is-processing');
      state.controls.forEach(([control, wasDisabled]) => { control.disabled = wasDisabled; });
      state.generatedValue?.remove();
      if (state.busy === null) form.removeAttribute('aria-busy');
      else form.setAttribute('aria-busy', state.busy);
    });
    pendingForms.clear();
  };
  document.querySelectorAll('form').forEach(form => {
    form.addEventListener('submit', event => {
      if (event.defaultPrevented) return;
      if (pendingForms.has(form)) { event.preventDefault(); return; }
      const button = event.submitter;
      if (!(button instanceof HTMLButtonElement)) return;
      const state = { button, originalNodes: [...button.childNodes], controls: [...form.querySelectorAll('button[type="submit"]')].map(control => [control, control.disabled]), busy: form.getAttribute('aria-busy'), generatedValue: null };
      // Disabled submitters are not included in form data; retain approve/reject values.
      if (button.name) {
        state.generatedValue = document.createElement('input');
        state.generatedValue.type = 'hidden'; state.generatedValue.name = button.name; state.generatedValue.value = button.value;
        form.append(state.generatedValue);
      }
      const original = document.createElement('span');
      original.className = 'submit-content submit-original';
      original.append(...state.originalNodes);
      const progress = document.createElement('span');
      progress.className = 'submit-progress';
      const spinner = document.createElement('span');
      spinner.className = 'busy-indicator'; spinner.setAttribute('aria-hidden', 'true');
      const label = document.createElement('span'); label.className = 'sr-only'; label.textContent = 'Procesando…';
      progress.append(spinner, label);
      button.replaceChildren(original, progress); button.classList.add('is-processing');
      form.setAttribute('aria-busy', 'true');
      state.controls.forEach(([control]) => { control.disabled = true; });
      pendingForms.set(form, state);
    });
  });
  window.addEventListener('pagehide', stopMotion);
  window.addEventListener('pageshow', event => {
    if (event.persisted) { stopMotion(); restoreForms(); setMenu(false); }
  });
});
