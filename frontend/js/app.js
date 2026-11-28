/* ==========================================================================
   Rover Frontend Application
   Pure audio streaming with yt-dlp backend integration
   ========================================================================== */

/* ======================= TRACK CACHE & INITIAL DATA ======================= */
const API_BASE = (
  window.ROVER_BACKEND_URL ||
  localStorage.getItem('rover_backend_url') ||
  ''
).replace(/\/+$/, '');

window.setRoverBackend = function(url) {
  if (url) {
    localStorage.setItem('rover_backend_url', url);
  } else {
    localStorage.removeItem('rover_backend_url');
  }
  window.location.reload();
};

const INITIAL_SONGS = [
  { id: 'u9raS7-NisU', title: 'Daylight', artist: 'Taylor Swift', album: 'Lover', duration: 293, c1: '#f8d49d', c2: '#f5b5c5', thumbnail: 'https://i.ytimg.com/vi/u9raS7-NisU/hqdefault.jpg', lyrics: [] },
  { id: 'r8lNH6M0t_8', title: 'Hujan Bulan Juni', artist: 'Sapardi Djoko Damono', album: 'Puisi & Musik', duration: 228, c1: '#a18cd1', c2: '#fbc2eb', thumbnail: 'https://i.ytimg.com/vi/r8lNH6M0t_8/hqdefault.jpg', lyrics: [] },
  { id: 'MoN9ql6Yymw', title: 'Daylight', artist: 'David Kushner', album: 'Daylight', duration: 230, c1: '#ffecd2', c2: '#fcb69f', thumbnail: 'https://i.ytimg.com/vi/MoN9ql6Yymw/hqdefault.jpg', lyrics: [] },
  { id: 'HkAB1Gavw1Y', title: 'Daylight (Lyric Video)', artist: 'Taylor Swift', album: 'Lover', duration: 290, c1: '#f6d365', c2: '#fda085', thumbnail: 'https://i.ytimg.com/vi/HkAB1Gavw1Y/hqdefault.jpg', lyrics: [] },
  { id: '78q2G35JzTo', title: 'Lagu Pop Viral Terbaru', artist: 'Hits Indonesia', album: 'Trending', duration: 215, c1: '#84fab0', c2: '#8fd3f4', thumbnail: 'https://i.ytimg.com/vi/78q2G35JzTo/hqdefault.jpg', lyrics: [] },
  { id: '_jThXAkPPrc', title: 'Top Hits Indonesia', artist: 'Akustik Santai', album: 'Pilihan Terbaik', duration: 240, c1: '#a1c4fd', c2: '#c2e9fb', thumbnail: 'https://i.ytimg.com/vi/_jThXAkPPrc/hqdefault.jpg', lyrics: [] },
];

const trackCache = new Map();
INITIAL_SONGS.forEach((song) => {
  trackCache.set(String(song.id), song);
});

function getSongList() {
  return Array.from(trackCache.values());
}

function byId(id) {
  if (id == null) return null;
  const strId = String(id);
  return trackCache.get(strId) || null;
}

/* ======================= STATE ======================= */
let storedPlaylists = [];
try {
  storedPlaylists = JSON.parse(localStorage.getItem('rover-playlists') || localStorage.getItem('musicku-playlists') || '[]');
  if (!Array.isArray(storedPlaylists)) storedPlaylists = [];
} catch (_) {
  storedPlaylists = [];
}

const state = {
  liked: new Set(),
  saved: new Set(),
  history: [],
  currentId: 'u9raS7-NisU',
  playing: false,
  progress: 0,
  queue: INITIAL_SONGS.map((s) => String(s.id)),
  queuePosition: 0,
  customQueue: false,
  shuffle: false,
  repeat: false,
  view: 'home',
  searchQuery: '',
  searchResults: [],
  discoverTracks: INITIAL_SONGS.map((s) => String(s.id)),
  playlists: storedPlaylists,
  activePlaylistId: null,
};

const CLIENT_ID_KEY = 'rover-client-id';
let stateRevision = 0;
let stateSaveQueue = Promise.resolve();

/* ======================= AUDIO ENGINE ======================= */
const audio = new Audio();
audio.preload = 'auto';

audio.addEventListener('timeupdate', () => {
  if (!state.playing) return;
  state.progress = audio.currentTime || 0;
  updateProgressUI();
});

audio.addEventListener('durationchange', () => {
  const song = byId(state.currentId);
  if (song && audio.duration && !isNaN(audio.duration) && isFinite(audio.duration)) {
    song.duration = Math.floor(audio.duration);
    $('#durTime').textContent = fmt(song.duration);
  }
});

audio.addEventListener('play', () => {
  state.playing = true;
  renderPlayerBar();
  updatePlayButtons();
});

audio.addEventListener('pause', () => {
  state.playing = false;
  renderPlayerBar();
  updatePlayButtons();
});

audio.addEventListener('ended', () => {
  if (state.repeat) {
    audio.currentTime = 0;
    audio.play().catch(console.warn);
  } else {
    nextSong(true);
  }
});

audio.addEventListener('error', (e) => {
  console.error('[Audio Playback Error]', e);
  setBackendStatus('Gagal memuat streaming lagu. Coba pilih lagu lain.', true);
  state.playing = false;
  renderPlayerBar();
  updatePlayButtons();
});

/* ======================= BACKEND CLIENT & PERSISTENCE ======================= */
function getClientId() {
  let clientId = localStorage.getItem(CLIENT_ID_KEY);
  if (!clientId) {
    clientId = (window.crypto && crypto.randomUUID)
      ? crypto.randomUUID()
      : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
          const r = (Math.random() * 16) | 0;
          return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16);
        });
    localStorage.setItem(CLIENT_ID_KEY, clientId);
  }
  return clientId;
}

function setBackendStatus(message, failed = false) {
  const el = $('#backendStatus');
  if (!el) return;
  el.textContent = message;
  el.classList.toggle('failed', failed);
}

function currentSavedState() {
  return {
    liked: [...state.liked],
    saved: [...state.saved],
    history: state.history.slice(0, 50),
    playlists: state.playlists,
  };
}

function persistState() {
  stateRevision += 1;
  const currentRevision = stateRevision;
  const payload = currentSavedState();

  stateSaveQueue = stateSaveQueue
    .then(async () => {
      const response = await fetch(`${API_BASE}/api/state`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          'X-Rover-Client': getClientId(),
        },
        body: JSON.stringify(payload),
      });

      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.error || `HTTP ${response.status}`);
      if (currentRevision === stateRevision) {
        setBackendStatus('Tersimpan di server.');
      }
    })
    .catch((error) => {
      console.warn('Gagal menyimpan data ke backend:', error);
      setBackendStatus('Penyimpanan lokal aktif (offline).', true);
    });
}

async function loadBackendState() {
  try {
    setBackendStatus('Sinkronisasi data...');

    // 1. Fetch dynamic random music from YouTube for Home view
    fetch(`${API_BASE}/api/discover`)
      .then((r) => r.json())
      .then((data) => {
        if (data.tracks && Array.isArray(data.tracks) && data.tracks.length > 0) {
          data.tracks.forEach((track) => trackCache.set(String(track.id), track));
          state.discoverTracks = data.tracks.map((t) => String(t.id));
          if (!state.currentId || !trackCache.has(state.currentId) || state.currentId.length < 11) {
            state.currentId = state.discoverTracks[0];
          }
          if (state.queue.length <= 6) {
            state.queue = [...state.discoverTracks];
          }
          render();
        }
      })
      .catch(console.warn);

    // 2. Fetch cached tracks to hydrate cache
    fetch(`${API_BASE}/api/tracks`)
      .then((r) => r.json())
      .then((data) => {
        if (data.tracks && Array.isArray(data.tracks)) {
          data.tracks.forEach((track) => {
            if (track.id && String(track.id).length >= 11) {
              trackCache.set(String(track.id), track);
            }
          });
          render();
        }
      })
      .catch(console.warn);

    // 3. Fetch browser state (sanitizing any legacy dummy IDs)
    const revisionAtStart = stateRevision;
    const response = await fetch(`${API_BASE}/api/state`, {
      headers: { 'X-Rover-Client': getClientId() },
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.error || `HTTP ${response.status}`);

    if (stateRevision === revisionAtStart && result.state) {
      state.liked = new Set(result.state.liked.map(String).filter((id) => id.length >= 11));
      state.saved = new Set(result.state.saved.map(String).filter((id) => id.length >= 11));
      state.history = result.state.history.map(String).filter((id) => id.length >= 11);
      if (Array.isArray(result.state.playlists)) {
        state.playlists = result.state.playlists;
      }
    }
    render();
    if (!result.state && stateRevision === revisionAtStart) persistState();
    else setBackendStatus('Terhubung ke backend.');
  } catch (error) {
    console.warn('Gagal memuat data dari backend:', error);
    setBackendStatus('Mode lokal (Backend tidak terjangkau).', true);
  }
}

/* ======================= HELPER FUNCTIONS ======================= */
const $ = (sel) => document.querySelector(sel);

const fmt = (sec) => {
  if (sec == null || isNaN(sec) || !isFinite(sec)) return '0:00';
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, '0')}`;
};

const gradient = (song) => {
  const c1 = song?.c1 || '#a1c4fd';
  const c2 = song?.c2 || '#c2e9fb';
  return `linear-gradient(135deg, ${c1}, ${c2})`;
};

function updateMediaSession(song) {
  if (!('mediaSession' in navigator) || !song) return;
  navigator.mediaSession.metadata = new MediaMetadata({
    title: song.title,
    artist: song.artist,
    album: song.album || 'Rover',
    artwork: song.thumbnail ? [{ src: song.thumbnail, sizes: '512x512', type: 'image/jpeg' }] : [],
  });

  navigator.mediaSession.setActionHandler('play', () => togglePlay());
  navigator.mediaSession.setActionHandler('pause', () => togglePlay());
  navigator.mediaSession.setActionHandler('previoustrack', () => prevSong());
  navigator.mediaSession.setActionHandler('nexttrack', () => nextSong());
}

/* ======================= RENDER FUNCTIONS ======================= */
function render() {
  renderNav();
  renderViews();
  renderTopbar();
  renderHero();
  renderFrequentArtists();
  renderHistory();
  renderList('#likedList', [...state.liked], 'liked');
  const activePlaylist = state.playlists.find((p) => p.id === state.activePlaylistId);
  renderList('#savedList', activePlaylist ? [...activePlaylist.songIds] : [...state.saved], 'saved');
  renderPlaylists();
  renderSearch();
  renderQueue();
  renderPlayerBar();
  renderCounts();
  triggerAnimations();
}

function renderNav() {
  document.querySelectorAll('.dock-item').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.nav === state.view && !state.searchQuery.trim());
  });
}

function renderViews() {
  const searching = state.searchQuery.trim().length > 0;
  document.querySelectorAll('.view').forEach((v) => v.classList.add('hidden'));

  if (searching) {
    $('#searchView').classList.remove('hidden');
    return;
  }
  if (state.view === 'home') $('#homeView').classList.remove('hidden');
  else if (state.view === 'liked') $('#likedView').classList.remove('hidden');
  else if (state.view === 'saved') $('#savedView').classList.remove('hidden');
}

function renderTopbar() {
  const q = state.searchQuery.trim();
  if (q) {
    $('#pageTitle').textContent = 'Pencarian';
    $('#pageSub').textContent = `Hasil untuk “${q}”`;
    return;
  }
  const map = {
    home:  ['Rover', 'Nikmati koleksi musik favoritmu.'],
    liked: ['Lagu Disukai', 'Semua lagu yang kamu sukai.'],
    saved: ['Lagu Disimpan', 'Koleksi lagu yang kamu simpan.'],
  };
  const [title, sub] = map[state.view] || map.home;
  $('#pageTitle').textContent = title;
  $('#pageSub').textContent = sub;
}

function renderHero() {
  let song = byId(state.currentId);
  if (!song && getSongList().length > 0) {
    song = getSongList()[0];
    state.currentId = String(song.id);
  }
  if (!song) return;

  const coverStyle = song.thumbnail
    ? `background-image: url('${song.thumbnail}'); background-size: cover; background-position: center;`
    : `background:${gradient(song)}`;

  $('#hero').innerHTML = `
    <div class="hero-cover" style="${coverStyle}">
      ${song.thumbnail ? '' : (song.title[0] || '♪')}
    </div>
    <div class="hero-info">
      <div class="hero-tag">Sedang Diputar</div>
      <h2>${song.title}</h2>
      <p class="hero-artist">${song.artist}</p>
      <div class="hero-actions">
        <button class="btn-main" data-action="toggle-play" id="heroPlayBtn">
          ${state.playing
            ? `<svg viewBox="0 0 24 24"><path d="M6 5h4v14H6zM14 5h4v14h-4z"/></svg> Jeda`
            : `<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg> Putar`}
        </button>
        <button class="btn-ghost ${state.liked.has(String(song.id)) ? 'active' : ''}"
                data-action="like" data-id="${song.id}" title="Sukai">
          <svg viewBox="0 0 24 24"><path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/></svg>
        </button>
        <button class="btn-ghost ${state.saved.has(String(song.id)) ? 'active' : ''}"
                data-action="save" data-id="${song.id}" title="Simpan">
          <svg viewBox="0 0 24 24"><path d="M17 3H7c-1.1 0-2 .9-2 2v16l7-4 7 4V5c0-1.1-.9-2-2-2z"/></svg>
        </button>
      </div>
    </div>
    <div class="hero-lyrics" aria-live="polite">
      <span class="hero-lyrics-label">Lirik</span>
      <div class="hero-lyrics-line" id="heroLyricsLine">${state.playing ? 'Memutar audio...' : 'Tekan putar untuk memulai'}</div>
    </div>`;
}

function trackHTML(id) {
  const song = byId(id);
  if (!song) return '';

  const strId = String(id);
  const isActive = String(state.currentId) === strId;
  const isLiked = state.liked.has(strId);
  const isSaved = state.saved.has(strId);

  const coverStyle = song.thumbnail
    ? `background-image: url('${song.thumbnail}'); background-size: cover; background-position: center;`
    : `background:${gradient(song)}`;

  return `
    <div class="track ${isActive ? 'active' : ''}" data-action="play" data-id="${song.id}">
      <div class="track-cover" style="${coverStyle}">
        ${song.thumbnail ? '' : (song.title[0] || '♪')}
      </div>
      <div class="track-info">
        <div class="track-title">${song.title}</div>
        <div class="track-artist">${song.artist}</div>
      </div>
      <div class="track-dur eq-wrap">
        ${isActive
          ? `<div class="eq ${state.playing ? '' : 'paused'}"><span></span><span></span><span></span><span></span></div>`
          : (song.duration ? fmt(song.duration) : '—')}
      </div>
      <button class="icon-btn ${isLiked ? 'liked' : ''}" data-action="like" data-id="${song.id}" title="Sukai">
        <svg viewBox="0 0 24 24"><path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/></svg>
      </button>
      <button class="icon-btn ${isSaved ? 'saved' : ''}" data-action="save" data-id="${song.id}" title="Simpan">
        <svg viewBox="0 0 24 24"><path d="M17 3H7c-1.1 0-2 .9-2 2v16l7-4 7 4V5c0-1.1-.9-2-2-2z"/></svg>
      </button>
      <button class="icon-btn queue-add" data-action="enqueue" data-id="${song.id}" title="Tambahkan ke antrean" aria-label="Tambahkan ${song.title} ke antrean">
        <svg viewBox="0 0 24 24"><path d="M3 5h12v2H3zm0 6h12v2H3zm0 6h8v2H3zm14-5v3h-3v2h3v3h2v-3h3v-2h-3v-3z"/></svg>
      </button>
    </div>`;
}

function renderList(selector, ids, type) {
  const el = $(selector);
  if (!el) return;

  if (ids.length === 0) {
    el.innerHTML = `<p class="empty">${
      type === 'liked'
        ? 'Belum ada lagu yang disukai.'
        : 'Belum ada lagu yang disimpan.'
    }</p>`;
    return;
  }
  el.innerHTML = ids.map(trackHTML).join('');
}

function renderHistory() {
  const el = $('#historyList');
  if (!el) return;
  const listToRender = (state.history.length > 0)
    ? state.history
    : (state.discoverTracks && state.discoverTracks.length > 0 ? state.discoverTracks : []);

  if (listToRender.length === 0) {
    el.innerHTML = `<p class="empty">Sedang memuat musik acak dari YouTube...</p>`;
    return;
  }
  const countEl = $('#historyCount');
  if (countEl) {
    countEl.textContent = state.history.length > 0
      ? `${state.history.length} lagu`
      : `${listToRender.length} lagu acak`;
  }
  el.innerHTML = listToRender.map(trackHTML).join('');
}

function renderFrequentArtists() {
  const el = $('#artistList');
  if (!el) return;
  const counts = new Map();

  const sourceList = (state.history.length > 0)
    ? state.history
    : (state.discoverTracks && state.discoverTracks.length > 0 ? state.discoverTracks : []);

  sourceList.forEach((id) => {
    const song = byId(id);
    if (song && song.artist) {
      counts.set(song.artist, (counts.get(song.artist) || 0) + 1);
    }
  });

  const frequentArtists = [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 4);

  if (frequentArtists.length === 0) {
    el.innerHTML = `<p class="empty">Memuat artis...</p>`;
    return;
  }

  el.innerHTML = frequentArtists.map(([artist, count]) => {
    const song = getSongList().find((s) => s.artist === artist) || { c1: '#a1c4fd', c2: '#c2e9fb' };
    return `
      <button class="artist-card" data-action="play-artist" data-artist="${artist}" title="Putar lagu ${artist}">
        <span class="artist-avatar" style="background:${gradient(song)}">${artist[0]}</span>
        <span class="artist-info">
          <span class="artist-name">${artist}</span>
          <span class="artist-count">${count} lagu</span>
        </span>
      </button>`;
  }).join('');
}

function savePlaylists() {
  localStorage.setItem('rover-playlists', JSON.stringify(state.playlists));
  persistState();
}

function renderPlaylists() {
  const grid = $('#playlistGrid');
  if (!grid) return;

  $('#playlistCount').textContent = `${state.playlists.length} playlist`;

  if (state.playlists.length === 0) {
    grid.innerHTML = `<p class="empty">Belum ada playlist. Buat playlist pertama kamu.</p>`;
    return;
  }

  grid.innerHTML = state.playlists.map((playlist) => {
    const firstSong = byId(playlist.songIds[0]) || { c1: '#f8d49d', c2: '#f5b5c5' };
    return `
      <article class="playlist-card">
        <div class="playlist-cover" style="background:${gradient(firstSong)}">${playlist.name[0].toUpperCase()}</div>
        <button class="playlist-info" data-action="open-playlist" data-playlist-id="${playlist.id}">
          <span class="playlist-name">${playlist.name}</span>
          <span class="playlist-count">${playlist.songIds.length} lagu</span>
        </button>
        <div class="playlist-actions">
          <button class="playlist-delete" data-action="edit-playlist" data-playlist-id="${playlist.id}" title="Edit playlist">✎</button>
          <button class="playlist-delete" data-action="delete-playlist" data-playlist-id="${playlist.id}" title="Hapus playlist">×</button>
        </div>
      </article>`;
  }).join('');
}

function openPlaylistEditor(editPlaylistId = null) {
  const editor = $('#playlistEditor');
  const nameInput = $('#playlistNameInput');
  const picker = $('#playlistSongPicker');
  const editing = state.playlists.find((playlist) => playlist.id === editPlaylistId);

  editor.dataset.editId = editing ? String(editing.id) : '';
  nameInput.value = editing ? editing.name : '';
  picker.innerHTML = getSongList().map((song) => `
    <label class="playlist-song-option">
      <input type="checkbox" value="${song.id}" ${editing?.songIds.map(String).includes(String(song.id)) ? 'checked' : ''} />
      <span>${song.title} — ${song.artist}</span>
    </label>`).join('');

  editor.classList.remove('hidden');
  nameInput.focus();
}

function closePlaylistEditor() {
  $('#playlistEditor').classList.add('hidden');
  $('#playlistEditor').dataset.editId = '';
  $('#playlistNameInput').value = '';
}

/* ======================= REAL YT-DLP SEARCH ======================= */
let searchDebounceTimer = null;
let searchAbortCtrl = null;

function renderSearch() {
  const q = state.searchQuery.trim();
  const list = $('#searchList');
  const countEl = $('#searchCount');
  if (!list || !countEl) return;

  if (!q) {
    state.searchResults = [];
    list.innerHTML = '';
    countEl.textContent = '0 lagu';
    return;
  }

  if (state.searchResults.length === 0) {
    countEl.textContent = 'Mencari di YouTube...';
    list.innerHTML = `<p class="empty">Sedang mencari lagu di YouTube...</p>`;
    return;
  }

  countEl.textContent = `${state.searchResults.length} lagu`;
  list.innerHTML = state.searchResults.map(trackHTML).join('');
}

function triggerRealSearch(query) {
  const q = (query || '').trim();
  if (!q) {
    state.searchResults = [];
    renderSearch();
    return;
  }

  if (searchAbortCtrl) {
    searchAbortCtrl.abort();
  }
  searchAbortCtrl = new AbortController();

  const countEl = $('#searchCount');
  const list = $('#searchList');
  if (countEl) countEl.textContent = 'Mencari di YouTube...';
  if (list) list.innerHTML = `<p class="empty">Sedang mencari lagu via YouTube...</p>`;

  fetch(`${API_BASE}/api/search?q=${encodeURIComponent(q)}&limit=20`, {
    signal: searchAbortCtrl.signal,
  })
    .then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json();
    })
    .then((data) => {
      const results = data.results || [];
      results.forEach((track) => {
        trackCache.set(String(track.id), track);
      });
      state.searchResults = results.map((t) => String(t.id));
      renderSearch();
      triggerAnimations();
    })
    .catch((err) => {
      if (err.name === 'AbortError') return;
      console.error('[Search Error]', err);
      if (list) list.innerHTML = `<p class="empty">Gagal memuat hasil pencarian. Periksa koneksi backend.</p>`;
      if (countEl) countEl.textContent = '0 lagu';
    });
}

function renderPlayerBar() {
  const song = byId(state.currentId);
  if (!song) return;

  const miniCover = $('#miniCover');
  if (miniCover) {
    if (song.thumbnail) {
      miniCover.style.backgroundImage = `url('${song.thumbnail}')`;
      miniCover.style.backgroundSize = 'cover';
      miniCover.style.backgroundPosition = 'center';
      miniCover.textContent = '';
    } else {
      miniCover.style.backgroundImage = 'none';
      miniCover.style.background = gradient(song);
      miniCover.textContent = song.title[0] || '♪';
    }
  }

  $('#pTitle').textContent = song.title;
  $('#pArtist').textContent = song.artist;
  $('#durTime').textContent = song.duration ? fmt(song.duration) : '—';

  updatePlayButtons();

  $('#barLikeBtn').classList.toggle('liked', state.liked.has(String(song.id)));
  $('#shuffleBtn').classList.toggle('on', state.shuffle);
  $('#repeatBtn').classList.toggle('on', state.repeat);
  $('#repeatBtn').title = state.repeat ? 'Matikan ulangi lagu' : 'Ulangi lagu';
  $('#repeatBtn').setAttribute('aria-pressed', String(state.repeat));
  $('#queueBtn').classList.toggle('on', !$('#queuePanel').classList.contains('hidden'));
  $('#queueBtn').setAttribute('aria-expanded', String(!$('#queuePanel').classList.contains('hidden')));

  updateProgressUI();
}

function updatePlayButtons() {
  const icon = state.playing
    ? '<path d="M6 5h4v14H6zM14 5h4v14h-4z"/>'
    : '<path d="M8 5v14l11-7z"/>';
  $('#playIcon').innerHTML = icon;

  const heroPlay = $('#heroPlayBtn');
  if (heroPlay) {
    heroPlay.innerHTML = state.playing
      ? `<svg viewBox="0 0 24 24"><path d="M6 5h4v14H6zM14 5h4v14h-4z"/></svg> Jeda`
      : `<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg> Putar`;
  }

  // Update animated EQ bars in lists
  document.querySelectorAll('.track.active .eq').forEach((eq) => {
    eq.classList.toggle('paused', !state.playing);
  });
}

function renderQueue() {
  const currentSong = byId(state.currentId);
  const queueList = $('#queueList');
  if (!currentSong || !queueList) return;

  const upcoming = state.queue.slice(state.queuePosition + 1);
  queueList.innerHTML = `
    <div class="queue-current">
      <div class="queue-current-label">Sedang diputar</div>
      <div class="queue-song">
        <div class="queue-song-title">${currentSong.title}</div>
        <div class="queue-song-artist">${currentSong.artist}</div>
      </div>
    </div>
    ${upcoming.length
      ? upcoming.map((id, offset) => {
        const song = byId(id);
        const queueIndex = state.queuePosition + offset + 1;
        if (!song) return '';
        return `
          <div class="queue-item">
            <div class="queue-song">
              <div class="queue-song-title">${song.title}</div>
              <div class="queue-song-artist">${song.artist}</div>
            </div>
            <button class="queue-remove" type="button" data-action="queue-remove" data-index="${queueIndex}" aria-label="Hapus ${song.title} dari antrean">×</button>
          </div>`;
      }).join('')
      : '<div class="queue-empty">Belum ada lagu berikutnya di antrean.</div>'}
  `;
}

function updateProgressUI() {
  const song = byId(state.currentId);
  if (!song) return;
  const dur = (audio.duration && !isNaN(audio.duration) && isFinite(audio.duration))
    ? audio.duration
    : (song.duration || 0);

  const pct = dur > 0 ? Math.min(100, (state.progress / dur) * 100) : 0;
  $('#progressFill').style.width = pct + '%';
  $('#curTime').textContent = fmt(state.progress);
  updateLyrics(song);
}

function updateLyrics(song) {
  const lyricsLine = $('#heroLyricsLine');
  if (!lyricsLine) return;

  if (!state.playing) {
    lyricsLine.textContent = 'Jeda — Tekan putar untuk melanjutkan';
    return;
  }

  const lyrics = song.lyrics || [];
  if (!lyrics.length) {
    lyricsLine.textContent = 'Memutar audio langsung dari YouTube...';
    return;
  }

  let current = lyrics[0]?.[1] || 'Lirik sedang tidak tersedia';
  for (const [time, text] of lyrics) {
    if (state.progress >= time) current = text;
    else break;
  }
  lyricsLine.textContent = current;
}

function renderCounts() {
  $('#likedCount').textContent = state.liked.size + ' lagu';
  const activePlaylist = state.playlists.find((playlist) => playlist.id === state.activePlaylistId);
  $('#savedTitle').textContent = activePlaylist ? activePlaylist.name : 'Lagu Disimpan';
  $('#savedCount').textContent = activePlaylist
    ? activePlaylist.songIds.length + ' lagu'
    : state.saved.size + ' lagu';
}

function addToHistory(id) {
  const strId = String(id);
  state.history = [strId, ...state.history.filter((item) => item !== strId)].slice(0, 50);
  persistState();
}

function addToQueue(id) {
  const strId = String(id);
  state.queue.push(strId);
  renderQueue();
  setBackendStatus(`Ditambahkan ke antrean: ${byId(id)?.title || ''}`);
  setTimeout(() => setBackendStatus('Terhubung ke backend.'), 2000);
}

function removeFromQueue(index) {
  state.queue.splice(index, 1);
  if (index < state.queuePosition) state.queuePosition -= 1;
  renderQueue();
}

function clearQueue() {
  state.queue = [String(state.currentId)];
  state.queuePosition = 0;
  renderQueue();
}

function toggleQueuePanel() {
  const panel = $('#queuePanel');
  const willShow = panel.classList.contains('hidden');
  panel.classList.toggle('hidden', !willShow);
  $('#queueBtn').classList.toggle('on', willShow);
  $('#queueBtn').setAttribute('aria-expanded', String(willShow));
}

/* ======================= PLAYBACK CONTROLS ======================= */
function playSong(id, queue) {
  const strId = String(id);
  if (queue) state.queue = queue.map(String);
  const queueIndex = state.queue.indexOf(strId);
  state.queuePosition = queueIndex >= 0 ? queueIndex : 0;
  state.customQueue = false;
  addToHistory(strId);

  const prevId = state.currentId;
  state.currentId = strId;
  state.progress = 0;
  state.playing = true;

  const song = byId(strId);
  updateMediaSession(song);
  render();

  // Play audio stream
  const targetSrc = `${API_BASE}/api/stream/${strId}`;
  if (!audio.src || !audio.src.endsWith(targetSrc) || prevId !== strId) {
    audio.src = targetSrc;
    audio.currentTime = 0;
  }
  audio.volume = Number($('#volume').value) / 100;
  audio.play().catch((err) => {
    console.warn('[Audio play interrupted]', err);
  });
}

function togglePlay() {
  if (state.currentId == null) {
    if (state.queue.length) playSong(state.queue[0]);
    return;
  }

  state.playing = !state.playing;
  renderPlayerBar();
  updatePlayButtons();

  if (state.playing) {
    const targetSrc = `${API_BASE}/api/stream/${state.currentId}`;
    if (!audio.src || !audio.src.endsWith(targetSrc)) {
      audio.src = targetSrc;
    }
    audio.play().catch(console.warn);
  } else {
    audio.pause();
  }
}

function nextSong(auto = false) {
  const q = state.queue.length ? state.queue : getSongList().map((s) => String(s.id));
  if (!q.length) return;

  let idx;
  if (state.customQueue && !state.shuffle) {
    idx = state.queuePosition + 1;
    if (idx >= q.length) {
      if (!auto) return;
      state.playing = false;
      audio.pause();
      render();
      return;
    }
  } else {
    idx = state.shuffle
      ? Math.floor(Math.random() * q.length)
      : (state.queuePosition + 1) % q.length;
  }

  playSong(q[idx]);
}

function prevSong() {
  const q = state.queue.length ? state.queue : getSongList().map((s) => String(s.id));
  if (!q.length) return;

  // If already playing more than 3s, restart current song
  if (audio.currentTime > 3) {
    audio.currentTime = 0;
    state.progress = 0;
    updateProgressUI();
    return;
  }

  const idx = state.customQueue
    ? Math.max(0, state.queuePosition - 1)
    : (state.queuePosition - 1 + q.length) % q.length;

  playSong(q[idx]);
}

function toggleLike(id) {
  const strId = String(id);
  state.liked.has(strId) ? state.liked.delete(strId) : state.liked.add(strId);
  persistState();
  render();
}

function toggleSave(id) {
  const strId = String(id);
  state.saved.has(strId) ? state.saved.delete(strId) : state.saved.add(strId);
  persistState();
  render();
}

/* ======================= EVENT LISTENERS ======================= */
document.addEventListener('click', (e) => {
  const target = e.target.closest('[data-action]');
  if (!target) return;

  const action = target.dataset.action;
  const id = target.dataset.id ? String(target.dataset.id) : null;

  if (action === 'like')   { e.stopPropagation(); toggleLike(id); return; }
  if (action === 'save')   { e.stopPropagation(); toggleSave(id); return; }
  if (action === 'enqueue') { e.stopPropagation(); addToQueue(id); return; }
  if (action === 'queue-remove') {
    e.stopPropagation();
    removeFromQueue(Number(target.dataset.index));
    return;
  }
  if (action === 'toggle-queue') {
    e.stopPropagation();
    toggleQueuePanel();
    return;
  }
  if (action === 'toggle-play') { togglePlay(); return; }
  if (action === 'open-playlist') {
    const playlistId = Number(target.dataset.playlistId);
    const playlist = state.playlists.find((item) => item.id === playlistId);
    if (!playlist || playlist.songIds.length === 0) return;
    state.activePlaylistId = playlistId;
    state.queue = [...playlist.songIds.map(String)];
    playSong(playlist.songIds[0], state.queue);
    return;
  }
  if (action === 'edit-playlist') {
    e.stopPropagation();
    openPlaylistEditor(Number(target.dataset.playlistId));
    return;
  }
  if (action === 'delete-playlist') {
    e.stopPropagation();
    const playlistId = Number(target.dataset.playlistId);
    state.playlists = state.playlists.filter((item) => item.id !== playlistId);
    if (state.activePlaylistId === playlistId) state.activePlaylistId = null;
    savePlaylists();
    render();
    return;
  }
  if (action === 'play-artist') {
    const artist = target.dataset.artist;
    const artistSongs = getSongList().filter((song) => song.artist === artist);
    if (artistSongs.length) {
      const queue = artistSongs.map((song) => String(song.id));
      playSong(queue[0], queue);
    }
    return;
  }

  if (action === 'play') {
    let queue;
    if (target.closest('#historyList'))      queue = [...state.history];
    else if (target.closest('#likedList'))   queue = [...state.liked];
    else if (target.closest('#savedList')) {
      const activePlaylist = state.playlists.find((playlist) => playlist.id === state.activePlaylistId);
      queue = activePlaylist ? [...activePlaylist.songIds.map(String)] : [...state.saved];
    }
    else if (target.closest('#searchList'))  queue = [...state.searchResults];
    else                                     queue = getSongList().map((s) => String(s.id));
    playSong(id, queue);
  }
});

$('#openPlaylistEditor').addEventListener('click', () => openPlaylistEditor());
$('#cancelPlaylist').addEventListener('click', closePlaylistEditor);
$('#savePlaylist').addEventListener('click', () => {
  const name = $('#playlistNameInput').value.trim();
  if (!name) {
    $('#playlistNameInput').focus();
    return;
  }

  const songIds = [...$('#playlistSongPicker').querySelectorAll('input:checked')]
    .map((input) => String(input.value));
  const editId = Number($('#playlistEditor').dataset.editId);

  if (editId) {
    const playlist = state.playlists.find((item) => item.id === editId);
    if (playlist) {
      playlist.name = name;
      playlist.songIds = songIds;
    }
  } else {
    state.playlists.push({
      id: Date.now(),
      name,
      songIds,
    });
  }

  savePlaylists();
  closePlaylistEditor();
  render();
});

document.querySelectorAll('.dock-item').forEach((btn) => {
  btn.addEventListener('click', () => {
    if (!btn.dataset.nav) return;

    state.view = btn.dataset.nav;
    state.searchQuery = '';
    const input = $('#searchInput');
    input.value = '';
    $('#searchWrap').classList.remove('has-text');
    render();
  });
});

$('#searchInput').addEventListener('input', (e) => {
  state.searchQuery = e.target.value;
  $('#searchWrap').classList.toggle('has-text', e.target.value.length > 0);
  renderViews();
  renderTopbar();

  clearTimeout(searchDebounceTimer);
  if (e.target.value.trim().length > 0) {
    searchDebounceTimer = setTimeout(() => {
      triggerRealSearch(e.target.value);
    }, 450);
  } else {
    state.searchResults = [];
    render();
  }
});

$('#searchClear').addEventListener('click', () => {
  const input = $('#searchInput');
  input.value = '';
  state.searchQuery = '';
  state.searchResults = [];
  $('#searchWrap').classList.remove('has-text');
  render();
  input.focus();
});

$('#playBtn').addEventListener('click', togglePlay);
$('#nextBtn').addEventListener('click', () => nextSong());
$('#prevBtn').addEventListener('click', prevSong);
$('#barLikeBtn').addEventListener('click', () => toggleLike(state.currentId));
$('#shuffleBtn').addEventListener('click', () => { state.shuffle = !state.shuffle; render(); });
$('#repeatBtn').addEventListener('click', () => { state.repeat = !state.repeat; render(); });
$('#queueBtn').addEventListener('click', toggleQueuePanel);
$('#clearQueueBtn').addEventListener('click', clearQueue);

$('#progress').addEventListener('click', (e) => {
  const song = byId(state.currentId);
  if (!song) return;
  const rect = e.currentTarget.getBoundingClientRect();
  const ratio = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
  const dur = (audio.duration && !isNaN(audio.duration) && isFinite(audio.duration))
    ? audio.duration
    : (song.duration || 0);

  state.progress = ratio * dur;
  audio.currentTime = state.progress;
  updateProgressUI();
});

$('#volume').addEventListener('input', (e) => {
  const val = Number(e.target.value);
  e.target.style.background =
    `linear-gradient(90deg, #fff ${val}%, rgba(0,0,0,0.2) ${val}%)`;
  audio.volume = val / 100;
});

const statusBadge = $('#backendStatus');
if (statusBadge) {
  statusBadge.style.cursor = 'pointer';
  statusBadge.title = 'Klik untuk mengatur Server Backend (VPS / Local)';
  statusBadge.addEventListener('click', () => {
    const current = localStorage.getItem('rover_backend_url') || '';
    const input = prompt('Atur URL Backend Rover (contoh: http://123.45.67.89:2223 atau kosongkan untuk default host):', current);
    if (input !== null) {
      window.setRoverBackend(input.trim());
    }
  });
}

document.addEventListener('keydown', (e) => {
  if (e.code === 'Space' && e.target.tagName !== 'INPUT') {
    e.preventDefault();
    togglePlay();
  }
  if (e.code === 'Escape' && state.searchQuery) {
    $('#searchClear').click();
  }
});

/* ======================= ANIMATIONS (LENIS + GSAP + MOTION) ======================= */
let lenis = null;
let lastScrollY = 0;

function handleScrollUI(currentScrollY) {
  const player = document.getElementById('playerBar');
  if (player) {
    if (currentScrollY > 50) {
      player.classList.add('compact');
    } else {
      player.classList.remove('compact');
    }
  }
  lastScrollY = currentScrollY;
}

function initLenis() {
  window.addEventListener('scroll', () => handleScrollUI(window.scrollY), { passive: true });

  if (typeof Lenis === 'undefined') {
    return;
  }

  lenis = new Lenis({
    duration: 1.2,
    easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
    smoothWheel: true,
    syncTouch: false,
  });

  if (window.gsap && window.ScrollTrigger) {
    gsap.registerPlugin(ScrollTrigger);

    lenis.on('scroll', (e) => {
      ScrollTrigger.update();
      handleScrollUI(e.scroll);
    });

    gsap.ticker.add((time) => {
      lenis.raf(time * 1000);
    });
    gsap.ticker.lagSmoothing(0);
  } else {
    function raf(time) {
      lenis.raf(time);
      requestAnimationFrame(raf);
    }
    requestAnimationFrame(raf);
    lenis.on('scroll', (e) => handleScrollUI(e.scroll));
  }
}

function animateWordsInTitle(headingEl) {
  if (!headingEl) return;
  const raw = headingEl.dataset.originalText || headingEl.textContent.trim();
  if (!raw) return;
  headingEl.dataset.originalText = raw;

  const words = raw.split(/\s+/).filter(Boolean);
  headingEl.innerHTML = words
    .map((w) => `<span class="word-wrap"><span class="word-inner">${w}</span></span>`)
    .join(' ');

  const innerSpans = headingEl.querySelectorAll('.word-inner');
  if (!innerSpans.length) return;

  if (window.gsap && window.ScrollTrigger) {
    const triggerId = headingEl.id || raw.slice(0, 15).replace(/\s+/g, '-');
    const existing = ScrollTrigger.getById(triggerId);
    if (existing) existing.kill();

    gsap.fromTo(
      innerSpans,
      {
        yPercent: 120,
        opacity: 0,
        rotateZ: 4,
        scale: 0.94,
      },
      {
        yPercent: 0,
        opacity: 1,
        rotateZ: 0,
        scale: 1,
        duration: 0.7,
        stagger: 0.08,
        ease: 'power3.out',
        scrollTrigger: {
          id: triggerId,
          trigger: headingEl,
          start: 'top 90%',
          toggleActions: 'play none none none',
        },
      }
    );
  }
}

function initTitlesAnimation() {
  const pageTitle = document.getElementById('pageTitle');
  if (pageTitle) {
    const currentText = pageTitle.textContent.trim();
    if (pageTitle.dataset.lastAnimated !== currentText) {
      pageTitle.dataset.lastAnimated = currentText;
      pageTitle.dataset.originalText = currentText;
      animateWordsInTitle(pageTitle);
    }
  }

  const headings = document.querySelectorAll('.section-head h2, .hero-info h2');
  headings.forEach((h2) => {
    const currentText = h2.textContent.trim();
    if (h2.dataset.lastAnimated !== currentText) {
      h2.dataset.lastAnimated = currentText;
      h2.dataset.originalText = currentText;
      animateWordsInTitle(h2);
    }
  });

  if (window.ScrollTrigger) {
    ScrollTrigger.refresh();
  }
}

function animateCardsEntrance() {
  const M = window.Motion;
  if (!M || !M.animate) return;

  const containers = document.querySelectorAll('.track-list, .artist-grid, .playlist-grid');
  containers.forEach((container) => {
    const cards = Array.from(
      container.querySelectorAll('.track:not(.motion-in), .artist-card:not(.motion-in), .playlist-card:not(.motion-in)')
    );
    if (cards.length) {
      cards.forEach((card) => card.classList.add('motion-in'));
      M.animate(
        cards,
        {
          opacity: [0, 1],
          transform: ['translateY(28px) scale(0.96)', 'translateY(0px) scale(1)'],
        },
        {
          duration: 0.48,
          delay: M.stagger ? M.stagger(0.05) : 0.05,
          easing: [0.16, 1, 0.3, 1],
        }
      );
    }
  });

  const hero = document.querySelector('.hero:not(.motion-in)');
  if (hero) {
    hero.classList.add('motion-in');
    M.animate(
      hero,
      {
        opacity: [0, 1],
        transform: ['translateY(20px) scale(0.98)', 'translateY(0px) scale(1)'],
      },
      {
        duration: 0.55,
        easing: [0.16, 1, 0.3, 1],
      }
    );
  }
}

function attachMotionHover() {
  const M = window.Motion;
  if (!M || !M.animate) return;

  const cards = document.querySelectorAll('.track, .artist-card, .playlist-card');
  cards.forEach((card) => {
    if (card.dataset.motionHoverBound) return;
    card.dataset.motionHoverBound = 'true';

    card.addEventListener('mouseenter', () => {
      M.animate(
        card,
        {
          transform: 'translateY(-4px) scale(1.018)',
          boxShadow: '0 18px 36px rgba(0, 0, 0, 0.35)',
        },
        {
          duration: 0.25,
          easing: [0.22, 1, 0.36, 1],
        }
      );
    });

    card.addEventListener('mouseleave', () => {
      M.animate(
        card,
        {
          transform: 'translateY(0px) scale(1)',
          boxShadow: '0 10px 30px rgba(0, 0, 0, 0.25)',
        },
        {
          duration: 0.25,
          easing: [0.22, 1, 0.36, 1],
        }
      );
    });
  });
}

function triggerAnimations() {
  setTimeout(() => {
    initTitlesAnimation();
    animateCardsEntrance();
    attachMotionHover();
  }, 20);
}

/* ======================= INITIALIZATION ======================= */
$('#volume').style.background = 'linear-gradient(90deg, #fff 75%, rgba(0,0,0,0.2) 75%)';
initLenis();
render();
loadBackendState();
