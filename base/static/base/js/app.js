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

  const toastStack = document.querySelector('[data-toast-stack]');

  function showToast(message, variant = 'info') {
    if (!toastStack || !message) return;
    const toast = document.createElement('div');
    toast.className = `alert alert-${variant} scsi-toast`;
    toast.setAttribute('role', 'status');
    toast.dataset.scsiToast = '';

    const text = document.createElement('span');
    text.textContent = message;
    const dismissButton = document.createElement('button');
    dismissButton.type = 'button';
    dismissButton.className = 'btn-close';
    dismissButton.setAttribute('aria-label', 'Dispensar aviso');
    dismissButton.dataset.toastDismiss = '';
    toast.append(text, dismissButton);
    toastStack.append(toast);

    const dismiss = () => {
      toast.classList.add('scsi-toast-dismissed');
      window.setTimeout(() => toast.remove(), 180);
    };
    dismissButton.addEventListener('click', dismiss);
    window.setTimeout(dismiss, 6500);
  }

  document.addEventListener('submit', async (event) => {
    const button = event.submitter;
    if (!(button instanceof HTMLButtonElement) || !button.hasAttribute('data-background-task')) {
      return;
    }
    event.preventDefault();
    if (button.disabled) return;

    const form = button.form;
    if (!form) return;
    const label = button.querySelector('[data-background-label]');
    const spinner = button.querySelector('[data-background-spinner]');
    const originalLabel = label?.textContent ?? button.textContent;
    const message = button.dataset.backgroundMessage
      || 'Sua solicitação está sendo processada em segundo plano — você será notificado ao concluir.';
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    if (spinner) spinner.hidden = false;
    showToast(message);

    const formData = new FormData(form);
    if (button.name) formData.set(button.name, button.value);
    try {
      const response = await fetch(form.action || window.location.href, {
        method: (form.method || 'POST').toUpperCase(),
        body: formData,
        credentials: 'same-origin',
        headers: {
          'Accept': 'application/json',
          'X-Requested-With': 'XMLHttpRequest',
        },
      });
      const result = await response.json();
      if (!response.ok || result.queued !== true) {
        throw new Error(result.error || 'Não foi possível iniciar a tarefa.');
      }
      if (label) label.textContent = 'Solicitação enviada';
      button.removeAttribute('aria-busy');
      if (spinner) spinner.hidden = true;
    } catch (error) {
      button.disabled = false;
      button.removeAttribute('aria-busy');
      if (spinner) spinner.hidden = true;
      if (label) label.textContent = originalLabel;
      showToast(error.message || 'Não foi possível iniciar a tarefa. Tente novamente.', 'danger');
    }
  });

  const notificationBell = document.querySelector('[data-notifications]');
  if (notificationBell) {
    const statusUrl = notificationBell.dataset.statusUrl;
    const itemsContainer = notificationBell.querySelector('[data-notification-items]');
    const badge = notificationBell.querySelector('[data-notification-badge]');
    const summary = notificationBell.querySelector('.scsi-notification-summary');
    const allReadForm = notificationBell.querySelector('[data-notification-action="all"]');
    const csrfToken = notificationBell.querySelector(
      'input[name="csrfmiddlewaretoken"]',
    )?.value;
    let cursor = Number(notificationBell.dataset.notificationCursor || 0);
    let polling = false;

    function updateUnreadCount(count) {
      if (!badge) return;
      const unreadCount = Math.max(0, Number(count) || 0);
      badge.textContent = unreadCount > 99 ? '99+' : String(unreadCount);
      badge.hidden = unreadCount === 0;
      badge.setAttribute('aria-label', `${unreadCount} notificações não lidas`);
      if (summary) {
        summary.setAttribute(
          'aria-label',
          `Notificações, ${unreadCount} não lidas`,
        );
      }
      if (allReadForm) allReadForm.hidden = unreadCount === 0;
    }

    function safeLocalUrl(value) {
      if (!value || value.startsWith('//') || value.startsWith('/\\')) return '';
      try {
        const url = new URL(value, window.location.origin);
        return url.origin === window.location.origin ? url.href : '';
      } catch {
        return '';
      }
    }

    function buildNotification(notification) {
      const item = document.createElement('article');
      item.className = 'notifications-item scsi-notification-item';
      item.dataset.notificationRow = '';
      item.dataset.notificationId = String(notification.id);
      if (!notification.read) item.classList.add('is-unread');

      const icon = document.createElement('span');
      icon.className = 'scsi-notification-icon';
      icon.setAttribute('aria-hidden', 'true');
      const iconGlyph = document.createElement('i');
      iconGlyph.className = 'feather-bell';
      icon.append(iconGlyph);

      const description = document.createElement('div');
      description.className = 'notifications-desc';
      const link = document.createElement(notification.url ? 'a' : 'div');
      link.className = 'font-body scsi-notification-link';
      const safeUrl = safeLocalUrl(notification.url);
      if (safeUrl) link.href = safeUrl;

      const title = document.createElement('strong');
      title.textContent = notification.title;
      const message = document.createElement('span');
      message.textContent = notification.message;
      link.append(title, message);

      const footer = document.createElement('div');
      footer.className = 'd-flex justify-content-between align-items-center gap-2';
      const date = document.createElement('time');
      date.className = 'notifications-date text-muted fs-12';
      date.dateTime = notification.created_at;
      date.textContent = new Intl.DateTimeFormat('pt-BR', {
        dateStyle: 'short',
        timeStyle: 'short',
      }).format(new Date(notification.created_at));
      footer.append(date);

      if (!notification.read) {
        const form = document.createElement('form');
        form.method = 'post';
        form.action = notification.read_url;
        form.dataset.notificationAction = 'single';
        const token = document.createElement('input');
        token.type = 'hidden';
        token.name = 'csrfmiddlewaretoken';
        token.value = csrfToken || '';
        const markRead = document.createElement('button');
        markRead.type = 'submit';
        markRead.className = 'btn btn-link text-success p-0';
        markRead.setAttribute('aria-label', 'Marcar como lida');
        const check = document.createElement('i');
        check.className = 'feather-check';
        check.setAttribute('aria-hidden', 'true');
        markRead.append(check);
        form.append(token, markRead);
        footer.append(form);
      }

      description.append(link, footer);
      item.append(icon, description);
      return item;
    }

    function renderLatest(notifications) {
      if (!itemsContainer) return;
      itemsContainer.replaceChildren();
      if (!notifications.length) {
        const empty = document.createElement('p');
        empty.className = 'scsi-notifications-empty mb-0';
        empty.dataset.notificationEmpty = '';
        empty.textContent = 'Você não tem notificações recentes.';
        itemsContainer.append(empty);
        return;
      }
      notifications.forEach((notification) => {
        itemsContainer.append(buildNotification(notification));
      });
    }

    async function refreshNotifications(showNew = true) {
      if (polling || !statusUrl || document.hidden) return;
      polling = true;
      try {
        const response = await fetch(
          `${statusUrl}?after=${encodeURIComponent(cursor)}`,
          {
            credentials: 'same-origin',
            headers: {'Accept': 'application/json'},
            cache: 'no-store',
          },
        );
        if (!response.ok) return;
        const result = await response.json();
        updateUnreadCount(result.unread_count);
        renderLatest(result.latest || []);
        (result.new || []).forEach((notification) => {
          if (showNew) {
            showToast(
              `Nova notificação: ${notification.title} — ${notification.message}`,
              'success',
            );
          }
        });
        cursor = Math.max(cursor, Number(result.cursor) || 0);
        notificationBell.dataset.notificationCursor = String(cursor);
      } catch {
        // Keep the existing count and retry on the next polling interval.
      } finally {
        polling = false;
      }
    }

    notificationBell.addEventListener('submit', async (event) => {
      const form = event.target.closest('[data-notification-action]');
      if (!form) return;
      event.preventDefault();
      const formData = new FormData(form);
      try {
        const response = await fetch(form.action, {
          method: 'POST',
          body: formData,
          credentials: 'same-origin',
          headers: {
            'Accept': 'application/json',
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRFToken': csrfToken || '',
          },
        });
        if (!response.ok) throw new Error('Falha ao atualizar notificações.');
        const result = await response.json();
        updateUnreadCount(result.unread_count);
        if (form.dataset.notificationAction === 'single') {
          form.hidden = true;
          form.closest('[data-notification-row]')?.classList.remove('is-unread');
        } else if (form.dataset.notificationAction === 'all') {
          notificationBell.querySelectorAll('[data-notification-row]').forEach((row) => {
            row.classList.remove('is-unread');
            row.querySelector('[data-notification-action="single"]')?.setAttribute('hidden', '');
          });
        }
        await refreshNotifications(false);
      } catch {
        showToast('Não foi possível atualizar as notificações. Tente novamente.', 'danger');
      }
    });

    document.addEventListener('submit', async (event) => {
      const form = event.target.closest('[data-notification-action]');
      if (!form || form.closest('[data-notifications]')) return;
      event.preventDefault();
      const formData = new FormData(form);
      try {
        const response = await fetch(form.action, {
          method: 'POST',
          body: formData,
          credentials: 'same-origin',
          headers: {
            'Accept': 'application/json',
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRFToken': form.querySelector(
              'input[name="csrfmiddlewaretoken"]',
            )?.value || '',
          },
        });
        if (!response.ok) throw new Error('Falha ao atualizar notificações.');
        const result = await response.json();
        const row = form.closest('[data-notification-row]');
        if (form.dataset.notificationAction === 'single' && row) {
          row.classList.remove('is-unread');
          form.hidden = true;
          const unreadLabel = row.querySelector('[data-notification-unread-label]');
          if (unreadLabel) {
            unreadLabel.replaceWith(Object.assign(
              document.createElement('span'),
              {
                className: 'badge bg-soft-success text-success',
                textContent: 'Lida',
              },
            ));
          }
        } else if (form.dataset.notificationAction === 'all') {
          document.querySelectorAll('[data-notification-row].is-unread').forEach((item) => {
            item.classList.remove('is-unread');
            item.querySelector('[data-notification-action="single"]')?.setAttribute('hidden', '');
            const unreadLabel = item.querySelector('[data-notification-unread-label]');
            if (unreadLabel) {
              unreadLabel.replaceWith(Object.assign(
                document.createElement('span'),
                {
                  className: 'badge bg-soft-success text-success',
                  textContent: 'Lida',
                },
              ));
            }
          });
          document.querySelectorAll('[data-notification-action="all"]').forEach((action) => {
            action.hidden = true;
          });
        }
        updateUnreadCount(result.unread_count);
        await refreshNotifications(false);
      } catch {
        showToast('Não foi possível atualizar as notificações. Tente novamente.', 'danger');
      }
    });

    refreshNotifications(false);
    window.setInterval(() => refreshNotifications(true), 30000);
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) refreshNotifications(false);
    });
  }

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
