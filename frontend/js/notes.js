// AIRA — Notes & Knowledge Vault Controller
(function () {
  let allNotes = [];

  async function loadNotes() {
    try {
      const q = document.getElementById('note-search').value.trim();
      const cat = document.getElementById('note-filter-cat').value;
      const res = await fetch(`/api/notes?search=${encodeURIComponent(q)}&category=${encodeURIComponent(cat)}`);
      if (!res.ok) throw new Error('Failed to load notes');
      allNotes = await res.json();
      const grid = document.getElementById('notes-grid');
      if (!allNotes.length) {
        grid.innerHTML = `<div class="glass-panel" style="grid-column:1/-1; text-align:center; padding:42px; color:var(--text-muted);">No notes found. Click <strong>Add Note</strong> to create one!</div>`;
        return;
      }
      grid.innerHTML = allNotes.map(n => `
        <div class="glass-panel note-card ${n.is_pinned ? 'pinned' : ''}">
          <div class="note-head">
            <div class="note-title">${n.is_pinned ? '<i class="fa-solid fa-thumbtack" style="color:var(--cyan-400); margin-right:6px;"></i>' : ''}${n.title}</div>
            <div style="display:flex; gap:6px;">
              <button class="action-btn" onclick="togglePin('${n.id}', ${n.is_pinned})" title="Pin"><i class="fa-solid fa-thumbtack"></i></button>
              <button class="action-btn" onclick="editNote('${n.id}')" title="Edit"><i class="fa-solid fa-pen"></i></button>
              <button class="action-btn" onclick="deleteNote('${n.id}')" title="Delete"><i class="fa-solid fa-trash-can"></i></button>
            </div>
          </div>
          <div class="note-content">${n.content || '<em style="color:var(--text-dim);">Empty note</em>'}</div>
          <div class="note-foot">
            <span class="badge-subject">${n.category}</span>
            <span>${(n.updated_at || '').slice(0, 10)}</span>
          </div>
        </div>
      `).join('');
    } catch (err) {
      console.error('Failed to load notes:', err);
      if (typeof showToast === 'function') showToast('Failed to load notes', 'error');
    }
  }

  window.togglePin = async (id, cur) => {
    try {
      await fetch(`/api/notes/${id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_pinned: cur ? 0 : 1 })
      });
      loadNotes();
    } catch (err) {
      console.error('Failed to toggle note pin:', err);
    }
  };

  window.editNote = (id) => {
    const n = allNotes.find(x => x.id === id);
    if (!n) return;
    document.getElementById('note-id').value = n.id;
    document.getElementById('note-title').value = n.title;
    document.getElementById('note-cat').value = n.category;
    document.getElementById('note-pinned').checked = !!n.is_pinned;
    document.getElementById('note-content').value = n.content || '';
    document.getElementById('note-modal-title').innerHTML = '<i class="fa-solid fa-pen" style="color: var(--cyan-400);"></i> Edit Note';
    document.getElementById('note-modal').classList.add('active');
  };

  window.deleteNote = async (id) => {
    if (!confirm('Delete this note?')) return;
    try {
      await fetch(`/api/notes/${id}`, { method: 'DELETE' });
      loadNotes();
    } catch (err) {
      console.error('Failed to delete note:', err);
    }
  };

  document.addEventListener('DOMContentLoaded', () => {
    const modal = document.getElementById('note-modal');
    const openNew = () => {
      document.getElementById('note-form').reset();
      document.getElementById('note-id').value = '';
      document.getElementById('note-modal-title').innerHTML = '<i class="fa-regular fa-note-sticky" style="color: var(--cyan-400);"></i> New Note';
      modal?.classList.add('active');
    };
    const closeModal = () => modal?.classList.remove('active');

    document.getElementById('open-note-modal-btn')?.addEventListener('click', openNew);
    document.getElementById('hero-add-note-btn')?.addEventListener('click', openNew);
    document.getElementById('note-modal-close')?.addEventListener('click', closeModal);
    document.getElementById('note-modal-cancel')?.addEventListener('click', closeModal);
    document.getElementById('note-search')?.addEventListener('input', loadNotes);
    document.getElementById('note-filter-cat')?.addEventListener('change', loadNotes);

    document.getElementById('note-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const id = document.getElementById('note-id').value;
      const payload = {
        title: document.getElementById('note-title').value,
        category: document.getElementById('note-cat').value,
        is_pinned: document.getElementById('note-pinned').checked ? 1 : 0,
        content: document.getElementById('note-content').value
      };
      try {
        await fetch(id ? `/api/notes/${id}` : '/api/notes', {
          method: id ? 'PUT' : 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        closeModal();
        loadNotes();
      } catch (err) {
        console.error('Failed to save note:', err);
      }
    });

    loadNotes();
  });
})();
