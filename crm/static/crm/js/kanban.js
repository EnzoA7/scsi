(() => {
  const board = document.querySelector('[data-crm-board]');
  if (!board) return;

  const csrfToken = board.parentElement.querySelector(
    'input[name="csrfmiddlewaretoken"]',
  )?.value;
  let draggedCard = null;

  function stageList(stageId) {
    return board.querySelector(`[data-stage-list="${stageId}"]`);
  }

  function syncEmptyStates() {
    board.querySelectorAll('[data-stage-column]').forEach((column) => {
      const list = column.querySelector('[data-stage-list]');
      const hasCards = Boolean(list.querySelector('[data-deal-card]'));
      let emptyState = list.querySelector('[data-stage-empty]');
      if (!hasCards && !emptyState) {
        emptyState = document.createElement('div');
        emptyState.className = 'crm-stage-empty text-center text-muted fs-11 py-3';
        emptyState.dataset.stageEmpty = '';
        emptyState.textContent = 'Solte uma negociação aqui';
        list.append(emptyState);
      } else if (hasCards && emptyState) {
        emptyState.remove();
      }
    });
  }

  function syncCounts(counts) {
    Object.entries(counts || {}).forEach(([stageId, count]) => {
      const badge = board.querySelector(`[data-stage-count="${stageId}"]`);
      if (badge) {
        badge.textContent = count;
        badge.setAttribute('aria-label', `${count} negociações`);
      }
    });
  }

  function syncStageTotals() {
    const currency = new Intl.NumberFormat('pt-BR', {
      style: 'currency',
      currency: 'BRL',
    });
    board.querySelectorAll('[data-stage-column]').forEach((column) => {
      const total = [...column.querySelectorAll('[data-deal-value]')].reduce(
        (sum, card) => sum + Number(card.dataset.dealValue || 0),
        0,
      );
      const totalLabel = column.querySelector('[data-stage-total]');
      if (totalLabel) totalLabel.textContent = currency.format(total);
    });
  }

  async function persistMove(card, stageId, position) {
    if (!csrfToken) {
      window.location.reload();
      return;
    }

    const sourceStageId = card.dataset.stageId;
    const target = stageList(stageId);
    if (!target) return;

    const siblings = [...target.querySelectorAll('[data-deal-card]')].filter(
      (candidate) => candidate !== card,
    );
    const before = siblings[Math.max(0, Math.min(position, siblings.length))];
    target.insertBefore(card, before || null);
    card.dataset.stageId = stageId;
    const stageSelect = card.querySelector('[data-deal-stage-select]');
    if (stageSelect) stageSelect.value = stageId;
    card.classList.add('crm-is-dragging');
    board.querySelector(`[data-stage-column="${sourceStageId}"]`)?.classList.add(
      'crm-is-saving',
    );
    board.querySelector(`[data-stage-column="${stageId}"]`)?.classList.add(
      'crm-is-saving',
    );

    const formData = new FormData();
    formData.set('stage', stageId);
    formData.set('position', String(position));
    const url = board.dataset.moveUrl.replace('/0/', `/${card.dataset.dealId}/`);

    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: {'X-CSRFToken': csrfToken, 'X-Requested-With': 'XMLHttpRequest'},
        body: formData,
        credentials: 'same-origin',
      });
      if (!response.ok) throw new Error('A movimentação não foi salva.');
      const result = await response.json();
      card.dataset.stageId = String(result.stage_id);
      syncCounts(result.counts);
      syncStageTotals();
      syncEmptyStates();
    } catch (error) {
      window.location.reload();
    } finally {
      card.classList.remove('crm-is-dragging');
      board.querySelectorAll('.crm-is-saving').forEach((column) => {
        column.classList.remove('crm-is-saving');
      });
    }
  }

  board.querySelectorAll('[data-deal-card][draggable="true"]').forEach((card) => {
    card.addEventListener('dragstart', (event) => {
      draggedCard = card;
      card.classList.add('crm-is-dragging');
      card.setAttribute('aria-grabbed', 'true');
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', card.dataset.dealId);
    });
    card.addEventListener('dragend', () => {
      card.classList.remove('crm-is-dragging');
      card.setAttribute('aria-grabbed', 'false');
      board.querySelectorAll('.crm-drop-target').forEach((target) => {
        target.classList.remove('crm-drop-target');
      });
    });
    card.addEventListener('dragover', (event) => {
      if (!draggedCard || draggedCard === card) return;
      event.preventDefault();
      card.classList.add('crm-drop-target');
    });
    card.addEventListener('dragleave', () => card.classList.remove('crm-drop-target'));
    card.addEventListener('drop', (event) => {
      if (!draggedCard || draggedCard === card) return;
      event.preventDefault();
      card.classList.remove('crm-drop-target');
      const rect = card.getBoundingClientRect();
      const insertAfter = event.clientY > rect.top + rect.height / 2;
      const siblings = [
        ...card.parentElement.querySelectorAll('[data-deal-card]'),
      ].filter((candidate) => candidate !== draggedCard);
      const targetPosition = siblings.indexOf(card) + (insertAfter ? 1 : 0);
      const targetStageId = card.closest('[data-stage-column]').dataset.stageColumn;
      persistMove(draggedCard, targetStageId, targetPosition);
      draggedCard = null;
    });
  });

  board.querySelectorAll('[data-stage-column]').forEach((column) => {
    column.addEventListener('dragover', (event) => {
      if (draggedCard && !event.target.closest('[data-deal-card]')) {
        event.preventDefault();
        column.classList.add('crm-drop-target');
      }
    });
    column.addEventListener('dragleave', (event) => {
      if (!column.contains(event.relatedTarget)) {
        column.classList.remove('crm-drop-target');
      }
    });
    column.addEventListener('drop', (event) => {
      if (!draggedCard || event.target.closest('[data-deal-card]')) return;
      event.preventDefault();
      column.classList.remove('crm-drop-target');
      const targetStageId = column.dataset.stageColumn;
      const targetPosition = stageList(targetStageId).querySelectorAll(
        '[data-deal-card]',
      ).length;
      persistMove(draggedCard, targetStageId, targetPosition);
      draggedCard = null;
    });
  });

  board.querySelectorAll('[data-deal-stage-select]').forEach((select) => {
    select.addEventListener('change', () => {
      const card = select.closest('[data-deal-card]');
      const stageId = select.value;
      const targetPosition = stageList(stageId)?.querySelectorAll(
        '[data-deal-card]',
      ).length ?? 0;
      persistMove(card, stageId, targetPosition);
    });
  });
})();
