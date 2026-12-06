(() => {
  const form = document.querySelector('[data-chat-form]');
  const feed = document.querySelector('[data-chat-feed]');
  const messageList = document.querySelector('[data-chat-message-list]');
  const input = document.querySelector('[data-chat-input]');
  const sendButton = document.querySelector('[data-chat-send]');
  const toastStack = document.querySelector('[data-toast-stack]');

  function showError(message) {
    if (!toastStack) return;
    const toast = document.createElement('div');
    toast.className = 'alert alert-danger scsi-toast';
    toast.setAttribute('role', 'alert');
    toast.textContent = message;
    toastStack.append(toast);
    window.setTimeout(() => toast.remove(), 6500);
  }

  function appendMessage(role, content) {
    messageList.querySelector('[data-chat-empty]')?.remove();
    const article = document.createElement('article');
    article.className = `scsi-chat-message is-${role}`;
    const meta = document.createElement('div');
    meta.className = 'scsi-chat-message-meta';
    const name = document.createElement('strong');
    name.textContent = role === 'user' ? 'Você' : 'Assistente SCSI';
    const timestamp = document.createElement('time');
    timestamp.dateTime = new Date().toISOString();
    timestamp.textContent = new Intl.DateTimeFormat('pt-BR', {
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date());
    const body = document.createElement('div');
    body.className = 'scsi-chat-message-content';
    body.dataset.streamingContent = '';
    body.textContent = content;
    meta.append(name, timestamp);
    article.append(meta, body);
    messageList.append(article);
    feed.scrollTop = feed.scrollHeight;
    return body;
  }

  form?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const content = input.value.trim();
    if (!content || sendButton.disabled) return;

    const formData = new FormData(form);
    formData.set('content', content);
    const originalLabel = sendButton.innerHTML;
    sendButton.disabled = true;
    input.disabled = true;
    sendButton.setAttribute('aria-busy', 'true');
    sendButton.textContent = 'Enviando...';

    try {
      const response = await fetch(form.action, {
        method: 'POST',
        body: formData,
        credentials: 'same-origin',
        headers: {
          Accept: 'application/json',
          'X-Requested-With': 'XMLHttpRequest',
        },
      });
      const result = await response.json();
      if (!response.ok || result.queued !== true) {
        throw new Error(result.error || 'Não foi possível enviar a pergunta.');
      }

      appendMessage('user', content);
      input.value = '';
      const answer = appendMessage('assistant', '');
      const eventSource = new EventSource(result.stream_url);
      eventSource.addEventListener('chunk', (streamEvent) => {
        try {
          answer.textContent += JSON.parse(streamEvent.data).text || '';
          feed.scrollTop = feed.scrollHeight;
        } catch {
          eventSource.close();
          showError('A resposta chegou em um formato inválido.');
        }
      });
      eventSource.addEventListener('done', () => {
        eventSource.close();
        window.location.reload();
      });
      eventSource.addEventListener('error', (streamEvent) => {
        if (!streamEvent.data) return;
        eventSource.close();
        let message = 'Não foi possível concluir a resposta. Tente novamente.';
        try {
          message = JSON.parse(streamEvent.data).message || message;
        } catch {
          // Keep the generic message when the stream did not provide JSON.
        }
        showError(message);
        window.setTimeout(() => window.location.reload(), 700);
      });
    } catch (error) {
      showError(error.message || 'Não foi possível enviar a pergunta.');
      sendButton.disabled = false;
      input.disabled = false;
      sendButton.removeAttribute('aria-busy');
      sendButton.innerHTML = originalLabel;
    }
  });

  document.querySelectorAll('[data-chat-delete]').forEach((deleteForm) => {
    deleteForm.addEventListener('submit', (event) => {
      if (!window.confirm('Excluir esta conversa e todas as mensagens?')) {
        event.preventDefault();
      }
    });
  });

  if (feed) feed.scrollTop = feed.scrollHeight;
})();
