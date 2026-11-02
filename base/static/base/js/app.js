(() => {
  const body = document.body;
  const mobileToggle = document.querySelector('[data-sidebar-toggle]');
  const sidebarClose = document.querySelector('[data-sidebar-close]');
  const desktopCollapse = document.querySelector('[data-sidebar-collapse]');
  const mobileQuery = window.matchMedia('(max-width: 991.98px)');

  function setMobileMenu(open) {
    body.classList.toggle('scsi-sidebar-open', open);
    mobileToggle?.setAttribute('aria-expanded', String(open));
    mobileToggle?.setAttribute('aria-label', open ? 'Fechar menu' : 'Abrir menu');
  }

  mobileToggle?.addEventListener('click', () => {
    setMobileMenu(!body.classList.contains('scsi-sidebar-open'));
  });
  sidebarClose?.addEventListener('click', () => setMobileMenu(false));
  desktopCollapse?.addEventListener('click', () => {
    const collapsed = body.classList.toggle('scsi-sidebar-collapsed');
    desktopCollapse.setAttribute('aria-label', collapsed ? 'Expandir menu' : 'Recolher menu');
    desktopCollapse.setAttribute('title', collapsed ? 'Expandir menu' : 'Recolher menu');
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') setMobileMenu(false);
  });
  mobileQuery.addEventListener('change', (event) => {
    if (!event.matches) setMobileMenu(false);
  });

  document.querySelectorAll('[data-scsi-toast]').forEach((toast) => {
    const dismiss = () => {
      toast.classList.add('scsi-toast-dismissed');
      window.setTimeout(() => toast.remove(), 180);
    };
    toast.querySelector('[data-toast-dismiss]')?.addEventListener('click', dismiss);
    window.setTimeout(dismiss, 6500);
  });

  document.querySelectorAll('[data-modal-open]').forEach((trigger) => {
    trigger.addEventListener('click', () => {
      const modal = document.getElementById(trigger.dataset.modalOpen);
      if (modal instanceof HTMLDialogElement && !modal.open) modal.showModal();
    });
  });
  document.querySelectorAll('[data-modal-close]').forEach((trigger) => {
    trigger.addEventListener('click', () => trigger.closest('dialog')?.close());
  });
})();
