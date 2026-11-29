/**
 * AIRA — AI Assistant & Voice Command Controller
 * Natural language processing, voice transcription, and auto-task scheduling.
 */

(function () {
  let isListening = false;
  let recognition = null;

  document.addEventListener('DOMContentLoaded', () => {
    injectAIAssistantUI();
    initSpeechRecognition();
    bindAIEvents();
  });

  /**
   * Injects the AI Drawer and Floating Orb into the DOM
   */
  function injectAIAssistantUI() {
    // 1. Floating AI Trigger Button
    if (!document.getElementById('floating-ai-trigger')) {
      const trigger = document.createElement('div');
      trigger.id = 'floating-ai-trigger';
      trigger.className = 'floating-ai-trigger';
      trigger.setAttribute('title', 'Open AI Assistant (Ctrl + Space)');
      trigger.innerHTML = `
        <div class="ai-orb-glow"><i class="fa-solid fa-sparkles"></i></div>
        <span class="ai-trigger-label">AIRA AI</span>
        <span class="ai-trigger-badge">Ctrl+Space</span>
      `;
      document.body.appendChild(trigger);
    }

    // 2. AI Assistant Drawer Modal
    if (!document.getElementById('ai-modal-overlay')) {
      const modal = document.createElement('div');
      modal.id = 'ai-modal-overlay';
      modal.className = 'ai-modal-overlay';
      modal.innerHTML = `
        <div class="ai-drawer-card" role="dialog" aria-label="AIRA AI Assistant">
          
          <!-- Header -->
          <div class="ai-drawer-header">
            <div class="ai-header-info">
              <div class="ai-avatar"><i class="fa-solid fa-sparkles"></i></div>
              <div>
                <h3 class="ai-header-title">AIRA AI Assistant</h3>
                <span class="ai-header-status">Natural Language Engine Active</span>
              </div>
            </div>
            <button class="ai-close-btn" id="ai-drawer-close-btn" title="Close Assistant">&times;</button>
          </div>

          <!-- Chat History -->
          <div class="ai-drawer-body" id="ai-chat-body">
            <div class="ai-msg ai-msg-assistant">
              <div class="ai-avatar"><i class="fa-solid fa-sparkles"></i></div>
              <div class="ai-bubble">
                Hello Shivam! 👋 I'm your powerful AIRA AI Assistant. You don't need any strict commands—just type or say anything naturally:
                <div style="margin-top: 8px; font-size: 0.825rem; color: var(--purple-300); line-height: 1.6;">
                  • <em>"buy milk"</em> (auto-infers Personal category)<br>
                  • <em>"gym at 7"</em> (auto-schedules Gym at 7:00)<br>
                  • <em>"need to call mom tonight"</em><br>
                  • <em>"finish assignment by 5"</em><br>
                  • <em>"exam on 28th"</em><br>
                  • <em>"groceries, laundry, haircut"</em> (adds 3 tasks instantly)<br>
                  • <em>"what are my tasks today?"</em> or <em>"clear completed"</em>
                </div>
              </div>
            </div>
          </div>

          <!-- Quick Suggestion Chips -->
          <div class="ai-chips-wrap">
            <button class="ai-chip" data-cmd="buy milk">
              <i class="fa-solid fa-basket-shopping"></i> buy milk
            </button>
            <button class="ai-chip" data-cmd="gym at 7">
              <i class="fa-solid fa-dumbbell"></i> gym at 7
            </button>
            <button class="ai-chip" data-cmd="need to call mom tonight">
              <i class="fa-solid fa-phone"></i> call mom tonight
            </button>
            <button class="ai-chip" data-cmd="study physics tomorrow 4pm urgent">
              <i class="fa-solid fa-bolt"></i> physics 4pm urgent
            </button>
            <button class="ai-chip" data-cmd="groceries, laundry, haircut">
              <i class="fa-solid fa-list-check"></i> 3 tasks at once
            </button>
            <button class="ai-chip" data-cmd="What are my tasks for today?">
              <i class="fa-solid fa-calendar-day"></i> Today's Tasks
            </button>
            <button class="ai-chip" data-cmd="Clear completed tasks">
              <i class="fa-solid fa-trash-can"></i> Clear Completed
            </button>
          </div>

          <!-- Footer Input -->
          <div class="ai-drawer-footer">
            <form id="ai-drawer-form" class="ai-drawer-input-row">
              <input 
                type="text" 
                id="ai-drawer-input" 
                class="ai-drawer-input" 
                placeholder="Say or type anything (e.g. 'gym at 7', 'buy milk')..." 
                autocomplete="off"
              >
              <button type="button" class="ai-drawer-mic" id="ai-drawer-mic-btn" title="Voice Input">
                <i class="fa-solid fa-microphone"></i>
              </button>
              <button type="submit" class="ai-drawer-submit" id="ai-drawer-submit-btn" title="Send Command">
                <i class="fa-solid fa-paper-plane"></i>
              </button>
            </form>
          </div>

        </div>
      `;
      document.body.appendChild(modal);
    }
  }

  /**
   * Initializes Web Speech Recognition API
   */
  function initSpeechRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      recognition = new SpeechRecognition();
      recognition.continuous = false;
      recognition.interimResults = false;
      recognition.lang = 'en-US';

      recognition.onstart = () => {
        isListening = true;
        updateMicUI(true);
        if (window.showToast) window.showToast('Listening... Speak your task command', 'info');
      };

      recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        const drawerInput = document.getElementById('ai-drawer-input');
        const topbarInput = document.getElementById('ai-quick-input');

        if (drawerInput) drawerInput.value = transcript;
        if (topbarInput) topbarInput.value = transcript;

        // Auto execute voice command
        executeAICommand(transcript);
      };

      recognition.onerror = (event) => {
        console.warn('Speech recognition error:', event.error);
        isListening = false;
        updateMicUI(false);
      };

      recognition.onend = () => {
        isListening = false;
        updateMicUI(false);
      };
    }
  }

  function updateMicUI(listening) {
    const micBtns = document.querySelectorAll('#ai-mic-btn, #ai-drawer-mic-btn');
    micBtns.forEach(btn => {
      if (listening) {
        btn.classList.add('listening');
        btn.innerHTML = '<i class="fa-solid fa-wave-square"></i>';
      } else {
        btn.classList.remove('listening');
        btn.innerHTML = '<i class="fa-solid fa-microphone"></i>';
      }
    });
  }

  function toggleVoiceInput() {
    if (!recognition) {
      if (window.showToast) window.showToast('Voice recognition is not supported in this browser.', 'warning');
      return;
    }
    if (isListening) {
      recognition.stop();
    } else {
      try {
        recognition.start();
      } catch (e) {
        recognition.stop();
      }
    }
  }

  /**
   * Binds event listeners
   */
  function bindAIEvents() {
    const trigger = document.getElementById('floating-ai-trigger');
    const modal = document.getElementById('ai-modal-overlay');
    const closeBtn = document.getElementById('ai-drawer-close-btn');
    const drawerForm = document.getElementById('ai-drawer-form');
    const drawerInput = document.getElementById('ai-drawer-input');
    const chips = document.querySelectorAll('.ai-chip');

    // Open/Close Drawer
    if (trigger && modal) {
      trigger.addEventListener('click', () => openAIDrawer());
    }

    if (closeBtn && modal) {
      closeBtn.addEventListener('click', () => closeAIDrawer());
    }

    if (modal) {
      modal.addEventListener('click', (e) => {
        if (e.target === modal) closeAIDrawer();
      });
    }

    // Keyboard shortcut: Ctrl + Space opens AI drawer
    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.code === 'Space') {
        e.preventDefault();
        if (modal && modal.classList.contains('active')) {
          closeAIDrawer();
        } else {
          openAIDrawer();
        }
      }
    });

    // Drawer form submit
    if (drawerForm && drawerInput) {
      drawerForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const text = drawerInput.value.trim();
        if (text) {
          executeAICommand(text);
          drawerInput.value = '';
        }
      });
    }

    // Topbar quick input
    const topbarInput = document.getElementById('ai-quick-input');
    const topbarSend = document.getElementById('ai-send-btn');
    const topbarMic = document.getElementById('ai-mic-btn');

    if (topbarInput) {
      topbarInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          const val = topbarInput.value.trim();
          if (val) {
            executeAICommand(val);
            topbarInput.value = '';
          }
        }
      });
    }

    if (topbarSend && topbarInput) {
      topbarSend.addEventListener('click', () => {
        const val = topbarInput.value.trim();
        if (val) {
          executeAICommand(val);
          topbarInput.value = '';
        }
      });
    }

    // Voice mic triggers
    document.querySelectorAll('#ai-mic-btn, #ai-drawer-mic-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        toggleVoiceInput();
      });
    });

    // Chips click
    chips.forEach(chip => {
      chip.addEventListener('click', () => {
        const cmd = chip.getAttribute('data-cmd');
        if (cmd) {
          executeAICommand(cmd);
        }
      });
    });
  }

  function openAIDrawer() {
    const modal = document.getElementById('ai-modal-overlay');
    const input = document.getElementById('ai-drawer-input');
    if (modal) {
      modal.classList.add('active');
      if (input) setTimeout(() => input.focus(), 150);
    }
  }

  function closeAIDrawer() {
    const modal = document.getElementById('ai-modal-overlay');
    if (modal) modal.classList.remove('active');
  }

  /**
   * Executes AI command via Backend API
   */
  async function executeAICommand(command) {
    if (!command || !command.trim()) return;

    // Open drawer to display the conversational response
    openAIDrawer();

    const chatBody = document.getElementById('ai-chat-body');
    appendMessage(command, 'user');

    // Loading indicator
    const loadingId = 'ai-loading-' + Date.now();
    appendLoadingMessage(loadingId);

    try {
      const response = await fetch('/api/ai/command', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ command: command.trim() })
      });

      const data = await response.json();
      removeLoadingMessage(loadingId);

      if (!response.ok) {
        throw new Error(data.detail || 'Failed to process command');
      }

      // Append assistant reply
      appendAssistantReply(data);

      // Trigger automatic reload of dashboard/tasks/calendar if present
      if (data.action === 'created_tasks' || data.action === 'cleared_tasks') {
        if (window.loadDashboard) window.loadDashboard();
        if (window.loadTasks) window.loadTasks();
        if (window.renderCalendar) window.renderCalendar();
        if (window.loadCalendarTasks) window.loadCalendarTasks();
        if (window.loadStreaks) window.loadStreaks();
        if (window.loadAnalytics) window.loadAnalytics();
        if (window.loadHistory) window.loadHistory();
        if (window.showToast) window.showToast(data.reply, 'success');
      }

    } catch (err) {
      removeLoadingMessage(loadingId);
      appendMessage(`Sorry, I couldn't complete that command: ${err.message}`, 'assistant');
    }
  }

  function appendMessage(text, sender) {
    const chatBody = document.getElementById('ai-chat-body');
    if (!chatBody) return;

    const msg = document.createElement('div');
    msg.className = `ai-msg ai-msg-${sender}`;

    const icon = sender === 'assistant' ? '<i class="fa-solid fa-sparkles"></i>' : '<i class="fa-solid fa-user"></i>';

    msg.innerHTML = `
      <div class="ai-avatar">${icon}</div>
      <div class="ai-bubble">${escapeHtml(text)}</div>
    `;

    chatBody.appendChild(msg);
    chatBody.scrollTop = chatBody.scrollHeight;
  }

  function appendLoadingMessage(id) {
    const chatBody = document.getElementById('ai-chat-body');
    if (!chatBody) return;

    const msg = document.createElement('div');
    msg.id = id;
    msg.className = 'ai-msg ai-msg-assistant';
    msg.innerHTML = `
      <div class="ai-avatar"><i class="fa-solid fa-sparkles"></i></div>
      <div class="ai-bubble" style="color: var(--text-dim); display: flex; align-items: center; gap: 8px;">
        <i class="fa-solid fa-spinner fa-spin"></i> Processing command...
      </div>
    `;
    chatBody.appendChild(msg);
    chatBody.scrollTop = chatBody.scrollHeight;
  }

  function removeLoadingMessage(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
  }

  function appendAssistantReply(data) {
    const chatBody = document.getElementById('ai-chat-body');
    if (!chatBody) return;

    const msg = document.createElement('div');
    msg.className = 'ai-msg ai-msg-assistant';

    let taskCardsHtml = '';
    if (data.tasks && data.tasks.length > 0 && data.action === 'created_tasks') {
      taskCardsHtml = data.tasks.map(t => {
        const prio = (t.priority || 'Medium').toLowerCase();
        const timeFormatted = t.start_time ? `${t.start_time}${t.end_time ? ' - ' + t.end_time : ''}` : 'Anytime';
        return `
          <div class="ai-task-card-pill">
            <div class="ai-task-pill-info">
              <span class="ai-task-pill-title">${escapeHtml(t.title)}</span>
              <span class="ai-task-pill-meta">
                <span class="badge-subject">${escapeHtml(t.category || 'Personal')}</span>
                <span class="badge-prio badge-prio-${prio}">${escapeHtml(t.priority || 'Medium')}</span>
                <span><i class="fa-regular fa-clock"></i> ${timeFormatted}</span>
                <span><i class="fa-regular fa-calendar"></i> ${t.task_date || 'Today'}</span>
              </span>
            </div>
            <i class="fa-solid fa-circle-check" style="color: var(--cyan-400); font-size: 1.1rem;"></i>
          </div>
        `;
      }).join('');
    }

    msg.innerHTML = `
      <div class="ai-avatar"><i class="fa-solid fa-sparkles"></i></div>
      <div class="ai-bubble">
        <div>${escapeHtml(data.reply)}</div>
        ${taskCardsHtml}
      </div>
    `;

    chatBody.appendChild(msg);
    chatBody.scrollTop = chatBody.scrollHeight;
  }

  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  // Expose global helper
  window.airaAI = {
    executeAICommand,
    openAIDrawer,
    closeAIDrawer
  };
})();

