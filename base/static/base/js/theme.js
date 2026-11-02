(() => {
  const root = document.documentElement;
  const toggle = document.getElementById('theme-toggle');
  const icon = document.getElementById('theme-icon');
  const preferenceForm = document.getElementById('theme-preference-form');
  const isAuthenticated = Boolean(root.dataset.themeUserId);
  const storageKey = isAuthenticated
    ? `scsi-duralux-theme:user:${root.dataset.themeUserId}`
    : 'scsi-duralux-theme:anonymous';

  let savedTheme = root.dataset.themePreference;
  let locallySavedTheme = null;
  try {
    locallySavedTheme = localStorage.getItem(storageKey);
  } catch (_) {
    // A preferência continua funcional durante a página atual sem armazenamento.
  }
  if (savedTheme !== 'light' && savedTheme !== 'dark') savedTheme = locallySavedTheme;

  if (savedTheme !== 'light' && savedTheme !== 'dark') {
    savedTheme = window.matchMedia?.('(prefers-color-scheme: dark)').matches
      ? 'dark'
      : 'light';
  }

  function applyTheme(theme) {
    const dark = theme === 'dark';
    root.dataset.theme = theme;
    root.dataset.bsTheme = theme;
    root.classList.add('app-font-family-inter');
    root.classList.toggle('app-skin-dark', dark);

    if (icon && toggle) {
      icon.className = dark ? 'feather-sun' : 'feather-moon';
      toggle.setAttribute('aria-label', dark ? 'Ativar modo claro' : 'Ativar modo escuro');
      toggle.setAttribute('title', dark ? 'Ativar modo claro' : 'Ativar modo escuro');
    }
  }

  async function saveTheme(theme) {
    try {
      localStorage.setItem(storageKey, theme);
    } catch (_) {
      // A preferência também é persistida no perfil quando há sessão autenticada.
    }
    if (!isAuthenticated) return;

    if (!preferenceForm) return;
    const csrfToken = preferenceForm.querySelector('[name="csrfmiddlewaretoken"]')?.value;
    const themeInput = preferenceForm.querySelector('[name="theme"]');
    if (themeInput) themeInput.value = theme;

    try {
      const response = await fetch(preferenceForm.action, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
          'X-CSRFToken': csrfToken || '',
        },
        body: new URLSearchParams({ theme }),
      });
      if (response.ok) root.dataset.themePreference = theme;
    } catch (_) {
      // A troca permanece aplicada nesta página se a rede estiver indisponível.
    }
  }

  applyTheme(savedTheme);
  toggle?.addEventListener('click', () => {
    const theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    applyTheme(theme);
    saveTheme(theme);
  });
})();
