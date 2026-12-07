// mama.stream Live Streaming Analytics Dashboard
let currentTab = "grid";
let currentCountry = "global";
let gridData = [];
let gridActiveFilter = "all";
let dailyData = [];
let weeklyData = [];
let artistsData = [];
let listenersData = [];
let africanTracksData = [];
let africanArtistsData = [];
let africanActiveSubpane = "100m";
let cmArtistsData = [];
let cmSongsData = [];
let cmAfricanData = [];
let cmActiveSubpane = "artists";
let cmActiveFilter = "all";
let dbTracksData = [];
let dbArtistsData = [];
let dbMilestonesData = [];
let dbActiveSubpane = "tracks";
let dbActiveFilter = "all";
let billionsData = [];
let billionsActiveFilter = "all";
let compareData = null;
let compareActiveArtists = [];
const COMPARE_COLORS = ["#38bdf8", "#f59e0b", "#10b981", "#ec4899", "#8b5cf6", "#06b6d4"];
let calcActiveCurrency = "USD";
let calcActiveStreams = 10000000;
let africanAlbumsData = [];
let autoRefreshTimer = null;
let websocket = null;

// DOM Elements
const filterInput = document.getElementById("filter-input");
const clearSearchBtn = document.getElementById("clear-search");
const countrySelect = document.getElementById("country-select");
const countrySelectWrapper = document.getElementById("country-select-wrapper");
const autoRefreshSelect = document.getElementById("auto-refresh-select");
const btnRefresh = document.getElementById("btn-refresh");
const btnExport = document.getElementById("btn-export");
const exportMenu = document.getElementById("export-menu");
const exportCsv = document.getElementById("export-csv");
const exportJson = document.getElementById("export-json");
const viewTitle = document.getElementById("view-title");
const lastUpdatedTime = document.getElementById("last-updated-time");
const topTrackPreview = document.getElementById("top-track-preview");

// Format helpers
function formatNum(n) {
  if (n === null || n === undefined) return "-";
  return Number(n).toLocaleString();
}

function formatCompact(n) {
  if (!n) return "-";
  const num = Number(n);
  if (Math.abs(num) >= 1e9) return (num / 1e9).toFixed(2) + "B";
  if (Math.abs(num) >= 1e6) return (num / 1e6).toFixed(2) + "M";
  if (Math.abs(num) >= 1e3) return (num / 1e3).toFixed(1) + "K";
  return num.toString();
}

function renderMoveBadge(change) {
  if (!change || change === "=") {
    return `<span class="move-badge move-same">=</span>`;
  }
  if (change.startsWith("+")) {
    return `<span class="move-badge move-up">▲ ${change}</span>`;
  }
  if (change.startsWith("-")) {
    return `<span class="move-badge move-down">▼ ${change}</span>`;
  }
  if (change === "NEW") {
    return `<span class="move-badge move-new">★ NEW</span>`;
  }
  return `<span class="move-badge move-same">${change}</span>`;
}

// Initial Setup
document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) lucide.createIcons();
  if (countrySelectWrapper) countrySelectWrapper.style.display = "none";
  updateViewTitle();
  setupNavigation();
  setupMobileNav();
  setupControls();
  setupModals();
  connectWebSocket();
  populateGridFilters();
  loadHomeShelves();
  loadData();
  setupAutoRefresh();
  setupSearchSuggestions();
  setupCompareSearch();
});

// Mobile navigation drawer toggle
function setupMobileNav() {
  const toggleBtn = document.getElementById("mobile-menu-toggle");
  const closeBtn = document.getElementById("sidebar-close-btn");
  const backdrop = document.getElementById("sidebar-backdrop");
  const sidebar = document.getElementById("app-sidebar");

  function openSidebar() {
    if (sidebar) sidebar.classList.add("open");
    if (backdrop) backdrop.classList.add("show");
    document.body.style.overflow = "hidden";
  }

  function closeSidebar() {
    if (sidebar) sidebar.classList.remove("open");
    if (backdrop) backdrop.classList.remove("show");
    document.body.style.overflow = "";
  }

  if (toggleBtn) toggleBtn.addEventListener("click", openSidebar);
  if (closeBtn) closeBtn.addEventListener("click", closeSidebar);
  if (backdrop) backdrop.addEventListener("click", closeSidebar);

  // Close sidebar when any nav item is clicked on mobile
  document.querySelectorAll(".nav-item").forEach(item => {
    item.addEventListener("click", () => {
      if (window.innerWidth <= 860) {
        closeSidebar();
      }
    });
  });
}

// Setup Navigation Tabs
function switchTab(tab, updateHash = true) {
  const navItems = document.querySelectorAll(".nav-item");
  const targetItem = document.querySelector(`.nav-item[data-tab="${tab}"]`);
  if (!targetItem) return;

  navItems.forEach(n => n.classList.remove("active"));
  targetItem.classList.add("active");
  currentTab = tab;

  document.querySelectorAll(".tab-pane").forEach(p => p.classList.remove("active"));
  const targetPane = document.getElementById(`view-${tab}`);
  if (targetPane) targetPane.classList.add("active");

  if (countrySelectWrapper) {
    countrySelectWrapper.style.display = "none";
  }

  if (updateHash && window.location.hash !== `#${tab}`) {
    history.replaceState(null, "", `#${tab}`);
  }

  // Auto-close sidebar on mobile
  if (window.innerWidth <= 860) {
    const sidebar = document.getElementById("app-sidebar");
    const backdrop = document.getElementById("sidebar-backdrop");
    if (sidebar) sidebar.classList.remove("open");
    if (backdrop) backdrop.classList.remove("show");
    document.body.style.overflow = "";
  }

  // Synchronize active state with Spotify Top Quick Cards
  document.querySelectorAll(".spotify-quick-card").forEach(c => {
    if (c.getAttribute("data-tab") === tab) {
      c.classList.add("active");
    } else {
      c.classList.remove("active");
    }
  });

  updateViewTitle();
  loadData();
}

function setupNavigation() {
  const navItems = document.querySelectorAll(".nav-item");
  navItems.forEach(item => {
    item.addEventListener("click", () => {
      const tab = item.getAttribute("data-tab");
      switchTab(tab);
    });
  });

  // Spotify Top Quick Hub Cards Navigation
  document.querySelectorAll(".spotify-quick-card").forEach(card => {
    card.addEventListener("click", () => {
      const tab = card.getAttribute("data-tab");
      if (tab) switchTab(tab);
    });
  });

  // Spotify Top Pill Bar Filtering
  document.querySelectorAll(".spotify-pill").forEach(pill => {
    pill.addEventListener("click", () => {
      document.querySelectorAll(".spotify-pill").forEach(p => p.classList.remove("active"));
      pill.classList.add("active");
      const category = pill.getAttribute("data-category") || "all";
      filterSpotifyQuickCards(category);
    });
  });

  // Support direct URL hash (e.g. /#compare?artists=..., /#artist/Drake, /#billions, /#grid)
  handleDeepLink(window.location.hash);

  window.addEventListener("hashchange", () => {
    handleDeepLink(window.location.hash);
  });
}

function filterSpotifyQuickCards(cat) {
  const cards = document.querySelectorAll(".spotify-quick-card");
  cards.forEach(card => {
    const cardCat = card.getAttribute("data-cat") || "";
    if (cat === "all" || cardCat.includes(cat)) {
      card.style.display = "flex";
    } else {
      card.style.display = "none";
    }
  });

  const shelvesContainer = document.getElementById("spotify-home-shelves");
  if (!shelvesContainer) return;

  // Smoothly focus or scroll to matching shelf on click
  if (cat === "charts") {
    shelvesContainer.style.display = "flex";
    document.getElementById("shelf-section-billions")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } else if (cat === "regional") {
    shelvesContainer.style.display = "flex";
    document.getElementById("shelf-section-african")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } else if (cat === "tools") {
    shelvesContainer.style.display = "flex";
    document.getElementById("shelf-section-earners")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } else {
    shelvesContainer.style.display = "flex";
  }
}

function handleDeepLink(hashStr) {
  if (!hashStr) return;
  const cleanHash = hashStr.replace(/^#/, "").trim();
  if (!cleanHash) return;

  if (cleanHash.startsWith("artist/")) {
    const artistIdentifier = decodeURIComponent(cleanHash.slice(7));
    if (artistIdentifier) {
      setTimeout(() => openArtistModal(artistIdentifier), 250);
    }
    return;
  }

  const [tab, queryString] = cleanHash.split("?");
  if (tab && document.querySelector(`.nav-item[data-tab="${tab}"]`)) {
    switchTab(tab, false);

    if (tab === "compare" && queryString) {
      const params = new URLSearchParams(queryString);
      const mode = params.get("mode");
      if (mode) {
        const modeBtn = document.querySelector(`.compare-mode-btn[data-mode="${mode}"]`);
        if (modeBtn) modeBtn.click();
      }
      const artistsParam = params.get("artists");
      if (artistsParam) {
        const parsed = artistsParam.split(",").map(s => decodeURIComponent(s.trim())).filter(Boolean);
        if (parsed.length > 0) {
          compareActiveArtists = parsed;
          setTimeout(() => loadCompareView(), 200);
        }
      }
      const s1 = params.get("s1");
      const s2 = params.get("s2");
      if (s1 && s2) {
        const inp1 = document.getElementById("hub-song-input-1");
        const inp2 = document.getElementById("hub-song-input-2");
        if (inp1) inp1.value = s1;
        if (inp2) inp2.value = s2;
        setTimeout(() => runHubSongCompare(s1, s2), 300);
      }
    }
  }
}

function updateViewTitle() {
  const countryName = countrySelect ? (countrySelect.options[countrySelect.selectedIndex]?.text || "Global") : "Global";
  let titleText = "Artists & Catalogs";
  if (currentTab === "grid") {
    titleText = `Artists & Catalogs`;
  } else if (currentTab === "timeline") {
    titleText = `Road to Milestone & ETA Timeline`;
  } else if (currentTab === "artists") {
    titleText = `Top Streamed Artists`;
  } else if (currentTab === "listeners") {
    titleText = `Monthly Listeners`;
  } else if (currentTab === "official") {
    titleText = `Official Charts`;
  } else if (currentTab === "african") {
    titleText = `African Music & 100M+ Club`;
  } else if (currentTab === "billions") {
    titleText = `Billions Club (1B+ Streams)`;
  } else if (currentTab === "compare") {
    titleText = `Head-to-Head Compare`;
  } else if (currentTab === "calculator") {
    titleText = `Royalty Calculator`;
  } else if (currentTab === "albums") {
    titleText = `Top African Albums`;
  } else if (currentTab === "country-charts") {
    titleText = `Country Charts Matrix`;
  } else if (currentTab === "songs-year") {
    titleText = `Top Songs by Year & Decade`;
  } else if (currentTab === "radar") {
    titleText = `Milestone Radar`;
  } else if (currentTab === "chartmasters") {
    titleText = `ChartMasters All-Time`;
  } else if (currentTab === "database") {
    titleText = `Database Explorer`;
  } else if (currentTab === "inspector") {
    titleText = `Track & Artist Inspector`;
  } else if (currentTab === "activity") {
    titleText = `Live Activity Feed`;
  }
  if (viewTitle) viewTitle.textContent = titleText;
  document.title = `mama.stream | ${titleText}`;
}

// Setup Top Controls
function setupControls() {
  countrySelect?.addEventListener("change", () => {
    currentCountry = countrySelect.value;
    updateViewTitle();
    loadData();
  });

  const refreshBtn = document.getElementById("btn-refresh") || btnRefresh;
  refreshBtn?.addEventListener("click", () => {
    loadData(true);
  });

  // Filter input
  filterInput?.addEventListener("input", () => {
    const q = filterInput.value.toLowerCase().trim();
    if (clearSearchBtn) clearSearchBtn.style.display = q ? "block" : "none";
    filterCurrentView(q);
  });

  clearSearchBtn?.addEventListener("click", () => {
    if (filterInput) filterInput.value = "";
    if (clearSearchBtn) clearSearchBtn.style.display = "none";
    filterCurrentView("");
  });

  // Top Artists Table Search
  const artistsSearchInput = document.getElementById("artists-search-input");
  const artistsSearchClear = document.getElementById("artists-search-clear");
  artistsSearchInput?.addEventListener("input", (e) => {
    filterArtistsTable(e.target.value.trim().toLowerCase());
  });
  artistsSearchClear?.addEventListener("click", () => {
    if (artistsSearchInput) {
      artistsSearchInput.value = "";
      filterArtistsTable("");
      artistsSearchInput.focus();
    }
  });

  // Monthly Listeners Table Search
  const listenersSearchInput = document.getElementById("listeners-search-input");
  const listenersSearchClear = document.getElementById("listeners-search-clear");
  listenersSearchInput?.addEventListener("input", (e) => {
    filterListenersTable(e.target.value.trim().toLowerCase());
  });
  listenersSearchClear?.addEventListener("click", () => {
    if (listenersSearchInput) {
      listenersSearchInput.value = "";
      filterListenersTable("");
      listenersSearchInput.focus();
    }
  });

  // Spotify Library Grid Filter Chips
  document.querySelectorAll(".spotify-filter-chips .chip-btn").forEach(chip => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(".spotify-filter-chips .chip-btn").forEach(c => c.classList.remove("active"));
      chip.classList.add("active");
      gridActiveFilter = chip.getAttribute("data-filter") || "all";
      loadSpotifyGrid(true);
    });
  });

  // Grid Country Filter
  const gridCountryFilter = document.getElementById("grid-country-filter");
  if (gridCountryFilter) {
    gridCountryFilter.addEventListener("change", () => {
      loadSpotifyGrid(true);
    });
  }

  // Grid Genre Filter
  const gridGenreFilter = document.getElementById("grid-genre-filter");
  if (gridGenreFilter) {
    gridGenreFilter.addEventListener("change", () => {
      loadSpotifyGrid(true);
    });
  }

  // Grid Sort Filter
  const gridSortFilter = document.getElementById("grid-sort-filter");
  if (gridSortFilter) {
    gridSortFilter.addEventListener("change", () => {
      loadSpotifyGrid(true);
    });
  }

  // Grid live search input (server-side debounced)
  const gridSearchInput = document.getElementById("grid-search-filter-input");
  if (gridSearchInput) {
    gridSearchInput.addEventListener("input", () => {
      clearTimeout(gridSearchDebounceTimer);
      gridSearchDebounceTimer = setTimeout(() => {
        loadSpotifyGrid(true);
      }, 300);
    });
  }

  // Load More button click
  document.getElementById("btn-grid-load-more")?.addEventListener("click", () => {
    loadMoreArtists();
  });

  // Export dropdown
  const exportBtn = document.getElementById("btn-export") || btnExport;
  const expMenu = document.getElementById("export-menu") || exportMenu;
  const expCsv = document.getElementById("export-csv") || exportCsv;
  const expJson = document.getElementById("export-json") || exportJson;

  exportBtn?.addEventListener("click", (e) => {
    e.stopPropagation();
    expMenu?.classList.toggle("show");
  });

  document.addEventListener("click", () => {
    expMenu?.classList.remove("show");
  });

  expCsv?.addEventListener("click", (e) => {
    e.preventDefault();
    const type = currentTab === "weekly" ? "weekly" : currentTab === "artists" ? "artists" : currentTab === "listeners" ? "listeners" : "daily";
    window.location.href = `/api/export/csv?type=${type}&country=${currentCountry}`;
  });

  expJson?.addEventListener("click", (e) => {
    e.preventDefault();
    const type = currentTab === "weekly" ? "weekly" : currentTab === "artists" ? "artists" : currentTab === "listeners" ? "listeners" : "daily";
    window.location.href = `/api/export/json?type=${type}&country=${currentCountry}`;
  });

  // African subtab switching
  const btnSub100m = document.getElementById("btn-sub-african-100m");
  const btnSubArtists = document.getElementById("btn-sub-african-artists");
  const pane100m = document.getElementById("subpane-african-100m");
  const paneArtists = document.getElementById("subpane-african-artists");

  btnSub100m?.addEventListener("click", () => {
    btnSub100m.classList.add("active");
    btnSubArtists.classList.remove("active");
    pane100m.style.display = "block";
    paneArtists.style.display = "none";
    africanActiveSubpane = "100m";
  });

  btnSubArtists?.addEventListener("click", () => {
    btnSubArtists.classList.add("active");
    btnSub100m.classList.remove("active");
    paneArtists.style.display = "block";
    pane100m.style.display = "none";
    africanActiveSubpane = "artists";
  });

  // ChartMasters Subnav & Filter Chips
  const btnCmArtists = document.getElementById("btn-cm-artists");
  const btnCmSongs = document.getElementById("btn-cm-songs");
  const btnCmAfrican = document.getElementById("btn-cm-african");
  const paneCmArtists = document.getElementById("subpane-cm-artists");
  const paneCmSongs = document.getElementById("subpane-cm-songs");
  const paneCmAfrican = document.getElementById("subpane-cm-african");

  btnCmArtists?.addEventListener("click", () => {
    btnCmArtists.classList.add("active");
    btnCmSongs?.classList.remove("active");
    btnCmAfrican?.classList.remove("active");
    if (paneCmArtists) paneCmArtists.style.display = "block";
    if (paneCmSongs) paneCmSongs.style.display = "none";
    if (paneCmAfrican) paneCmAfrican.style.display = "none";
    cmActiveSubpane = "artists";
  });

  btnCmSongs?.addEventListener("click", async () => {
    btnCmSongs.classList.add("active");
    btnCmArtists?.classList.remove("active");
    btnCmAfrican?.classList.remove("active");
    if (paneCmSongs) paneCmSongs.style.display = "block";
    if (paneCmArtists) paneCmArtists.style.display = "none";
    if (paneCmAfrican) paneCmAfrican.style.display = "none";
    cmActiveSubpane = "songs";
    if (!cmSongsData.length) await loadChartmastersSongs();
  });

  btnCmAfrican?.addEventListener("click", async () => {
    btnCmAfrican.classList.add("active");
    btnCmArtists?.classList.remove("active");
    btnCmSongs?.classList.remove("active");
    if (paneCmAfrican) paneCmAfrican.style.display = "block";
    if (paneCmArtists) paneCmArtists.style.display = "none";
    if (paneCmSongs) paneCmSongs.style.display = "none";
    cmActiveSubpane = "african";
    if (!cmAfricanData.length) await loadChartmastersAfrican();
  });

  document.querySelectorAll(".cm-chip").forEach(chip => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(".cm-chip").forEach(c => c.classList.remove("active"));
      chip.classList.add("active");
      cmActiveFilter = chip.getAttribute("data-cm-filter");
      applyChartmastersFilter();
    });
  });

  // Database Subnav & Filter Chips
  const btnDbTracks = document.getElementById("btn-db-sub-tracks");
  const btnDbArtists = document.getElementById("btn-db-sub-artists");
  const btnDbMilestones = document.getElementById("btn-db-sub-milestones");
  const paneDbTracks = document.getElementById("subpane-db-tracks");
  const paneDbArtists = document.getElementById("subpane-db-artists");
  const paneDbMilestones = document.getElementById("subpane-db-milestones");

  btnDbTracks?.addEventListener("click", () => {
    btnDbTracks.classList.add("active");
    btnDbArtists?.classList.remove("active");
    btnDbMilestones?.classList.remove("active");
    if (paneDbTracks) paneDbTracks.style.display = "block";
    if (paneDbArtists) paneDbArtists.style.display = "none";
    if (paneDbMilestones) paneDbMilestones.style.display = "none";
    dbActiveSubpane = "tracks";
  });

  btnDbArtists?.addEventListener("click", async () => {
    btnDbArtists.classList.add("active");
    btnDbTracks?.classList.remove("active");
    btnDbMilestones?.classList.remove("active");
    if (paneDbArtists) paneDbArtists.style.display = "block";
    if (paneDbTracks) paneDbTracks.style.display = "none";
    if (paneDbMilestones) paneDbMilestones.style.display = "none";
    dbActiveSubpane = "artists";
    if (!dbArtistsData.length) await loadDbArtists();
  });

  btnDbMilestones?.addEventListener("click", async () => {
    btnDbMilestones.classList.add("active");
    btnDbTracks?.classList.remove("active");
    btnDbArtists?.classList.remove("active");
    if (paneDbMilestones) paneDbMilestones.style.display = "block";
    if (paneDbTracks) paneDbTracks.style.display = "none";
    if (paneDbArtists) paneDbArtists.style.display = "none";
    dbActiveSubpane = "milestones";
    if (!dbMilestonesData.length) await loadDbMilestones();
  });

  document.querySelectorAll(".db-chip").forEach(chip => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(".db-chip").forEach(c => c.classList.remove("active"));
      chip.classList.add("active");
      dbActiveFilter = chip.getAttribute("data-db-filter");
      applyDbFilter();
    });
  });

  // Database Sync Button
  document.getElementById("btn-db-sync")?.addEventListener("click", async () => {
    const btn = document.getElementById("btn-db-sync");
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner"></span> Syncing SQLite Database...`;
    try {
      const res = await fetch("/api/db/sync", { method: "POST" });
      const data = await res.json();
      btn.innerHTML = `<i data-lucide="check"></i> Sync Complete!`;
      if (window.lucide) lucide.createIcons();
      await loadDatabaseView();
      setTimeout(() => {
        btn.disabled = false;
        btn.innerHTML = `<i data-lucide="refresh-cw"></i> Sync Database Now`;
        if (window.lucide) lucide.createIcons();
      }, 3000);
    } catch (e) {
      btn.disabled = false;
      btn.innerHTML = `<i data-lucide="refresh-cw"></i> Sync Failed`;
      alert("Database sync error: " + e.message);
    }
  });

  // Firebase Cloud Sync Button
  document.getElementById("btn-firebase-sync")?.addEventListener("click", async () => {
    const btn = document.getElementById("btn-firebase-sync");
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner"></span> Syncing to Firestore...`;
    try {
      const res = await fetch("/api/firebase/sync", { method: "POST" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      btn.innerHTML = `<i data-lucide="check"></i> Synced to Cloud!`;
      if (window.lucide) lucide.createIcons();
      await loadDatabaseView();
      setTimeout(() => {
        btn.disabled = false;
        btn.innerHTML = `<i data-lucide="flame"></i> Sync to Cloud Firestore`;
        if (window.lucide) lucide.createIcons();
      }, 3000);
    } catch (e) {
      btn.disabled = false;
      btn.innerHTML = `<i data-lucide="flame"></i> Sync Failed`;
      alert("Firebase sync error: " + e.message);
    }
  });

  // Billions Club Filter Chips (Targeting High-Intent Google Search)
  document.querySelectorAll(".billions-chip").forEach(chip => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(".billions-chip").forEach(c => c.classList.remove("active"));
      chip.classList.add("active");
      billionsActiveFilter = chip.getAttribute("data-b-filter");
      renderBillionsClub(getFilteredBillionsData());
    });
  });

  // Compare Mode Switcher (Artists / Songs / Albums / Milestones)
  document.querySelectorAll(".compare-mode-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".compare-mode-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      const mode = btn.getAttribute("data-mode");
      document.querySelectorAll(".compare-mode-pane").forEach(p => p.style.display = "none");
      const targetPane = document.getElementById(`compare-mode-pane-${mode}`);
      if (targetPane) targetPane.style.display = "block";
      if (mode === "youtube") {
        initYouTubeCompareView();
      }
    });
  });

  // Compare Presets and Custom Selectors
  document.querySelectorAll(".compare-preset-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".compare-preset-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      const matchup = btn.getAttribute("data-preset") || btn.getAttribute("data-matchup");
      if (matchup) {
        compareActiveArtists = matchup.split(",").map(s => s.trim()).filter(Boolean);
        loadCompareView();
      }
    });
  });

  document.getElementById("btn-add-compare-artist")?.addEventListener("click", () => {
    const sel = document.getElementById("compare-artist-select");
    const val = sel?.value;
    if (val && !compareActiveArtists.includes(val)) {
      compareActiveArtists.push(val);
      sel.value = "";
      loadCompareView();
    }
  });

  document.getElementById("btn-run-custom-compare")?.addEventListener("click", () => {
    loadCompareView();
  });

  document.getElementById("compare-artist-select")?.addEventListener("change", (e) => {
    const selected = e.target.value;
    if (selected && !compareActiveArtists.includes(selected)) {
      compareActiveArtists.push(selected);
      e.target.value = "";
      loadCompareView();
    }
  });

  // Songs Compare in Compare Hub
  document.getElementById("btn-run-hub-song-compare")?.addEventListener("click", () => {
    const s1 = document.getElementById("hub-song-input-1")?.value.trim();
    const s2 = document.getElementById("hub-song-input-2")?.value.trim();
    if (s1 && s2) runSongCompareHub(s1, s2);
  });

  document.querySelectorAll(".song-hub-preset").forEach(btn => {
    btn.addEventListener("click", () => {
      const s1 = btn.getAttribute("data-s1");
      const s2 = btn.getAttribute("data-s2");
      const inp1 = document.getElementById("hub-song-input-1");
      const inp2 = document.getElementById("hub-song-input-2");
      if (inp1) inp1.value = s1;
      if (inp2) inp2.value = s2;
      runSongCompareHub(s1, s2);
    });
  });

  // Albums Compare in Compare Hub
  document.getElementById("btn-run-hub-album-compare")?.addEventListener("click", () => {
    const a1 = document.getElementById("hub-album-input-1")?.value.trim();
    const a2 = document.getElementById("hub-album-input-2")?.value.trim();
    if (a1 && a2) runAlbumCompare(a1, a2);
  });

  document.querySelectorAll(".album-hub-preset").forEach(btn => {
    btn.addEventListener("click", () => {
      const a1 = btn.getAttribute("data-a1");
      const a2 = btn.getAttribute("data-a2");
      const inp1 = document.getElementById("hub-album-input-1");
      const inp2 = document.getElementById("hub-album-input-2");
      if (inp1) inp1.value = a1;
      if (inp2) inp2.value = a2;
      runAlbumCompare(a1, a2);
    });
  });

  // Calculator Controls
  const streamInput = document.getElementById("calc-stream-input");
  const streamSlider = document.getElementById("calc-stream-slider");

  streamInput?.addEventListener("input", (e) => {
    const val = parseInt(e.target.value) || 0;
    calcActiveStreams = val;
    if (streamSlider) streamSlider.value = Math.min(val, 1000000000);
    updateCalculatorEstimate();
  });

  streamSlider?.addEventListener("input", (e) => {
    const val = parseInt(e.target.value) || 0;
    calcActiveStreams = val;
    if (streamInput) streamInput.value = val;
    updateCalculatorEstimate();
  });

  document.querySelectorAll(".calc-curr-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".calc-curr-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      calcActiveCurrency = btn.getAttribute("data-curr") || "USD";
      updateCalculatorEstimate();
    });
  });

  document.querySelectorAll(".calc-artist-preset").forEach(btn => {
    btn.addEventListener("click", () => {
      const streams = parseInt(btn.getAttribute("data-streams")) || 10000000;
      calcActiveStreams = streams;
      if (streamInput) streamInput.value = streams;
      if (streamSlider) streamSlider.value = Math.min(streams, 1000000000);
      const lbl = document.getElementById("calc-selected-label");
      if (lbl) lbl.style.display = "none";
      updateCalculatorEstimate();
    });
  });

  // Calculator Music / Album / Artist Search
  const calcSearchInput = document.getElementById("calc-media-search");
  const calcSearchDropdown = document.getElementById("calc-search-dropdown");
  let calcSearchTimer = null;
  if (calcSearchInput && calcSearchDropdown) {
    calcSearchInput.addEventListener("input", () => {
      clearTimeout(calcSearchTimer);
      const q = calcSearchInput.value.trim();
      if (!q) {
        calcSearchDropdown.style.display = "none";
        return;
      }
      calcSearchTimer = setTimeout(async () => {
        try {
          const res = await fetch(`/api/search/suggestions?q=${encodeURIComponent(q)}&limit=6`);
          if (!res.ok) return;
          const data = await res.json();
          const items = [];
          (data.tracks || []).forEach(t => items.push({
            type: "Song",
            icon: "🎵",
            id: t.id,
            title: t.title,
            sub: t.artist_name || "",
            streams: t.total_streams || 0
          }));
          (data.albums || []).forEach(a => items.push({
            type: "Album",
            icon: "💿",
            id: a.id,
            title: a.title,
            sub: a.artist_name || "",
            streams: a.total_streams || 0
          }));
          (data.artists || []).forEach(ar => items.push({
            type: "Artist",
            icon: "🎤",
            id: ar.id,
            title: ar.name,
            sub: ar.genre || "Artist",
            streams: ar.total_streams || 0
          }));

          if (!items.length) {
            calcSearchDropdown.innerHTML = `<div style="padding:10px 12px; font-size:0.82rem; color:var(--text-muted);">No matching songs, albums, or artists found.</div>`;
            calcSearchDropdown.style.display = "block";
            return;
          }

          calcSearchDropdown.innerHTML = items.slice(0, 10).map((it, idx) => `
            <div class="compare-search-item" data-calc-idx="${idx}" style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
              <div style="min-width:0;">
                <div class="compare-search-name" style="white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${it.icon} ${escapeHtml(it.title)}</div>
                <div style="font-size:0.72rem; color:var(--text-muted);">${it.type} • ${escapeHtml(it.sub)}</div>
              </div>
              <div style="font-size:0.76rem; font-weight:800; color:var(--spotify-green); font-family:var(--font-mono); flex-shrink:0;">
                ${it.streams > 0 ? formatCompact(it.streams) : "Lookup"}
              </div>
            </div>
          `).join("");
          calcSearchDropdown.style.display = "block";

          calcSearchDropdown.querySelectorAll(".compare-search-item").forEach(row => {
            row.addEventListener("click", async () => {
              const picked = items[parseInt(row.getAttribute("data-calc-idx"), 10)];
              if (!picked) return;
              calcSearchDropdown.style.display = "none";
              calcSearchInput.value = picked.title;
              let streams = picked.streams || 0;
              if (streams <= 0 && picked.type === "Album" && picked.id) {
                try {
                  const aRes = await fetch(`/api/album/${encodeURIComponent(picked.id)}`);
                  if (aRes.ok) {
                    const aData = await aRes.json();
                    streams = aData.total_streams || 0;
                  }
                } catch {}
              } else if (streams <= 0 && picked.type === "Artist" && picked.id) {
                try {
                  const arRes = await fetch(`/api/artist/${encodeURIComponent(picked.id)}`);
                  if (arRes.ok) {
                    const arData = await arRes.json();
                    streams = arData.total_streams || 0;
                  }
                } catch {}
              }
              calcActiveStreams = streams;
              if (streamInput) streamInput.value = streams;
              if (streamSlider) streamSlider.value = Math.min(streams, 1000000000);
              const lbl = document.getElementById("calc-selected-label");
              if (lbl) {
                lbl.textContent = `${picked.icon} ${picked.title}${picked.sub ? ' — ' + picked.sub : ''} (${formatNum(streams)} streams)`;
                lbl.style.display = "block";
              }
              updateCalculatorEstimate();
            });
          });
        } catch (err) {
          console.error("Calc search error:", err);
        }
      }, 220);
    });

    document.addEventListener("click", (e) => {
      if (!calcSearchInput.contains(e.target) && !calcSearchDropdown.contains(e.target)) {
        calcSearchDropdown.style.display = "none";
      }
    });
  }

  // Inspector buttons
  // Spotify Official Search
  document.getElementById("btn-spotify-search")?.addEventListener("click", async () => {
    const val = document.getElementById("inspector-input").value.trim();
    if (!val) return;

    const resContainer = document.getElementById("spotify-search-results");
    resContainer.style.display = "block";
    resContainer.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Searching official Spotify catalog for "${escapeHtml(val)}"...</div>`;

    try {
      const res = await fetch(`/api/spotify/search?q=${encodeURIComponent(val)}&limit=6`);
      const data = await res.json();
      const artists = data.artists || [];
      const tracks = data.tracks || [];

      if (!artists.length && !tracks.length) {
        resContainer.innerHTML = `<div class="feed-empty">No results found on Spotify for "${escapeHtml(val)}".</div>`;
        return;
      }

      resContainer.innerHTML = `
        <div style="background:var(--bg-surface); border:1px solid var(--border-color); border-radius:var(--radius-lg); padding:24px; box-shadow:var(--shadow-card);">
          <h3 style="margin-bottom:16px; color:var(--spotify-green); font-size:1.1rem;">Official Spotify Search Results</h3>
          
          ${artists.length ? `
            <h4 style="font-size:0.85rem; text-transform:uppercase; color:var(--text-muted); margin-bottom:12px;">Artists (${artists.length})</h4>
            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(240px, 1fr)); gap:12px; margin-bottom:24px;">
              ${artists.map(a => `
                <div style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:var(--radius-md); padding:12px; display:flex; align-items:center; gap:12px;">
                  ${a.image_url ? `<img src="${a.image_url}" style="width:48px; height:48px; border-radius:50%; object-fit:cover;">` : '<div style="width:48px; height:48px; border-radius:50%; background:#282828;"></div>'}
                  <div style="flex:1; min-width:0;">
                    <div style="font-weight:700; font-size:0.92rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${escapeHtml(a.name)}</div>
                    <button class="action-btn" style="margin-top:6px; font-size:0.75rem;" onclick="openArtistModal('${a.id}')">Inspect Streams</button>
                  </div>


                </div>


              `).join("")}
            </div>


          ` : ''}

          ${tracks.length ? `
            <h4 style="font-size:0.85rem; text-transform:uppercase; color:var(--text-muted); margin-bottom:12px;">Tracks (${tracks.length})</h4>
            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(260px, 1fr)); gap:12px;">
              ${tracks.map(t => `
                <div style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:var(--radius-md); padding:12px; display:flex; align-items:center; gap:12px;">
                  ${t.cover_url ? `<img src="${t.cover_url}" style="width:48px; height:48px; border-radius:4px; object-fit:cover;">` : '<div style="width:48px; height:48px; border-radius:4px; background:#282828;"></div>'}
                  <div style="flex:1; min-width:0;">
                    <div style="font-weight:700; font-size:0.88rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${escapeHtml(t.name)}</div>
                    <div style="font-size:0.78rem; color:var(--text-muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${escapeHtml(t.artist_names)}</div>
                    <button class="action-btn" style="margin-top:6px; font-size:0.75rem;" onclick="openTrackModal('${t.id}')">Inspect Country Streams</button>
                  </div>


                </div>


              `).join("")}
            </div>


          ` : ''}
        </div>


      `;
    } catch (e) {
      resContainer.innerHTML = `<div class="feed-empty text-red-500">Error searching Spotify: ${e.message}</div>`;
    }
  });

  document.getElementById("btn-inspect-artist")?.addEventListener("click", () => {
    const val = document.getElementById("inspector-input").value.trim();
    if (val) inspectArtist(val);
  });

  document.getElementById("btn-inspect-track")?.addEventListener("click", () => {
    const val = document.getElementById("inspector-input").value.trim();
    if (val) inspectTrack(val);
  });

  document.getElementById("btn-trigger-poll")?.addEventListener("click", async () => {
    const btn = document.getElementById("btn-trigger-poll");
    btn.innerHTML = `<span class="spinner"></span> Polling...`;
    try {
      const res = await fetch(`/api/live/poll?country=${currentCountry}`, { method: "POST" });
      const data = await res.json();
      btn.innerHTML = `<i data-lucide="zap"></i> Trigger Instant Poll`;
      if (window.lucide) lucide.createIcons();
      loadActivityFeed();
    } catch (e) {
      btn.innerHTML = `<i data-lucide="zap"></i> Error`;
    }
  });
}

// Auto-Refresh
function setupAutoRefresh() {
  const select = document.getElementById("auto-refresh-select") || autoRefreshSelect;
  if (!select) return;
  select.addEventListener("change", () => {
    if (autoRefreshTimer) clearInterval(autoRefreshTimer);
    const secs = parseInt(select.value, 10);
    if (secs > 0) {
      autoRefreshTimer = setInterval(() => {
        loadData();
      }, secs * 1000);
    }
  });
  // Trigger initial 60s
  if (autoRefreshTimer) clearInterval(autoRefreshTimer);
  autoRefreshTimer = setInterval(() => {
    loadData();
  }, 60000);
}

// Load Data dispatcher
async function loadData(fresh = false) {
  if (lastUpdatedTime) lastUpdatedTime.textContent = new Date().toLocaleTimeString();
  if (currentTab === "grid") {
    loadHomeShelves();
    await loadSpotifyGrid();
  } else if (currentTab === "daily") {
    await loadDailyChart(fresh);
  } else if (currentTab === "timeline") {
    await loadTimelineView();
  } else if (currentTab === "artists") {
    await loadArtists();
  } else if (currentTab === "listeners") {
    await loadListeners();
  } else if (currentTab === "official") {
    await loadOfficialCharts();
  } else if (currentTab === "african") {
    await loadAfricanData();
  } else if (currentTab === "billions") {
    await loadBillionsClub();
  } else if (currentTab === "compare") {
    await loadCompareView();
  } else if (currentTab === "calculator") {
    await loadCalculatorView();
  } else if (currentTab === "albums") {
    await loadAlbumsView();
  } else if (currentTab === "country-charts") {
    await loadCountryChartsView();
  } else if (currentTab === "songs-year") {
    await loadSongsByYearView();
  } else if (currentTab === "radar") {
    await loadRadarView();
  } else if (currentTab === "chartmasters") {
    await loadChartmasters();
  } else if (currentTab === "database") {
    await loadDatabaseView();
  } else if (currentTab === "activity") {
    await loadActivityFeed();
  }
}

let gridSelectedContinent = "";
let gridSelectedListenerRange = "";
let gridSelectedSort = "streams";

const _CONTINENT_COUNTRY_MAP = {
  africa: ["nigeria", "south africa", "ghana", "tanzania", "kenya", "senegal", "ivory coast", "cameroon", "congo", "egypt", "morocco", "uganda", "mali"],
  "north america": ["united states", "canada", "mexico", "puerto rico", "jamaica", "barbados", "trinidad and tobago", "dominican republic", "cuba"],
  "south america": ["brazil", "colombia", "argentina", "chile", "peru", "venezuela", "ecuador"],
  europe: ["united kingdom", "france", "germany", "spain", "italy", "sweden", "netherlands", "norway", "ireland", "belgium", "portugal", "denmark"],
  asia: ["south korea", "india", "japan", "philippines", "indonesia", "thailand", "china", "vietnam", "pakistan", "israel", "turkey", "australia", "new zealand"],
};

function _getListenerBounds(range) {
  if (range === "100m") return { min: 100_000_000, max: null, label: "100M+ Listeners" };
  if (range === "50m") return { min: 50_000_000, max: null, label: "50M+ Listeners" };
  if (range === "10m") return { min: 10_000_000, max: null, label: "10M+ Listeners" };
  if (range === "1m") return { min: 1_000_000, max: null, label: "1M+ Listeners" };
  if (range === "under1m") return { min: null, max: 1_000_000, label: "Under 1M Listeners" };
  return { min: null, max: null, label: "" };
}

function _matchesContinent(item, continent) {
  if (!continent) return true;
  const cKey = continent.toLowerCase();
  if (cKey === "africa" && item.is_african) return true;
  const countryLow = (item.country || "").toLowerCase();
  const list = _CONTINENT_COUNTRY_MAP[cKey] || [];
  return list.includes(countryLow);
}

async function populateGridFilters() {
  updateGridResetButton();
}

function openCountryPickerModal() {
  const modal = document.getElementById("country-picker-modal");
  if (modal) modal.classList.add("show");
}

function updateGridResetButton() {
  const resetBtn = document.getElementById("btn-grid-reset-filters");
  const labelEl = document.getElementById("grid-active-filter-label");
  const triggerBtn = document.getElementById("btn-open-country-picker");
  const triggerFlag = document.getElementById("search-filter-flag");
  const triggerLabel = document.getElementById("search-filter-label");

  const lBounds = _getListenerBounds(gridSelectedListenerRange);
  const parts = [];
  if (gridSelectedContinent) parts.push(gridSelectedContinent);
  if (lBounds.label) parts.push(lBounds.label);
  if (gridActiveFilter && gridActiveFilter !== "all") parts.push(gridActiveFilter.toUpperCase());

  if (triggerBtn && triggerFlag && triggerLabel) {
    if (gridSelectedContinent) {
      triggerFlag.textContent = gridSelectedContinent === "Africa" ? "🌍" : (gridSelectedContinent.includes("America") ? "🌎" : (gridSelectedContinent === "Europe" ? "🌍" : "🌏"));
      triggerLabel.textContent = gridSelectedContinent;
      triggerBtn.classList.add("has-active");
    } else if (lBounds.label) {
      triggerFlag.textContent = "🎧";
      triggerLabel.textContent = lBounds.label.replace(" Listeners", "");
      triggerBtn.classList.add("has-active");
    } else if (gridActiveFilter && gridActiveFilter !== "all") {
      triggerFlag.textContent = "🎛️";
      triggerLabel.textContent = gridActiveFilter.toUpperCase();
      triggerBtn.classList.add("has-active");
    } else {
      triggerFlag.textContent = "🎛️";
      triggerLabel.textContent = "Filters";
      triggerBtn.classList.remove("has-active");
    }
  }

  if (!resetBtn || !labelEl) return;
  if (parts.length > 0) {
    labelEl.textContent = `Clear: ${parts.join(" • ")}`;
    resetBtn.style.display = "inline-flex";
  } else {
    resetBtn.style.display = "none";
  }
}

function _applyGridOrSearchFilters() {
  updateGridResetButton();
  const searchInput = document.getElementById("grid-search-filter-input");
  const query = searchInput ? searchInput.value.trim() : "";
  if (query && _lastUniversalSearchData && _lastUniversalQuery === query) {
    renderUniversalSearchResults(_lastUniversalSearchData, query);
    return;
  }
  loadSpotifyGrid(true);
}

function selectGridContinent(continentName) {
  gridSelectedContinent = continentName || "";
  document.querySelectorAll("#continent-filter-grid .country-picker-card").forEach(card => {
    card.classList.toggle("active", (card.getAttribute("data-continent") || "") === gridSelectedContinent);
  });
  _applyGridOrSearchFilters();
}

function selectGridListeners(rangeKey) {
  gridSelectedListenerRange = rangeKey || "";
  document.querySelectorAll(".listener-pill").forEach(btn => {
    btn.classList.toggle("active", (btn.getAttribute("data-lrange") || "") === gridSelectedListenerRange);
  });
  _applyGridOrSearchFilters();
}

function selectGridTier(tier) {
  gridActiveFilter = tier || "all";
  document.querySelectorAll(".tier-pill[data-filter]").forEach(btn => {
    btn.classList.toggle("active", btn.getAttribute("data-filter") === gridActiveFilter);
  });
  _applyGridOrSearchFilters();
}

function selectGridSort(sortKey) {
  gridSelectedSort = sortKey || "streams";
  document.querySelectorAll(".sort-pill[data-sort]").forEach(btn => {
    btn.classList.toggle("active", btn.getAttribute("data-sort") === gridSelectedSort);
  });
  _applyGridOrSearchFilters();
}

function resetGridFilters() {
  gridSelectedContinent = "";
  gridSelectedListenerRange = "";
  gridActiveFilter = "all";
  gridSelectedSort = "streams";
  _universalSearchTypeFilter = "all";
  document.querySelectorAll("#continent-filter-grid .country-picker-card").forEach(card => card.classList.toggle("active", (card.getAttribute("data-continent") || "") === ""));
  document.querySelectorAll(".listener-pill").forEach(btn => btn.classList.toggle("active", (btn.getAttribute("data-lrange") || "") === ""));
  document.querySelectorAll(".tier-pill[data-filter]").forEach(btn => btn.classList.toggle("active", btn.getAttribute("data-filter") === "all"));
  document.querySelectorAll(".sort-pill[data-sort]").forEach(btn => btn.classList.toggle("active", btn.getAttribute("data-sort") === "streams"));
  _applyGridOrSearchFilters();
}

// ==========================================================================
// Spotify Home Horizontal Swipe Shelves (Albums, Earners, Regional Artists)
// ==========================================================================

function scrollShelf(shelfId, direction) {
  const container = document.getElementById(shelfId);
  if (!container) return;
  const scrollAmount = container.clientWidth * 0.75;
  container.scrollBy({ left: direction * scrollAmount, behavior: "smooth" });
}

let _homeShelvesLoaded = false;
async function loadHomeShelves() {
  if (_homeShelvesLoaded) return;
  try {
    const res = await fetch("/api/home/shelves");
    if (!res.ok) return;
    const data = await res.json();
    _homeShelvesLoaded = true;

    // 1. Render Spotify Billions Club (1B+ Milestone Tracks)
    const billionsEl = document.getElementById("shelf-billions");
    if (billionsEl && data.top_billions && data.top_billions.length > 0) {
      billionsEl.innerHTML = data.top_billions.map((trk, idx) => `
        <a class="spotify-shelf-card" href="/song/${seoSlug(trk.artist_name)}/${seoSlug(trk.title)}-streams" onclick="if(!event.ctrlKey && !event.metaKey && !event.shiftKey){event.preventDefault(); openArtistModal('${escapeHtml(trk.artist_name)}');}" style="text-decoration:none; color:inherit;">
          <div class="shelf-media-wrap">
            ${trk.cover_url ? `
              <img class="shelf-media-img" src="${escapeHtml(trk.cover_url)}" alt="${escapeHtml(trk.title)}" loading="lazy" onerror="this.src='/static/placeholder.png'">
              <span style="position:absolute; top:8px; left:8px; background:rgba(15,23,42,0.85); color:#38bdf8; border:1px solid rgba(56,189,248,0.4); font-size:0.65rem; font-weight:900; padding:2px 7px; border-radius:6px; backdrop-filter:blur(6px);">#${idx+1} • 1B+</span>
            ` : `
              <div style="width:100%; height:100%; background:linear-gradient(135deg, #1e1b4b 0%, #312e81 50%, #4338ca 100%); display:flex; flex-direction:column; align-items:center; justify-content:center; padding:12px; text-align:center;">
                <span style="font-size:1.8rem; margin-bottom:4px;">💎</span>
                <span style="font-size:0.75rem; font-weight:900; color:#38bdf8; letter-spacing:0.5px;">1 BILLION+</span>
                <span style="font-size:0.65rem; color:#c7d2fe; margin-top:2px; font-family:var(--font-mono);">#${idx+1} Certified</span>
              </div>
            `}
            <button class="shelf-play-btn" title="Inspect ${escapeHtml(trk.artist_name)}" aria-label="Play">
              <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>
            </button>
          </div>
          <div class="shelf-card-title" title="${escapeHtml(trk.title)}">${escapeHtml(trk.title)}</div>
          <div class="shelf-card-sub" title="${escapeHtml(trk.artist_name)}">${escapeHtml(trk.artist_name)}</div>
          <span class="shelf-pill-badge" style="background:rgba(56,189,248,0.18); color:#38bdf8; font-weight:800;">${formatCompact(trk.total_streams)} streams</span>
        </a>
      `).join("");
    }

    // 2. Render Top Albums
    const albumsEl = document.getElementById("shelf-albums");
    if (albumsEl && data.top_albums && data.top_albums.length > 0) {
      albumsEl.innerHTML = data.top_albums.map(alb => `
        <a class="spotify-shelf-card" href="/album/${seoSlug(alb.artist_name)}/${seoSlug(alb.title)}-streams" onclick="if(!event.ctrlKey && !event.metaKey && !event.shiftKey){event.preventDefault(); openAlbumModal('${escapeHtml(alb.id || alb.title)}', '${escapeHtml(alb.title)}', '${escapeHtml(alb.artist_name || '')}', '${escapeHtml(alb.cover_url || '')}', ${alb.total_streams || 0}, '${escapeHtml(alb.release_year || '')}');}" style="text-decoration:none; color:inherit;">
          <div class="shelf-media-wrap">
            <img class="shelf-media-img" src="${escapeHtml(alb.cover_url || '/static/placeholder.png')}" alt="${escapeHtml(alb.title)}" loading="lazy" onerror="this.src='/static/placeholder.png'">
            <button class="shelf-play-btn" title="Inspect ${escapeHtml(alb.artist_name)}" aria-label="Play">
              <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>
            </button>
          </div>
          <div class="shelf-card-title" title="${escapeHtml(alb.title)}">${escapeHtml(alb.title)}</div>
          <div class="shelf-card-sub" title="${escapeHtml(alb.artist_name)}">${escapeHtml(alb.artist_name)}</div>
          <span class="shelf-pill-badge" style="background:rgba(29,185,84,0.15); color:#1ed760;">${formatCompact(alb.total_streams)} streams</span>
        </a>
      `).join("");
    }

    // 3. Render Top Royalty Earners
    const earnersEl = document.getElementById("shelf-earners");
    if (earnersEl && data.top_earners && data.top_earners.length > 0) {
      earnersEl.innerHTML = data.top_earners.map((earner, idx) => `
        <a class="spotify-shelf-card" href="/artist/${seoSlug(earner.name)}-spotify-streams" onclick="if(!event.ctrlKey && !event.metaKey && !event.shiftKey){event.preventDefault(); openArtistModal('${escapeHtml(earner.name)}');}" style="text-decoration:none; color:inherit;">
          <div class="shelf-media-wrap is-artist">
            <img class="shelf-media-img" src="${escapeHtml(earner.image_url || '/static/placeholder.png')}" alt="${escapeHtml(earner.name)}" loading="lazy" onerror="this.src='/static/placeholder.png'">
            <button class="shelf-play-btn" title="Inspect ${escapeHtml(earner.name)}" aria-label="Play">
              <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>
            </button>
          </div>
          <div class="shelf-card-title" title="${escapeHtml(earner.name)}">#${idx+1} ${escapeHtml(earner.name)} ${escapeHtml(earner.flag || '')}</div>
          <div class="shelf-card-sub">${formatCompact(earner.total_streams)} streams</div>
          <span class="shelf-pill-badge" style="background:rgba(16,185,129,0.2); color:#10b981; font-weight:800;">${escapeHtml(earner.est_payout_compact)} Est. Payout</span>
        </a>
      `).join("");
    }

    // 4. Render Top Female Queens
    const femaleEl = document.getElementById("shelf-female");
    if (femaleEl && data.top_female && data.top_female.length > 0) {
      femaleEl.innerHTML = data.top_female.map((art, idx) => `
        <a class="spotify-shelf-card" href="/artist/${seoSlug(art.name)}-spotify-streams" onclick="if(!event.ctrlKey && !event.metaKey && !event.shiftKey){event.preventDefault(); openArtistModal('${escapeHtml(art.name)}');}" style="text-decoration:none; color:inherit;">
          <div class="shelf-media-wrap is-artist">
            <img class="shelf-media-img" src="${escapeHtml(art.image_url || '/static/placeholder.png')}" alt="${escapeHtml(art.name)}" loading="lazy" onerror="this.src='/static/placeholder.png'">
            <button class="shelf-play-btn" title="Inspect ${escapeHtml(art.name)}" aria-label="Play">
              <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>
            </button>
          </div>
          <div class="shelf-card-title" title="${escapeHtml(art.name)}">👑 ${escapeHtml(art.name)}</div>
          <div class="shelf-card-sub">${escapeHtml(art.country || 'Global Queen')}</div>
          <span class="shelf-pill-badge" style="background:rgba(236,72,153,0.18); color:#f472b6; font-weight:800;">${formatCompact(art.total_streams)} streams</span>
        </a>
      `).join("");
    }

    // 5. Render Viral Daily Velocity Hits
    const viralEl = document.getElementById("shelf-viral");
    if (viralEl && data.top_viral && data.top_viral.length > 0) {
      viralEl.innerHTML = data.top_viral.map((trk, idx) => `
        <a class="spotify-shelf-card" href="/song/${seoSlug(trk.artist_name)}/${seoSlug(trk.title)}-streams" onclick="if(!event.ctrlKey && !event.metaKey && !event.shiftKey){event.preventDefault(); openArtistModal('${escapeHtml(trk.artist_name)}');}" style="text-decoration:none; color:inherit;">
          <div class="shelf-media-wrap">
            ${trk.cover_url ? `
              <img class="shelf-media-img" src="${escapeHtml(trk.cover_url)}" alt="${escapeHtml(trk.title)}" loading="lazy" onerror="this.src='/static/placeholder.png'">
              <span style="position:absolute; top:8px; left:8px; background:rgba(15,23,42,0.85); color:#fb923c; border:1px solid rgba(249,115,22,0.45); font-size:0.65rem; font-weight:900; padding:2px 7px; border-radius:6px; backdrop-filter:blur(6px);">🔥 +${formatCompact(trk.daily_streams)}/d</span>
            ` : `
              <div style="width:100%; height:100%; background:linear-gradient(135deg, #7c2d12 0%, #ea580c 50%, #f97316 100%); display:flex; flex-direction:column; align-items:center; justify-content:center; padding:12px; text-align:center;">
                <span style="font-size:1.8rem; margin-bottom:4px;">🚀</span>
                <span style="font-size:0.75rem; font-weight:900; color:#fed7aa; letter-spacing:0.5px;">VIRAL SURGE</span>
                <span style="font-size:0.65rem; color:#ffedd5; margin-top:2px; font-family:var(--font-mono);">+${formatCompact(trk.daily_streams)}/day</span>
              </div>
            `}
            <button class="shelf-play-btn" title="Inspect ${escapeHtml(trk.artist_name)}" aria-label="Play">
              <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>
            </button>
          </div>
          <div class="shelf-card-title" title="${escapeHtml(trk.title)}">${escapeHtml(trk.title)}</div>
          <div class="shelf-card-sub" title="${escapeHtml(trk.artist_name)}">${escapeHtml(trk.artist_name)}</div>
          <span class="shelf-pill-badge" style="background:rgba(249,115,22,0.2); color:#fb923c; font-weight:800;">+${formatNum(trk.daily_streams)} today</span>
        </a>
      `).join("");
    }

    // 6. Render Top African Giants
    const africanEl = document.getElementById("shelf-african");
    if (africanEl && data.top_african && data.top_african.length > 0) {
      africanEl.innerHTML = data.top_african.map(art => `
        <a class="spotify-shelf-card" href="/artist/${seoSlug(art.name)}-spotify-streams" onclick="if(!event.ctrlKey && !event.metaKey && !event.shiftKey){event.preventDefault(); openArtistModal('${escapeHtml(art.name)}');}" style="text-decoration:none; color:inherit;">
          <div class="shelf-media-wrap is-artist">
            <img class="shelf-media-img" src="${escapeHtml(art.image_url || '/static/placeholder.png')}" alt="${escapeHtml(art.name)}" loading="lazy" onerror="this.src='/static/placeholder.png'">
            <button class="shelf-play-btn" title="Inspect ${escapeHtml(art.name)}" aria-label="Play">
              <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>
            </button>
          </div>
          <div class="shelf-card-title" title="${escapeHtml(art.name)}">${escapeHtml(art.flag || '🇳🇬')} ${escapeHtml(art.name)}</div>
          <div class="shelf-card-sub">${escapeHtml(art.country || 'Africa')}</div>
          <span class="shelf-pill-badge" style="background:rgba(245,158,11,0.15); color:#f59e0b;">${formatCompact(art.total_streams)} streams</span>
        </a>
      `).join("");
    }

    // 7. Render Asian & K-Pop Stars
    const asianEl = document.getElementById("shelf-asian");
    if (asianEl && data.top_asian && data.top_asian.length > 0) {
      asianEl.innerHTML = data.top_asian.map(art => `
        <a class="spotify-shelf-card" href="/artist/${seoSlug(art.name)}-spotify-streams" onclick="if(!event.ctrlKey && !event.metaKey && !event.shiftKey){event.preventDefault(); openArtistModal('${escapeHtml(art.name)}');}" style="text-decoration:none; color:inherit;">
          <div class="shelf-media-wrap is-artist">
            <img class="shelf-media-img" src="${escapeHtml(art.image_url || '/static/placeholder.png')}" alt="${escapeHtml(art.name)}" loading="lazy" onerror="this.src='/static/placeholder.png'">
            <button class="shelf-play-btn" title="Inspect ${escapeHtml(art.name)}" aria-label="Play">
              <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>
            </button>
          </div>
          <div class="shelf-card-title" title="${escapeHtml(art.name)}">✨ ${escapeHtml(art.name)}</div>
          <div class="shelf-card-sub">${escapeHtml(art.country || 'Asia')}</div>
          <span class="shelf-pill-badge" style="background:rgba(217,70,239,0.18); color:#e879f9; font-weight:800;">${formatCompact(art.total_streams)} streams</span>
        </a>
      `).join("");
    }

    // 8. Render Decade Legends
    const legendsEl = document.getElementById("shelf-legends");
    if (legendsEl && data.top_legends && data.top_legends.length > 0) {
      legendsEl.innerHTML = data.top_legends.map(art => `
        <a class="spotify-shelf-card" href="/artist/${seoSlug(art.name)}-spotify-streams" onclick="if(!event.ctrlKey && !event.metaKey && !event.shiftKey){event.preventDefault(); openArtistModal('${escapeHtml(art.name)}');}" style="text-decoration:none; color:inherit;">
          <div class="shelf-media-wrap is-artist">
            <img class="shelf-media-img" src="${escapeHtml(art.image_url || '/static/placeholder.png')}" alt="${escapeHtml(art.name)}" loading="lazy" onerror="this.src='/static/placeholder.png'">
            <button class="shelf-play-btn" title="Inspect ${escapeHtml(art.name)}" aria-label="Play">
              <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>
            </button>
          </div>
          <div class="shelf-card-title" title="${escapeHtml(art.name)}">🎸 ${escapeHtml(art.name)}</div>
          <div class="shelf-card-sub">${escapeHtml(art.country || 'Rock Legend')}</div>
          <span class="shelf-pill-badge" style="background:rgba(148,163,184,0.18); color:#cbd5e1; font-weight:800;">${formatCompact(art.total_streams)} streams</span>
        </a>
      `).join("");
    }

    // 9. Render Top US Hitmakers
    const usEl = document.getElementById("shelf-us");
    if (usEl && data.top_us && data.top_us.length > 0) {
      usEl.innerHTML = data.top_us.map(art => `
        <a class="spotify-shelf-card" href="/artist/${seoSlug(art.name)}-spotify-streams" onclick="if(!event.ctrlKey && !event.metaKey && !event.shiftKey){event.preventDefault(); openArtistModal('${escapeHtml(art.name)}');}" style="text-decoration:none; color:inherit;">
          <div class="shelf-media-wrap is-artist">
            <img class="shelf-media-img" src="${escapeHtml(art.image_url || '/static/placeholder.png')}" alt="${escapeHtml(art.name)}" loading="lazy" onerror="this.src='/static/placeholder.png'">
            <button class="shelf-play-btn" title="Inspect ${escapeHtml(art.name)}" aria-label="Play">
              <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>
            </button>
          </div>
          <div class="shelf-card-title" title="${escapeHtml(art.name)}">🇺🇸 ${escapeHtml(art.name)}</div>
          <div class="shelf-card-sub">United States</div>
          <span class="shelf-pill-badge" style="background:rgba(56,189,248,0.15); color:#38bdf8;">${formatCompact(art.total_streams)} streams</span>
        </a>
      `).join("");
    }

    // 10. Render Top Latin & South American Stars
    const saEl = document.getElementById("shelf-sa");
    if (saEl && data.top_south_america && data.top_south_america.length > 0) {
      saEl.innerHTML = data.top_south_america.map(art => `
        <a class="spotify-shelf-card" href="/artist/${seoSlug(art.name)}-spotify-streams" onclick="if(!event.ctrlKey && !event.metaKey && !event.shiftKey){event.preventDefault(); openArtistModal('${escapeHtml(art.name)}');}" style="text-decoration:none; color:inherit;">
          <div class="shelf-media-wrap is-artist">
            <img class="shelf-media-img" src="${escapeHtml(art.image_url || '/static/placeholder.png')}" alt="${escapeHtml(art.name)}" loading="lazy" onerror="this.src='/static/placeholder.png'">
            <button class="shelf-play-btn" title="Inspect ${escapeHtml(art.name)}" aria-label="Play">
              <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>
            </button>
          </div>
          <div class="shelf-card-title" title="${escapeHtml(art.name)}">${escapeHtml(art.flag || '🌎')} ${escapeHtml(art.name)}</div>
          <div class="shelf-card-sub">${escapeHtml(art.country || 'Latin America')}</div>
          <span class="shelf-pill-badge" style="background:rgba(236,72,153,0.15); color:#ec4899;">${formatCompact(art.total_streams)} streams</span>
        </a>
      `).join("");
    }

    // 11. Render Top UK & European Icons
    const europeEl = document.getElementById("shelf-europe");
    if (europeEl && data.top_europe && data.top_europe.length > 0) {
      europeEl.innerHTML = data.top_europe.map(art => `
        <a class="spotify-shelf-card" href="/artist/${seoSlug(art.name)}-spotify-streams" onclick="if(!event.ctrlKey && !event.metaKey && !event.shiftKey){event.preventDefault(); openArtistModal('${escapeHtml(art.name)}');}" style="text-decoration:none; color:inherit;">
          <div class="shelf-media-wrap is-artist">
            <img class="shelf-media-img" src="${escapeHtml(art.image_url || '/static/placeholder.png')}" alt="${escapeHtml(art.name)}" loading="lazy" onerror="this.src='/static/placeholder.png'">
            <button class="shelf-play-btn" title="Inspect ${escapeHtml(art.name)}" aria-label="Play">
              <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>
            </button>
          </div>
          <div class="shelf-card-title" title="${escapeHtml(art.name)}">${escapeHtml(art.flag || '🌍')} ${escapeHtml(art.name)}</div>
          <div class="shelf-card-sub">${escapeHtml(art.country || 'Europe')}</div>
          <span class="shelf-pill-badge" style="background:rgba(168,85,247,0.15); color:#c084fc;">${formatCompact(art.total_streams)} streams</span>
        </a>
      `).join("");
    }

    // Apply frontend-only daily rotation (changes automatically every day at 00:00 UTC, zero backend impact)
    applyDailyHomepageRotation();

    // Initialize SEO Cluster Filtering and update Lucide icons
    setupSeoClusterFilter();
    if (window.lucide) window.lucide.createIcons();
  } catch (err) {
    console.warn("Could not load home shelves:", err);
  }
}

function seoSlug(str) {
  return String(str || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "item";
}

function getDailySeedInt() {
  const dateStr = new Date().toISOString().slice(0, 10); // YYYY-MM-DD UTC
  let hash = 0;
  for (let i = 0; i < dateStr.length; i++) {
    hash = ((hash << 5) - hash) + dateStr.charCodeAt(i);
    hash |= 0;
  }
  return Math.abs(hash);
}

function applyDailyHomepageRotation() {
  const seed = getDailySeedInt();

  // 1. Rotate curated regional/genre shelves items deterministically by day
  // (Ranked global shelves like Billions, Albums, Earners, Viral stay in exact #1, #2, #3 order)
  const rotatableShelfIds = [
    "shelf-african", "shelf-female", "shelf-asian",
    "shelf-legends", "shelf-us", "shelf-sa", "shelf-europe"
  ];
  rotatableShelfIds.forEach((id, sIdx) => {
    const el = document.getElementById(id);
    if (!el || el.children.length < 3) return;
    const cards = Array.from(el.children);
    const offset = (seed + sIdx * 3) % cards.length;
    if (offset > 0) {
      const rotated = cards.slice(offset).concat(cards.slice(0, offset));
      rotated.forEach(c => el.appendChild(c));
    }
  });

  // 2. Rotate vertical shelf order daily (keep Viral or Billions first, rotate the rest)
  const container = document.getElementById("spotify-home-shelves");
  if (!container) return;
  const sections = Array.from(container.querySelectorAll(".shelf-section"));
  if (sections.length < 4) return;

  const anchorId = (seed % 2 === 0) ? "shelf-section-billions" : "shelf-section-viral";
  const anchorEl = sections.find(s => s.id === anchorId) || sections[0];
  const rest = sections.filter(s => s !== anchorEl);
  const shift = seed % rest.length;
  const rotatedSections = [anchorEl].concat(rest.slice(shift), rest.slice(0, shift));
  rotatedSections.forEach(sec => container.appendChild(sec));
}

// SEO Search Cluster Filter logic (Google Ads Search Intent Navigation)
function setupSeoClusterFilter() {
  document.querySelectorAll(".seo-cluster-pill").forEach(pill => {
    pill.addEventListener("click", () => {
      document.querySelectorAll(".seo-cluster-pill").forEach(p => p.classList.remove("active"));
      pill.classList.add("active");
      const cluster = pill.getAttribute("data-cluster") || "all";
      filterShelvesByCluster(cluster);
    });
  });
}

function filterShelvesByCluster(cluster) {
  const sections = document.querySelectorAll(".shelf-section");
  let foundFirst = false;
  sections.forEach(sec => {
    const group = sec.getAttribute("data-cluster-group") || "";
    if (cluster === "all" || group.includes(cluster)) {
      sec.style.display = "block";
      if (!foundFirst && cluster !== "all") {
        foundFirst = true;
        setTimeout(() => {
          sec.scrollIntoView({ behavior: "smooth", block: "start" });
        }, 50);
      }
    } else {
      sec.style.display = "none";
    }
  });
}

// 0. Spotify Desktop Library Grid View (1,000+ Artists with Infinite Scroll)
let gridOffset = 0;
const GRID_LIMIT = 40;
let gridTotalCount = 0;
let gridHasMore = true;
let isGridLoadingMore = false;
let gridSearchDebounceTimer = null;
let gridObserver = null;

async function loadSpotifyGrid(reset = true) {
  const container = document.getElementById("spotify-library-grid-container");
  const loadMoreBtn = document.getElementById("btn-grid-load-more");
  const shownCountEl = document.getElementById("grid-shown-count");
  const totalCountEl = document.getElementById("grid-total-count");

  const searchInput = document.getElementById("grid-search-filter-input");
  const query = searchInput ? searchInput.value.trim() : "";

  if (query) {
    if (reset) {
      triggerUniversalSearch(query);
    }
    return;
  }

  if (reset) {
    gridOffset = 0;
    gridData = [];
    if (container) {
      container.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Loading artists & verified catalog from database...</div>`;
    }
    if (loadMoreBtn) loadMoreBtn.style.display = "none";
  }
  const lBounds = _getListenerBounds(gridSelectedListenerRange);
  const selectedSort = gridSelectedSort || "streams";

  try {
    let url = `/api/spotify/grid?offset=${gridOffset}&limit=${GRID_LIMIT}&filter=${encodeURIComponent(gridActiveFilter)}&sort=${encodeURIComponent(selectedSort)}`;
    if (query) url += `&q=${encodeURIComponent(query)}`;
    if (gridSelectedContinent) url += `&continent=${encodeURIComponent(gridSelectedContinent)}`;
    if (lBounds.min !== null) url += `&min_listeners=${lBounds.min}`;
    if (lBounds.max !== null) url += `&max_listeners=${lBounds.max}`;
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    const items = data.items || (Array.isArray(data) ? data : []);
    gridTotalCount = data.total ?? items.length;
    gridHasMore = data.has_more ?? (items.length >= GRID_LIMIT);

    if (reset) {
      gridData = items;
      renderSpotifyGrid(gridData);
    } else {
      gridData = gridData.concat(items);
      appendSpotifyGrid(items);
    }

    if (shownCountEl) shownCountEl.textContent = gridData.length.toLocaleString();
    if (totalCountEl) totalCountEl.textContent = gridTotalCount.toLocaleString();

    if (loadMoreBtn) {
      loadMoreBtn.style.display = gridHasMore ? "inline-flex" : "none";
      loadMoreBtn.innerHTML = `<span>Load More Artists (+${GRID_LIMIT})</span>`;
    }

    if (gridData.length > 0 && topTrackPreview) {
      topTrackPreview.textContent = `${gridData[0].name} • ${formatCompact(gridData[0].total_streams)} streams`;
    }

    // Setup or re-bind sentinel for infinite scroll
    setupGridInfiniteScroll();

  } catch (e) {
    if (reset && container) {
      container.innerHTML = `<div class="loading-cell text-red-500">Error loading artists: ${e.message}<br><button class="btn btn-secondary" style="margin-top:10px;" onclick="loadSpotifyGrid(true)">Retry</button></div>`;
    }
  } finally {
    isGridLoadingMore = false;
  }
}

async function loadMoreArtists() {
  if (isGridLoadingMore || !gridHasMore) return;
  isGridLoadingMore = true;

  const loadMoreBtn = document.getElementById("btn-grid-load-more");
  if (loadMoreBtn) {
    loadMoreBtn.innerHTML = `<span class="spinner inline-spinner"></span> Loading Artists...`;
  }

  gridOffset += GRID_LIMIT;
  await loadSpotifyGrid(false);
}

function setupGridInfiniteScroll() {
  const sentinel = document.getElementById("grid-infinite-scroll-sentinel");
  if (!sentinel) return;

  if (gridObserver) {
    gridObserver.disconnect();
  }

  gridObserver = new IntersectionObserver((entries) => {
    if (entries[0] && entries[0].isIntersecting && gridHasMore && !isGridLoadingMore) {
      loadMoreArtists();
    }
  }, { rootMargin: "350px" });

  gridObserver.observe(sentinel);
}

function generateArtistCardHtml(item) {
  const avatar = item.image_url || (item.id && item.id.length === 22 ? `/api/spotify/image?id=${item.id}` : '/static/placeholder.png');
  const aid = item.id || item.name;
  const metricText = (gridSelectedSort === "listeners" || item._showListeners) && item.monthly_listeners
    ? `${formatCompact(item.monthly_listeners)} listeners`
    : (item.total_streams ? `${formatCompact(item.total_streams)} streams` : (item.genre || 'Artist'));
  return `
    <div class="spotify-card is-artist" onmouseenter="prefetchArtistModal('${escapeHtml(aid)}')" onclick="openArtistModal('${escapeHtml(aid)}')" title="Click to view analytics for ${escapeHtml(item.name)}">
      <div class="spotify-card-img-wrapper">
        <img src="${avatar}" 
             alt="${escapeHtml(item.name)}" 
             class="spotify-card-img" 
             loading="lazy"
             onerror="this.src='/static/placeholder.png'">
        <button class="spotify-play-btn" title="Inspect Streams" onclick="event.stopPropagation(); openArtistModal('${escapeHtml(aid)}')">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="m7.05 3.606 13.49 7.788a.7.7 0 0 1 0 1.212L7.05 20.394A.7.7 0 0 1 6 19.788V4.212a.7.7 0 0 1 1.05-.606z"/></svg>
        </button>
      </div>
      <div class="spotify-card-title">${escapeHtml(item.name)}</div>
      <div class="spotify-card-subtitle" style="font-size:0.75rem; color:var(--spotify-green); font-weight:700;">${escapeHtml(metricText)}</div>
    </div>
  `;
}

function renderSpotifyGrid(items) {
  const container = document.getElementById("spotify-library-grid-container");
  if (!container) return;
  if (!items || !items.length) {
    const qInput = document.getElementById("grid-search-filter-input");
    const qVal = qInput ? qInput.value.trim() : "";
    container.innerHTML = `
      <div class="feed-empty" style="grid-column:1/-1; text-align:center; padding:40px 16px; color:var(--text-muted);">
        <h3 style="color:var(--text-main); font-size:1.1rem; margin-bottom:8px;">No matching artists found</h3>
        <p style="font-size:0.86rem; max-width:420px; margin:0 auto 14px;">
          ${qVal ? `We couldn't find "${escapeHtml(qVal)}" in the local database.` : 'Try clearing your filters.'}
        </p>
        ${qVal ? `
          <button class="btn btn-primary" style="margin:0 auto;" onclick="triggerUniversalSearch('${escapeHtml(qVal)}')">
            <span>✨ Deep Search Live Spotify & YouTube</span>
          </button>
        ` : `<button class="btn btn-secondary" onclick="resetGridFilters()">Reset Filters</button>`}
      </div>
    `;
    if (window.lucide) lucide.createIcons();
    return;
  }

  // On default landing view (no active filters or search), render Spotify-style horizontal swipe shelves!
  const isDefaultLanding = !gridSelectedContinent && !gridSelectedListenerRange && (!gridActiveFilter || gridActiveFilter === "all") && gridSelectedSort === "streams";
  if (isDefaultLanding && items.length >= 10) {
    const topGlobal = items.slice(0, 12);
    const africanShelf = items.filter(a => a.is_african && ["Nigeria", "South Africa", "Ghana", "Tanzania", "Kenya"].includes(a.country || "")).slice(0, 12);
    const listenersShelf = [...items].filter(a => (a.monthly_listeners || 0) > 0).sort((a, b) => (b.monthly_listeners || 0) - (a.monthly_listeners || 0)).slice(0, 12);
    const remainingGrid = items.slice(12);

    let html = `<div class="spotify-shelves-wrap">`;

    html += `
      <div class="spotify-shelf">
        <div class="spotify-shelf-header">
          <h3 class="spotify-shelf-title">🔥 Top Global Artists</h3>
          <button class="spotify-shelf-link" onclick="selectGridSort('streams')">Swipe →</button>
        </div>
        <div class="spotify-shelf-rail">${topGlobal.map(generateArtistCardHtml).join("")}</div>
      </div>
    `;

    if (africanShelf.length > 0) {
      html += `
        <div class="spotify-shelf">
          <div class="spotify-shelf-header">
            <h3 class="spotify-shelf-title">🌍 African Giants</h3>
            <button class="spotify-shelf-link" onclick="selectGridContinent('Africa')">See all →</button>
          </div>
          <div class="spotify-shelf-rail">${africanShelf.map(generateArtistCardHtml).join("")}</div>
        </div>
      `;
    }

    if (listenersShelf.length > 0) {
      html += `
        <div class="spotify-shelf">
          <div class="spotify-shelf-header">
            <h3 class="spotify-shelf-title">🎧 Monthly Listener Leaders</h3>
            <button class="spotify-shelf-link" onclick="selectGridSort('listeners')">See all →</button>
          </div>
          <div class="spotify-shelf-rail">${listenersShelf.map(a => generateArtistCardHtml({ ...a, _showListeners: true })).join("")}</div>
        </div>
      `;
    }

    html += `
      <div class="spotify-shelf">
        <div class="spotify-shelf-header">
          <h3 class="spotify-shelf-title">✨ Explore Catalog</h3>
        </div>
      </div>
    </div>`;

    container.innerHTML = html + remainingGrid.map(generateArtistCardHtml).join("");
    return;
  }

  container.innerHTML = items.map(generateArtistCardHtml).join("");
}

let _lastUniversalSearchData = null;
let _lastUniversalQuery = "";
let _universalSearchTypeFilter = "all";

function setUniversalTypeFilter(typeKey) {
  _universalSearchTypeFilter = typeKey || "all";
  if (_lastUniversalSearchData && _lastUniversalQuery) {
    renderUniversalSearchResults(_lastUniversalSearchData, _lastUniversalQuery);
  }
}

async function triggerUniversalSearch(query) {
  const container = document.getElementById("spotify-library-grid-container");
  if (!container || !query) return;
  const sDropdown = document.getElementById("search-suggestions-dropdown");
  if (sDropdown) sDropdown.style.display = "none";
  container.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Universal search across music albums, artists, tracks & videos for "${escapeHtml(query)}"...</div>`;
  try {
    const res = await fetch(`/api/search/universal?q=${encodeURIComponent(query)}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    _lastUniversalSearchData = data;
    _lastUniversalQuery = query;
    renderUniversalSearchResults(data, query);
  } catch (e) {
    container.innerHTML = `<div class="loading-cell text-red-500">Universal search error: ${e.message}</div>`;
  }
}

function renderUniversalSearchResults(data, query) {
  const container = document.getElementById("spotify-library-grid-container");
  if (!container) return;

  let albums = [...(data.albums || [])];
  let artists = [...(data.artists || [])];
  let tracks = [...(data.tracks || [])];
  let videos = [...(data.videos || [])];

  // Deduplicate artists by normalized name (preferring verified avatar & highest streams)
  const _seenArtNames = new Map();
  const _dedupedArts = [];
  for (const a of artists) {
    const norm = (a.name || "").toLowerCase().replace(/[^a-z0-9]/g, "");
    if (!norm) { _dedupedArts.push(a); continue; }
    if (!_seenArtNames.has(norm)) {
      _seenArtNames.set(norm, a);
      _dedupedArts.push(a);
    } else {
      const existing = _seenArtNames.get(norm);
      if ((a.total_streams || 0) > (existing.total_streams || 0)) {
        const idx = _dedupedArts.indexOf(existing);
        if (idx !== -1) _dedupedArts[idx] = a;
        _seenArtNames.set(norm, a);
      }
    }
  }
  artists = _dedupedArts;

  if (gridSelectedContinent) {
    const matchedArtistNames = new Set(
      artists.filter(a => _matchesContinent(a, gridSelectedContinent)).map(a => (a.name || "").toLowerCase())
    );
    artists = artists.filter(a => _matchesContinent(a, gridSelectedContinent));
    albums = albums.filter(alb => {
      const aName = (alb.artist || alb.artist_name || "").toLowerCase();
      return _matchesContinent(alb, gridSelectedContinent) || matchedArtistNames.has(aName);
    });
    tracks = tracks.filter(t => {
      const tName = (t.artist_name || "").toLowerCase();
      return _matchesContinent(t, gridSelectedContinent) || matchedArtistNames.has(tName);
    });
  }

  const lBounds = _getListenerBounds(gridSelectedListenerRange);
  if (lBounds.min !== null || lBounds.max !== null) {
    artists = artists.filter(a => {
      const ml = a.monthly_listeners || 0;
      if (lBounds.min !== null && ml < lBounds.min) return false;
      if (lBounds.max !== null && ml >= lBounds.max) return false;
      return true;
    });
  }

  if (gridActiveFilter === "african") {
    artists = artists.filter(a => a.is_african);
    albums = albums.filter(a => a.is_african);
    tracks = tracks.filter(t => t.is_african);
  } else if (gridActiveFilter === "1b") {
    artists = artists.filter(a => (a.total_streams || 0) >= 1_000_000_000 || (a.tracks_over_1b || 0) > 0);
    tracks = tracks.filter(t => (t.total_streams || 0) >= 1_000_000_000);
    albums = albums.filter(a => (a.total_streams || 0) >= 1_000_000_000);
  } else if (gridActiveFilter === "100m") {
    artists = artists.filter(a => (a.songs_over_100m || a.tracks_over_100m || 0) > 0 || (a.total_streams || 0) >= 100_000_000);
    tracks = tracks.filter(t => (t.total_streams || 0) >= 100_000_000);
    albums = albums.filter(a => (a.total_streams || 0) >= 100_000_000);
  }

  const sortFn = (a, b) => {
    if (gridSelectedSort === "daily") return (b.daily_streams || 0) - (a.daily_streams || 0);
    if (gridSelectedSort === "listeners") return (b.monthly_listeners || 0) - (a.monthly_listeners || 0);
    if (gridSelectedSort === "100m") return (b.songs_over_100m || b.tracks_over_100m || 0) - (a.songs_over_100m || a.tracks_over_100m || 0);
    return (b.total_streams || 0) - (a.total_streams || 0);
  };
  artists.sort(sortFn);
  albums.sort(sortFn);
  tracks.sort(sortFn);

  const counts = {
    all: albums.length + artists.length + tracks.length + videos.length,
    albums: albums.length,
    artists: artists.length,
    tracks: tracks.length,
    videos: videos.length,
  };

  if (_universalSearchTypeFilter === "albums") { artists = []; tracks = []; videos = []; }
  else if (_universalSearchTypeFilter === "artists") { albums = []; tracks = []; videos = []; }
  else if (_universalSearchTypeFilter === "tracks") { albums = []; artists = []; videos = []; }
  else if (_universalSearchTypeFilter === "videos") { albums = []; artists = []; tracks = []; }

  const shownCountEl = document.getElementById("grid-shown-count");
  const totalCountEl = document.getElementById("grid-total-count");
  const totalMatches = albums.length + artists.length + tracks.length;
  if (shownCountEl) shownCountEl.textContent = totalMatches.toLocaleString();
  if (totalCountEl) totalCountEl.textContent = counts.all.toLocaleString();

  let html = `
    <div style="grid-column: 1 / -1; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-bottom:14px;">
      <div class="tier-pills-scroll">
        <button class="tier-pill ${_universalSearchTypeFilter === 'all' ? 'active' : ''}" onclick="setUniversalTypeFilter('all')">All (${counts.all})</button>
        <button class="tier-pill ${_universalSearchTypeFilter === 'albums' ? 'active' : ''}" onclick="setUniversalTypeFilter('albums')">💿 Albums (${counts.albums})</button>
        <button class="tier-pill ${_universalSearchTypeFilter === 'artists' ? 'active' : ''}" onclick="setUniversalTypeFilter('artists')">👤 Artists (${counts.artists})</button>
        <button class="tier-pill ${_universalSearchTypeFilter === 'tracks' ? 'active' : ''}" onclick="setUniversalTypeFilter('tracks')">🎵 Songs (${counts.tracks})</button>
        ${counts.videos ? `<button class="tier-pill ${_universalSearchTypeFilter === 'videos' ? 'active' : ''}" onclick="setUniversalTypeFilter('videos')">🔴 Videos (${counts.videos})</button>` : ''}
      </div>
      ${gridSelectedContinent ? `<span style="font-size:0.76rem; color:var(--spotify-green); font-weight:800;">Continent: ${escapeHtml(gridSelectedContinent)}</span>` : ''}
    </div>
  `;

  if (!albums.length && !artists.length && !tracks.length && !videos.length) {
    container.innerHTML = html + `
      <div class="feed-empty" style="grid-column:1/-1; text-align:center; padding:36px 20px; color:var(--text-muted);">
        <h3 style="color:var(--text-main); font-size:1.1rem; margin-bottom:8px;">No matching results for "${escapeHtml(query)}" ${gridSelectedContinent ? 'in ' + escapeHtml(gridSelectedContinent) : ''}</h3>
        <button class="btn btn-secondary" onclick="resetGridFilters()" style="margin-top:8px;">Clear Filters</button>
      </div>
    `;
    if (window.lucide) lucide.createIcons();
    return;
  }

  // 1. MATCHING ALBUMS SECTION
  if (albums.length > 0) {
    html += `
      <div style="grid-column: 1 / -1; margin-bottom: 24px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; border-bottom:1px solid rgba(255,255,255,0.08); padding-bottom:8px;">
          <div style="display:flex; align-items:center; gap:8px;">
            <span style="font-size:1.2rem;">💿</span>
            <h3 style="font-size:1.1rem; font-weight:800; color:var(--text-main); margin:0;">Matching Studio Albums (${albums.length})</h3>
          </div>
          <span style="font-size:0.75rem; color:var(--text-muted);">Verified Discography & Streams</span>
        </div>
        <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(280px, 1fr)); gap:16px;">
          ${albums.map(alb => `
            <div class="compare-card" onclick="openAlbumModal('${escapeHtml(alb.id || alb.title)}', '${escapeHtml(alb.title)}', '${escapeHtml(alb.artist || alb.artist_name || '')}', '${escapeHtml(alb.cover_url || '')}', ${alb.total_streams || 0}, '${escapeHtml(alb.release_year || '')}')" style="padding:14px; display:flex; gap:14px; align-items:center; background:#181824; border:1px solid rgba(255,255,255,0.08); border-radius:12px; cursor:pointer; transition:transform 0.2s, border-color 0.2s;" onmouseover="this.style.borderColor='rgba(29,185,84,0.5)'; this.style.transform='translateY(-2px)'" onmouseout="this.style.borderColor='rgba(255,255,255,0.08)'; this.style.transform='none'">
              <img src="${alb.cover_url || '/static/placeholder.png'}"
                   alt="${escapeHtml(alb.title)}"
                   style="width:84px; height:84px; border-radius:8px; object-fit:cover; flex-shrink:0; box-shadow:0 6px 16px rgba(0,0,0,0.6);"
                   onerror="this.src='https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=300'">
              <div style="flex:1; min-width:0; display:flex; flex-direction:column; gap:4px;">
                <div style="font-size:0.98rem; font-weight:800; color:var(--text-main); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;" title="${escapeHtml(alb.title)}">
                  ${escapeHtml(alb.title)}
                </div>
                <div style="font-size:0.82rem; color:var(--spotify-green); font-weight:700;">
                  by ${escapeHtml(alb.artist || alb.artist_name || 'Unknown')}
                  ${alb.release_year ? `<span style="color:var(--text-muted); font-size:0.75rem;"> • ${alb.release_year}</span>` : ''}
                </div>
                <div style="display:flex; align-items:center; gap:6px; font-size:0.82rem; font-family:var(--font-mono); color:var(--text-main); font-weight:700;">
                  <span>${alb.total_streams ? formatCompact(alb.total_streams) + ' streams' : (alb.track_count ? alb.track_count + ' tracks' : 'Album')}</span>
                  ${alb.badge ? `<span style="font-size:0.68rem; color:#f59e0b; font-weight:700;">• ${escapeHtml(alb.badge.slice(0, 16))}</span>` : ''}
                </div>
                <div style="display:flex; gap:8px; margin-top:4px;">
                  <button class="btn btn-secondary" onclick="event.stopPropagation(); compareAlbumWith('${escapeHtml(alb.title)}', '${escapeHtml(alb.artist || alb.artist_name || '')}')" style="padding:3px 10px; font-size:0.72rem; font-weight:800; background:rgba(56,189,248,0.12); color:#38bdf8; border:1px solid rgba(56,189,248,0.3); border-radius:6px; cursor:pointer;" title="Compare album head-to-head">
                    ⚔️ Compare
                  </button>
                  ${alb.spotify_url ? `<a href="${alb.spotify_url}" target="_blank" onclick="event.stopPropagation()" style="padding:3px 10px; font-size:0.72rem; font-weight:800; background:rgba(29,185,84,0.15); color:#1db954; border:1px solid rgba(29,185,84,0.3); border-radius:6px; text-decoration:none;" title="Open on Spotify">Play ▶</a>` : ''}
                  ${alb.artist_id ? `<button class="btn btn-secondary" onclick="event.stopPropagation(); openArtistModal('${alb.artist_id}')" style="padding:3px 8px; font-size:0.72rem; border-radius:6px;" title="View Artist Profile">👤</button>` : ''}
                </div>
              </div>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  // 2. MATCHING ARTISTS SECTION
  if (artists.length > 0) {
    gridData = artists;
    html += `
      <div style="grid-column: 1 / -1; margin-bottom: 24px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; border-bottom:1px solid rgba(255,255,255,0.08); padding-bottom:8px;">
          <div style="display:flex; align-items:center; gap:8px;">
            <span style="font-size:1.2rem;">👤</span>
            <h3 style="font-size:1.1rem; font-weight:800; color:var(--text-main); margin:0;">Artists (${artists.length})</h3>
          </div>
          <span style="font-size:0.75rem; color:var(--text-muted);">Verified Catalog Stream Rankings</span>
        </div>
        <div class="spotify-library-grid" style="padding:0; margin:0;">
          ${artists.map(generateArtistCardHtml).join("")}
        </div>
      </div>
    `;
  }

  // 3. MATCHING SONGS / TRACKS SECTION
  if (tracks.length > 0) {
    html += `
      <div style="grid-column: 1 / -1; margin-bottom: 24px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; border-bottom:1px solid rgba(255,255,255,0.08); padding-bottom:8px;">
          <div style="display:flex; align-items:center; gap:8px;">
            <span style="font-size:1.2rem;">🎵</span>
            <h3 style="font-size:1.1rem; font-weight:800; color:var(--text-main); margin:0;">Top Matching Songs (${tracks.length})</h3>
          </div>
        </div>
        <div class="table-responsive">
          <table class="data-table">
            <thead>
              <tr>
                <th>Song Title</th>
                <th>Artist</th>
                <th class="text-right">Total Streams</th>
                <th class="text-center">Listen</th>
              </tr>
            </thead>
            <tbody>
              ${tracks.map(t => `
                <tr style="cursor:pointer;" onclick="openTrackModal('${escapeHtml(t.id || t.track_id || t.title)}', '${escapeHtml(t.title)}', '${escapeHtml(t.artist_name || '')}', ${t.total_streams || 0}, ${t.daily_streams || 0}, '${escapeHtml(t.spotify_url || '')}')">
                  <td><div class="track-title" style="font-weight:700; color:var(--text-main);">${escapeHtml(t.title)}</div></td>
                  <td><span class="artist-link" onclick="event.stopPropagation(); openArtistModal('${escapeHtml(t.artist_id || t.artist_name)}')">${escapeHtml(t.artist_name || 'Unknown')}</span></td>
                  <td class="text-right streams-mono" style="color:var(--spotify-green); font-weight:700;">${t.total_streams ? formatNum(t.total_streams) : '-'}</td>
                  <td class="text-center">${t.spotify_url ? `<a href="${t.spotify_url}" target="_blank" onclick="event.stopPropagation()" class="action-btn" style="padding:2px 8px; font-size:0.75rem;">▶</a>` : '-'}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  // 4. OFFICIAL MUSIC VIDEOS / YOUTUBE SECTION
  if (videos.length > 0) {
    html += `
      <div style="grid-column: 1 / -1; margin-bottom: 24px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; border-bottom:1px solid rgba(255,255,255,0.08); padding-bottom:8px;">
          <div style="display:flex; align-items:center; gap:8px;">
            <span style="font-size:1.2rem;">🔴</span>
            <h3 style="font-size:1.1rem; font-weight:800; color:var(--text-main); margin:0;">Music Videos & YouTube Channels</h3>
          </div>
        </div>
        <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(260px, 1fr)); gap:14px;">
          ${videos.map(v => `
            <div class="compare-card" style="padding:12px; background:rgba(239,68,68,0.05); border:1px solid rgba(239,68,68,0.25); border-radius:10px;">
              <div style="font-size:0.92rem; font-weight:800; color:var(--text-main); margin-bottom:4px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${escapeHtml(v.title)}</div>
              <div style="font-size:0.78rem; color:#ef4444; font-weight:700; margin-bottom:8px;">${escapeHtml(v.channel_title || '')} • ${v.views_formatted || ''}</div>
              <a href="${v.video_url}" target="_blank" style="display:inline-block; padding:4px 12px; border-radius:6px; background:#ef4444; color:#fff; font-size:0.75rem; font-weight:800; text-decoration:none;">Watch on YouTube ▶</a>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  container.innerHTML = html;
  if (window.lucide) lucide.createIcons();
}

function appendSpotifyGrid(newItems) {
  const container = document.getElementById("spotify-library-grid-container");
  if (!container || !newItems || !newItems.length) return;
  const tempDiv = document.createElement("div");
  tempDiv.innerHTML = newItems.map(generateArtistCardHtml).join("");
  while (tempDiv.firstChild) {
    container.appendChild(tempDiv.firstChild);
  }
}

// 1. Daily Chart
async function loadDailyChart(fresh = false) {
  const tbody = document.getElementById("daily-tbody");
  tbody.innerHTML = `<tr><td colspan="9" class="loading-cell"><div class="spinner"></div> Loading Spotify Daily Chart (${currentCountry.toUpperCase()})...</td></tr>`;

  try {
    const res = await fetch(`/api/charts/daily?country=${currentCountry}&fresh=${fresh}`);
    const data = await res.json();
    dailyData = data.entries || [];
    renderDailyTable(dailyData);

    if (dailyData.length > 0) {
      topTrackPreview.textContent = `#1 ${dailyData[0].title} - ${dailyData[0].artist}`;
    }
    document.getElementById("daily-count").textContent = dailyData.length;
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="9" class="loading-cell text-red-500">Failed to load chart: ${e.message}</td></tr>`;
  }
}

function renderDailyTable(entries) {
  const tbody = document.getElementById("daily-tbody");
  if (!entries.length) {
    tbody.innerHTML = `<tr><td colspan="9" class="loading-cell">No matching tracks found.</td></tr>`;
    return;
  }

  tbody.innerHTML = entries.map(e => {
    const diffClass = e.daily_streams_change > 0 ? "streams-diff-up" : e.daily_streams_change < 0 ? "streams-diff-down" : "text-dim";
    const diffStr = e.daily_streams_change !== 0 ? (e.daily_streams_change > 0 ? `+${formatNum(e.daily_streams_change)}` : formatNum(e.daily_streams_change)) : "-";
    const rankTopClass = e.rank <= 3 ? "rank-top" : "";

    return `
      <tr>
        <td class="rank-cell ${rankTopClass}">#${e.rank}</td>
        <td>${renderMoveBadge(e.change)}</td>
        <td>
          <div class="track-title" onclick="openTrackModal('${e.track_id}')">
            <span>${escapeHtml(e.title)}</span>
          </div>


          <div class="artist-sub">
            <span class="artist-link" onclick="openArtistModal('${e.artist_id}')">${escapeHtml(e.artist)}</span>
          </div>


        </td>
        <td class="text-right streams-mono">${formatNum(e.daily_streams)}</td>
        <td class="text-right ${diffClass}">${diffStr}</td>
        <td class="text-right streams-mono">${formatNum(e.seven_day_streams)}</td>
        <td class="text-right streams-mono">${formatNum(e.total_streams)}</td>
        <td class="text-center" style="font-size:0.8rem; color:var(--text-dim);">#${e.peak_rank} ${e.peak_count}</td>
        <td class="text-center">
          ${e.track_id ? `<a href="${e.spotify_url}" target="_blank" class="action-btn" title="Open in Spotify">▶</a>` : ''}
        </td>
      </tr>
    `;
  }).join("");
}

// 2. Weekly Chart
async function loadWeeklyChart(fresh = false) {
  const tbody = document.getElementById("weekly-tbody");
  tbody.innerHTML = `<tr><td colspan="8" class="loading-cell"><div class="spinner"></div> Loading Weekly Chart...</td></tr>`;

  try {
    const res = await fetch(`/api/charts/weekly?country=${currentCountry}&fresh=${fresh}`);
    const data = await res.json();
    weeklyData = data.entries || [];
    renderWeeklyTable(weeklyData);
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="8" class="loading-cell">Error: ${e.message}</td></tr>`;
  }
}

function renderWeeklyTable(entries) {
  const tbody = document.getElementById("weekly-tbody");
  tbody.innerHTML = entries.map(e => `
    <tr>
      <td class="rank-cell">#${e.rank}</td>
      <td>${renderMoveBadge(e.change)}</td>
      <td>
        <div class="track-title" onclick="openTrackModal('${e.track_id}')">${escapeHtml(e.title)}</div>
        <div class="artist-sub"><span class="artist-link" onclick="openArtistModal('${e.artist_id}')">${escapeHtml(e.artist)}</span></div>
      </td>
      <td class="text-right streams-mono">${formatNum(e.seven_day_streams)}</td>
      <td class="text-right streams-mono">${formatNum(e.total_streams)}</td>
      <td class="text-center">${e.days_on_chart}</td>
      <td class="text-center">#${e.peak_rank} ${e.peak_count}</td>
      <td class="text-center">
        ${e.track_id ? `<a href="${e.spotify_url}" target="_blank" class="action-btn">▶</a>` : ''}
      </td>
    </tr>
  `).join("");
}

// 3. Top Artists
async function loadArtists() {
  const tbody = document.getElementById("artists-tbody");
  tbody.innerHTML = `<tr><td colspan="8" class="loading-cell"><div class="spinner"></div> Loading Most Streamed Artists...</td></tr>`;

  try {
    const res = await fetch(`/api/artists/top-streamed?limit=150`);
    artistsData = await res.json();
    const totalEl = document.getElementById("artists-total-count");
    if (totalEl) totalEl.textContent = artistsData.length;
    const searchInput = document.getElementById("artists-search-input");
    const query = searchInput ? searchInput.value.trim().toLowerCase() : "";
    filterArtistsTable(query);
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="8" class="loading-cell">Error: ${e.message}</td></tr>`;
  }
}

function filterArtistsTable(query = "") {
  if (!artistsData) return;
  const filtered = query
    ? artistsData.filter(a => (a.artist_name || "").toLowerCase().includes(query))
    : artistsData;
  const countEl = document.getElementById("artists-filtered-count");
  if (countEl) countEl.textContent = filtered.length;
  const clearBtn = document.getElementById("artists-search-clear");
  if (clearBtn) clearBtn.style.display = query ? "block" : "none";
  renderArtistsTable(filtered);
}

function renderArtistsTable(entries) {
  const tbody = document.getElementById("artists-tbody");
  if (!entries || entries.length === 0) {
    tbody.innerHTML = `<tr><td colspan="8" class="loading-cell" style="padding:32px; color:var(--text-muted);">No matching artists found. Try clearing your search.</td></tr>`;
    return;
  }
  tbody.innerHTML = entries.map(a => `
    <tr>
      <td class="rank-cell">#${a.rank}</td>
      <td>
        <span class="track-title" onclick="openArtistModal('${a.artist_id}')">${escapeHtml(a.artist_name)}</span>
      </td>
      <td class="text-right streams-mono">${formatNum(a.total_streams)} <span style="font-size:0.75rem; color:var(--text-dim);">(${formatCompact(a.total_streams)})</span></td>
      <td class="text-right streams-mono" style="color:var(--color-up);">${formatNum(a.daily_streams)}</td>
      <td class="text-right streams-mono">${formatCompact(a.lead_streams)}</td>
      <td class="text-right streams-mono">${formatCompact(a.solo_streams)}</td>
      <td class="text-right streams-mono">${formatCompact(a.feat_streams)}</td>
      <td class="text-center">
        <button class="action-btn" onclick="openArtistModal('${a.artist_id}')">View Songs</button>
      </td>
    </tr>
  `).join("");
}

// 4. Monthly Listeners
async function loadListeners() {
  const tbody = document.getElementById("listeners-tbody");
  tbody.innerHTML = `<tr><td colspan="7" class="loading-cell"><div class="spinner"></div> Loading Monthly Listeners...</td></tr>`;

  try {
    const res = await fetch(`/api/artists/monthly-listeners?limit=150`);
    listenersData = await res.json();
    const totalEl = document.getElementById("listeners-total-count");
    if (totalEl) totalEl.textContent = listenersData.length;
    const searchInput = document.getElementById("listeners-search-input");
    const query = searchInput ? searchInput.value.trim().toLowerCase() : "";
    filterListenersTable(query);
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell">Error: ${e.message}</td></tr>`;
  }
}

function filterListenersTable(query = "") {
  if (!listenersData) return;
  const filtered = query
    ? listenersData.filter(l => (l.artist_name || "").toLowerCase().includes(query))
    : listenersData;
  const countEl = document.getElementById("listeners-filtered-count");
  if (countEl) countEl.textContent = filtered.length;
  const clearBtn = document.getElementById("listeners-search-clear");
  if (clearBtn) clearBtn.style.display = query ? "block" : "none";
  renderListenersTable(filtered);
}

function renderListenersTable(entries) {
  const tbody = document.getElementById("listeners-tbody");
  if (!entries || entries.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell" style="padding:32px; color:var(--text-muted);">No matching artists found. Try clearing your search.</td></tr>`;
    return;
  }
  tbody.innerHTML = entries.map(l => {
    const diffClass = l.daily_change > 0 ? "streams-diff-up" : l.daily_change < 0 ? "streams-diff-down" : "text-dim";
    const diffStr = l.daily_change !== 0 ? (l.daily_change > 0 ? `+${formatNum(l.daily_change)}` : formatNum(l.daily_change)) : "-";

    return `
      <tr>
        <td class="rank-cell">#${l.rank}</td>
        <td>
          <span class="track-title" onclick="openArtistModal('${l.artist_id}')">${escapeHtml(l.artist_name)}</span>
        </td>
        <td class="text-right streams-mono" style="font-size:1rem; font-weight:700; color:#1db954;">${formatNum(l.monthly_listeners)}</td>
        <td class="text-right ${diffClass}">${diffStr}</td>
        <td class="text-center">#${l.peak_rank}</td>
        <td class="text-right streams-mono">${formatNum(l.peak_listeners)}</td>
        <td class="text-center">
          <button class="action-btn" onclick="openArtistModal('${l.artist_id}')">Inspect</button>
        </td>
      </tr>
    `;
  }).join("");
}

// 5. Official Spotify Charts
async function loadOfficialCharts() {
  const container = document.getElementById("official-charts-container");
  container.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Fetching official charts from charts.spotify.com...</div>`;

  try {
    const res = await fetch(`/api/charts/spotify-official`);
    const charts = await res.json();
    container.innerHTML = charts.map(c => `
      <div class="official-chart-card">
        <h3>${escapeHtml(c.title)}</h3>
        <div class="chart-date">Official Spotify Data • Updated: ${c.date}</div>
        <div class="official-items-list">
          ${(c.entries || []).slice(0, 15).map(e => `
            <div class="official-item">
              <span class="official-rank">#${e.rank}</span>
              ${e.cover_art_url ? `<img src="${e.cover_art_url}" class="official-cover" alt="" onerror="this.style.display='none'">` : ''}
              <div class="official-details">
                <div class="official-title">${escapeHtml(e.title || e.artist_name || 'Item')}</div>
                <div class="official-sub">${escapeHtml(e.artist_names || `Streak: ${e.appearances || 0} wks`)}</div>
              </div>


              ${e.spotify_url ? `<a href="${e.spotify_url}" target="_blank" class="action-btn">▶</a>` : ''}
            </div>


          `).join("")}
        </div>


      </div>


    `).join("");
  } catch (e) {
    container.innerHTML = `<div class="loading-cell">Failed to fetch official charts: ${e.message}</div>`;
  }
}

// African Music & 100M Club
async function loadAfricanData() {
  const spotlightContainer = document.getElementById("african-milestones-spotlight");
  const tbody100m = document.getElementById("african-100m-tbody");
  const tbodyArtists = document.getElementById("african-artists-tbody");

  // Load Milestones
  try {
    const resM = await fetch("/api/african/milestones");
    const milestones = await resM.json();
    spotlightContainer.innerHTML = milestones.slice(0, 4).map(m => `
      <div class="milestone-card">
        <div class="milestone-badge">🏆 ${escapeHtml(m.badge)}</div>
        <div class="milestone-artist">${escapeHtml(m.artist)}</div>
        <div class="milestone-track">${escapeHtml(m.track)} (${m.year})</div>
        <div class="milestone-desc">${escapeHtml(m.details)}</div>
      </div>


    `).join("");
  } catch (e) {
    spotlightContainer.innerHTML = `<div class="loading-cell text-red-500">Error loading milestones: ${e.message}</div>`;
  }

  // Load 100M Tracks
  try {
    tbody100m.innerHTML = `<tr><td colspan="7" class="loading-cell"><div class="spinner"></div> Loading African 100M+ Tracks...</td></tr>`;
    const resT = await fetch("/api/african/tracks-100m");
    africanTracksData = await resT.json();
    renderAfrican100mTable(africanTracksData);
  } catch (e) {
    tbody100m.innerHTML = `<tr><td colspan="7" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }

  // Load African Artists Leaderboard
  try {
    tbodyArtists.innerHTML = `<tr><td colspan="8" class="loading-cell"><div class="spinner"></div> Loading African Artists Leaderboard...</td></tr>`;
    const resA = await fetch("/api/african/leaderboard");
    africanArtistsData = await resA.json();
    renderAfricanArtistsTable(africanArtistsData);
  } catch (e) {
    tbodyArtists.innerHTML = `<tr><td colspan="8" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }
}

function filterAfricanView(query) {
  const q = (query || "").trim().toLowerCase();
  if (!q) {
    if (Array.isArray(africanTracksData)) renderAfrican100mTable(africanTracksData);
    if (Array.isArray(africanArtistsData)) renderAfricanArtistsTable(africanArtistsData);
    return;
  }
  if (Array.isArray(africanTracksData)) {
    const filteredTracks = africanTracksData.filter(t =>
      (t.title || "").toLowerCase().includes(q) ||
      (t.artist || "").toLowerCase().includes(q) ||
      (t.country || "").toLowerCase().includes(q)
    );
    renderAfrican100mTable(filteredTracks);
  }
  if (Array.isArray(africanArtistsData)) {
    const filteredArtists = africanArtistsData.filter(a =>
      (a.artist_name || "").toLowerCase().includes(q) ||
      (a.country || "").toLowerCase().includes(q) ||
      (a.genre || "").toLowerCase().includes(q)
    );
    renderAfricanArtistsTable(filteredArtists);
  }
}

function renderAfrican100mTable(entries) {
  const tbody = document.getElementById("african-100m-tbody");
  if (!entries.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell">No matching tracks found.</td></tr>`;
    return;
  }

  tbody.innerHTML = entries.map(t => {
    const roleStyle = t.is_lead_artist ? "color:var(--color-up); font-weight:700;" : "color:var(--text-dim);";
    const rankTopClass = t.rank <= 3 ? "rank-top" : "";

    return `
      <tr>
        <td class="rank-cell ${rankTopClass}">#${t.rank}</td>
        <td>
          <div class="track-title" onclick="openTrackModal('${t.track_id}')">${escapeHtml(t.title)}</div>
        </td>
        <td>
          <span class="artist-link" onclick="openArtistModal('${t.artist_id}')">${t.flag || '🌍'} ${escapeHtml(t.artist)}</span>
        </td>
        <td class="text-center" style="${roleStyle}">${t.role}</td>
        <td class="text-right streams-mono" style="color:var(--color-blue); font-size:0.95rem;">${formatNum(t.streams)}</td>
        <td class="text-right streams-mono" style="color:var(--color-up);">${t.daily_streams ? formatNum(t.daily_streams) : '-'}</td>
        <td class="text-center">
          ${t.track_id ? `<a href="${t.spotify_url}" target="_blank" class="action-btn" title="Open in Spotify">▶</a>` : ''}
        </td>
      </tr>
    `;
  }).join("");
}

function renderAfricanArtistsTable(entries) {
  const tbody = document.getElementById("african-artists-tbody");
  if (!entries.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="loading-cell">No matching artists found.</td></tr>`;
    return;
  }

  tbody.innerHTML = entries.map(a => `
    <tr>
      <td class="rank-cell ${a.african_rank <= 3 ? 'rank-top' : ''}">#${a.african_rank}</td>
      <td>
        <span class="track-title" onclick="openArtistModal('${a.artist_id}')">${a.flag || '🌍'} ${escapeHtml(a.artist_name)}</span>
      </td>
      <td>
        <div style="font-weight:600; color:var(--text-main);">${escapeHtml(a.country)}</div>
        <div style="font-size:0.75rem; color:var(--text-muted);">${escapeHtml(a.genre)}</div>
      </td>
      <td class="text-right streams-mono" style="color:var(--color-up); font-size:1rem; font-weight:700;">${formatNum(a.total_streams)} <span style="font-size:0.75rem; color:var(--text-dim);">(${formatCompact(a.total_streams)})</span></td>
      <td class="text-right streams-mono" style="color:var(--color-new);">${formatNum(a.daily_streams)}</td>
      <td class="text-center font-bold" style="color:var(--color-purple); font-size:1rem;">${a.tracks_over_100m}</td>
      <td>
        <div style="font-size:0.85rem; font-weight:600; color:var(--text-main);">${escapeHtml(a.top_track || '-')}</div>
        <div style="font-size:0.75rem; color:var(--text-dim);">${formatCompact(a.top_track_streams)} streams</div>
      </td>
      <td class="text-center">
        <button class="action-btn" onclick="openArtistModal('${a.artist_id}')">Discography</button>
      </td>
    </tr>
  `).join("");
}

// 5.3 Spotify Billions Club List (Targeting High-Intent Google Search)
async function loadBillionsClub() {
  const tbody = document.getElementById("billions-club-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="8" class="loading-cell"><div class="spinner"></div> Fetching Official Spotify Billions Club List...</td></tr>`;

  try {
    const res = await fetch("/api/billions-club");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    billionsData = await res.json();
    renderBillionsClub(getFilteredBillionsData());
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="8" class="loading-cell text-red-500">Error loading Billions Club: ${e.message}</td></tr>`;
  }
}

function getFilteredBillionsData() {
  if (!Array.isArray(billionsData)) return [];
  if (billionsActiveFilter === "african") {
    return billionsData.filter(b => b.is_african);
  } else if (billionsActiveFilter === "high-payout") {
    return [...billionsData].sort((a, b) => b.streams - a.streams);
  }
  return billionsData;
}

function renderBillionsClub(entries) {
  const tbody = document.getElementById("billions-club-tbody");
  if (!tbody) return;
  if (!entries.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="loading-cell">No matching songs found in Billions Club.</td></tr>`;
    return;
  }

  tbody.innerHTML = entries.map(b => {
    const rankClass = b.billions_rank <= 3 ? "rank-top" : "";
    const afrTag = b.is_african 
      ? `<span style="background:rgba(245,158,11,0.2); color:#f59e0b; padding:2px 8px; border-radius:12px; font-size:0.75rem; font-weight:700; margin-left:6px;">🌍 African Milestone</span>`
      : "";

    return `
      <tr>
        <td class="rank-cell ${rankClass}">#${b.billions_rank}</td>
        <td>
          <div style="font-weight:700; color:var(--text-main);">
            ${escapeHtml(b.song)}
            ${afrTag}
          </div>


        </td>
        <td style="color:var(--spotify-green); font-weight:600;">${escapeHtml(b.artist)}</td>
        <td class="text-right streams-mono" style="color:#ef4444; font-size:0.95rem; font-weight:800;">
          ${formatNum(b.streams)}
          <span style="font-size:0.75rem; color:var(--text-dim);">(${formatCompact(b.streams)})</span>
        </td>
        <td class="text-right streams-mono" style="color:var(--color-new);">${b.daily_streams ? '+' + formatNum(b.daily_streams) : '-'}</td>
        <td class="text-center" style="color:var(--text-muted); font-size:0.85rem;">${b.release_year || '-'}</td>
        <td class="text-right font-bold" style="color:#10b981; font-size:0.9rem;">${b.estimated_payout_usd}</td>
        <td class="text-center">
          <a href="https://open.spotify.com/search/${encodeURIComponent(b.song + ' ' + b.artist)}" target="_blank" class="action-btn" title="Open Spotify">▶</a>
        </td>
      </tr>
    `;
  }).join("");
}

// 5.2 Real-Time Artist Tally & Head-to-Head Compare
async function loadCompareView() {
  const cardsContainer = document.getElementById("compare-cards-grid");
  const tracksTbody = document.getElementById("compare-tracks-tbody");
  const statsWrap = document.getElementById("compare-live-stats-wrap");
  if (!cardsContainer || !tracksTbody) return;

  if (!compareActiveArtists || compareActiveArtists.length === 0) {
    if (statsWrap) statsWrap.style.display = "none";
    cardsContainer.innerHTML = `
      <div style="grid-column: 1/-1; padding: 28px 16px; text-align: center; background: rgba(255,255,255,0.02); border: 1px dashed rgba(255,255,255,0.12); border-radius: 14px;">
        <div style="font-size: 1.8rem; margin-bottom: 8px;">⚔️</div>
        <h3 style="font-size: 1.1rem; font-weight: 800; color:var(--text-main); margin-bottom: 4px;">Ready to Compare</h3>
        <p style="color: var(--text-muted); font-size: 0.84rem; max-width: 420px; margin: 0 auto;">Search any artist above or pick from the list to compare live stream tallies, daily velocity, and track showdowns.</p>
      </div>
    `;
    tracksTbody.innerHTML = `<tr><td colspan="7" class="loading-cell" style="color:var(--text-muted); padding:24px;">Search or select an artist above to load track showdown.</td></tr>`;
    renderCompareChips();
    populateCompareArtistDropdown();
    const heroTitle = document.getElementById("compare-hero-title");
    if (heroTitle) heroTitle.textContent = "Head-to-Head Compare";
    return;
  }

  if (statsWrap) statsWrap.style.display = "block";

  cardsContainer.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Calculating real-time tally & head-to-head stream stats...</div>`;
  tracksTbody.innerHTML = `<tr><td colspan="7" class="loading-cell"><div class="spinner"></div> Loading track showdown...</td></tr>`;

  try {
    const artistsParam = encodeURIComponent(compareActiveArtists.join(","));
    const res = await fetch(`/api/compare?artists=${artistsParam}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    compareData = await res.json();

    renderCompareView(compareData);
  } catch (e) {
    cardsContainer.innerHTML = `<div class="loading-cell text-red-500">Error loading comparison: ${e.message}<br><button class="btn btn-secondary" style="margin-top:10px;" onclick="loadCompareView()">Retry</button></div>`;
    tracksTbody.innerHTML = `<tr><td colspan="7" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }

  // Pre-load default song and album comparisons for instant readiness
  runSongCompareHub("Calm Down", "Water").catch(() => {});
  runAlbumCompare("Raves & Roses", "Made In Lagos").catch(() => {});
  loadCrossPlatformLeaderboard().catch(() => {});
  loadAudiomackCharts().catch(() => {});
}

function renderCompareView(data) {
  if (!data || !data.artists) return;

  // 1. Update Title and Collective KPIs
  const heroTitle = document.getElementById("compare-hero-title");
  if (heroTitle) heroTitle.textContent = data.comparison_title || "Artist Tally Compare";

  const elCollStreams = document.getElementById("compare-collective-streams");
  if (elCollStreams) elCollStreams.textContent = formatNum(data.collective_total_streams);

  const elCollDaily = document.getElementById("compare-collective-daily");
  if (elCollDaily) elCollDaily.textContent = '+' + formatNum(data.collective_daily_streams);

  // 2. Gap & Velocity Analysis
  const elLeaderName = document.getElementById("compare-leader-name");
  const elLeaderGap = document.getElementById("compare-leader-gap");
  const elVelStatus = document.getElementById("compare-velocity-status");
  const elCatchup = document.getElementById("compare-catchup-days");

  if (data.gap_analysis) {
    if (elLeaderName) elLeaderName.textContent = `${data.gap_analysis.leader_name} 👑`;
    if (elLeaderGap) elLeaderGap.textContent = `+${data.gap_analysis.stream_gap_formatted} ahead of ${data.gap_analysis.runner_up_name}`;
    if (elVelStatus) elVelStatus.textContent = data.gap_analysis.velocity_status;
    if (elCatchup) {
      if (data.gap_analysis.projected_catchup_days) {
        const yrs = (data.gap_analysis.projected_catchup_days / 365).toFixed(1);
        elCatchup.textContent = `~${formatNum(data.gap_analysis.projected_catchup_days)}d to overtake (${yrs}y)`;
        elCatchup.style.display = "inline-flex";
      } else {
        elCatchup.textContent = "Lead extending daily";
        elCatchup.style.display = "inline-flex";
      }
    }
  } else if (data.artists.length > 0) {
    if (elLeaderName) elLeaderName.textContent = data.artists[0].name;
    if (elLeaderGap) elLeaderGap.textContent = "Sole artist in view";
    if (elVelStatus) elVelStatus.textContent = `+${formatNum(data.artists[0].daily_streams)}/day`;
    if (elCatchup) {
      elCatchup.textContent = "";
      elCatchup.style.display = "none";
    }
  }

  // 3. Market Share Bar & Legend
  const marketBar = document.getElementById("compare-market-bar");
  const shareLegend = document.getElementById("compare-share-legend");

  if (marketBar) {
    marketBar.innerHTML = data.artists.map((a, idx) => {
      const color = COMPARE_COLORS[idx % COMPARE_COLORS.length];
      return `<div class="compare-market-seg" style="width:${a.share_percentage}%; background:${color};" title="${escapeHtml(a.name)}: ${a.share_percentage}% (${formatCompact(a.total_streams)})"></div>`;
    }).join("");
  }

  if (shareLegend) {
    shareLegend.innerHTML = data.artists.map((a, idx) => {
      const color = COMPARE_COLORS[idx % COMPARE_COLORS.length];
      return `<span style="display:inline-block; margin-right:10px; font-weight:700; white-space:nowrap;"><span style="color:${color};">●</span> ${escapeHtml(a.name)} (${a.share_percentage}%)</span>`;
    }).join("");
  }

  // 4. Side-by-Side Tale of the Tape Cards
  renderCompareCards(data.artists);

  // 5. Top Tracks Showdown Table
  renderCompareTracks();

  // 6. Custom Chips & Dropdown
  renderCompareChips();
  populateCompareArtistDropdown();
}

function renderCompareCards(artists) {
  const container = document.getElementById("compare-cards-grid");
  if (!container) return;

  if (!artists.length) {
    container.innerHTML = `<div class="loading-cell">No artists selected for comparison.</div>`;
    return;
  }

  container.innerHTML = artists.map((a, idx) => {
    const color = COMPARE_COLORS[idx % COMPARE_COLORS.length];
    const isLeader = a.rank === 1;

    return `
      <div class="compare-card ${isLeader ? 'is-leader' : ''}">
        <div class="compare-card-topbar" style="background:${color};"></div>
        
        <div class="compare-avatar-wrapper">
          <img src="${a.image_url || 'https://i.scdn.co/image/ab6761610000e5ebc2074e9ac0e35662936cde67'}" 
               alt="${escapeHtml(a.name)}" 
               class="compare-avatar"
               style="border: 3px solid ${color};"
               onerror="this.src='https://i.scdn.co/image/ab6761610000e5eb22810feeeab2be7a87df8dac'">
          ${isLeader ? `<span class="compare-crown-badge">👑 #1</span>` : `<span style="position:absolute; top:-6px; right:-6px; background:#282828; color:${color}; font-size:0.75rem; font-weight:800; border-radius:50%; width:24px; height:24px; display:flex; align-items:center; justify-content:center; border:1px solid ${color};">#${a.rank}</span>`}
        </div>



        <div style="text-align:center;">
          <h3 style="font-size:1.35rem; font-weight:800; color:var(--text-main); margin-bottom:4px;">${escapeHtml(a.name)}</h3>
          <div style="display:flex; justify-content:center; gap:6px; flex-wrap:wrap; margin-bottom:12px;">
            <span class="artist-meta-chip">${a.flag} ${escapeHtml(a.country)}</span>
            <span class="artist-meta-chip">${escapeHtml(a.genre)}</span>
          </div>



          <div style="font-size:1.6rem; font-weight:900; color:${color}; font-family:var(--font-mono); margin-top:4px;">
            ${formatNum(a.total_streams)}
          </div>


          <div style="font-size:0.8rem; color:var(--text-muted); margin-bottom:12px;">
            <strong style="color:var(--text-main);">${formatCompact(a.total_streams)}</strong> Total Streams • <span style="color:${color}; font-weight:700;">${a.share_percentage}% Share</span>
          </div>


        </div>



        <div class="compare-stat-grid">
          <div>
            <div style="font-size:0.68rem; text-transform:uppercase; color:var(--text-dim); font-weight:700;">Daily Velocity</div>
            <div style="font-size:0.95rem; font-weight:800; color:var(--color-new); margin-top:2px;">+${formatNum(a.daily_streams)}</div>
          </div>


          <div>
            <div style="font-size:0.68rem; text-transform:uppercase; color:var(--text-dim); font-weight:700;">100M+ Tracks</div>
            <div style="font-size:0.95rem; font-weight:800; color:#f59e0b; margin-top:2px;">${a.tracks_over_100m} Songs</div>
          </div>


          <div>
            <div style="font-size:0.68rem; text-transform:uppercase; color:var(--text-dim); font-weight:700;">1B+ Songs</div>
            <div style="font-size:0.95rem; font-weight:800; color:#ef4444; margin-top:2px;">${a.tracks_over_1b} Songs</div>
          </div>


          <div>
            <div style="font-size:0.68rem; text-transform:uppercase; color:var(--text-dim); font-weight:700;">Est. Payout</div>
            <div style="font-size:0.82rem; font-weight:800; color:#10b981; margin-top:2px;">${a.estimated_payout_usd}</div>
          </div>


        </div>



        <div style="margin-top:auto;">
          <div style="font-size:0.75rem; text-transform:uppercase; color:var(--text-dim); font-weight:700; margin-bottom:8px;">Top 3 Biggest Hits:</div>
          <div style="margin-bottom:16px;">
            ${(a.top_tracks || []).slice(0, 3).map((t, tIdx) => `
              <div class="compare-mini-track">
                <div style="white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:180px;">
                  <strong style="color:var(--text-main);">${tIdx + 1}. ${escapeHtml(t.title)}</strong>
                </div>


                <div style="color:${color}; font-family:var(--font-mono); font-weight:700; font-size:0.78rem;">
                  ${formatCompact(t.total_streams)}
                </div>


              </div>


            `).join("")}
          </div>



          <div style="display:flex; gap:8px;">
            <button class="btn btn-secondary" style="flex:1; padding:6px 10px; font-size:0.8rem;" onclick="openArtistModal('${a.id}')">
              Full Analytics
            </button>
            <a href="${a.spotify_url}" target="_blank" class="action-btn" style="padding:6px 12px; font-size:0.8rem;" title="Open in Spotify">
              Spotify ▶
            </a>
          </div>


        </div>


      </div>


    `;
  }).join("");
}

function renderCompareTracks(filterQuery = "") {
  const tbody = document.getElementById("compare-tracks-tbody");
  if (!tbody || !compareData || !compareData.artists) return;

  // Flatten all top tracks from all compared artists
  let allTracks = [];
  compareData.artists.forEach((a, aIdx) => {
    const color = COMPARE_COLORS[aIdx % COMPARE_COLORS.length];
    (a.top_tracks || []).forEach(t => {
      allTracks.push({
        ...t,
        artist_name: a.name,
        artist_id: a.id,
        artist_color: color
      });
    });
  });

  // Sort by total streams descending
  allTracks.sort((a, b) => b.total_streams - a.total_streams);

  if (filterQuery) {
    const q = filterQuery.toLowerCase();
    allTracks = allTracks.filter(t => t.title.toLowerCase().includes(q) || t.artist_name.toLowerCase().includes(q));
  }

  if (!allTracks.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell">No matching tracks in this matchup.</td></tr>`;
    return;
  }

  tbody.innerHTML = allTracks.map((t, idx) => {
    const rankClass = idx < 3 ? "rank-top" : "";
    let statusBadge = "";
    if (t.is_over_1b) {
      statusBadge = `<span style="background:rgba(239,68,68,0.2); color:#ef4444; font-size:0.75rem; font-weight:800; padding:2px 8px; border-radius:12px;">💎 1B+ Club</span>`;
    } else if (t.is_over_100m) {
      statusBadge = `<span class="spotify-card-100m-badge">100M+</span>`;
    } else {
      statusBadge = `<span style="color:var(--text-dim); font-size:0.75rem;">-</span>`;
    }

    return `
      <tr>
        <td class="rank-cell ${rankClass}">#${idx + 1}</td>
        <td><strong style="color:var(--text-main);">${escapeHtml(t.title)}</strong></td>
        <td>
          <span style="display:inline-flex; align-items:center; gap:6px; font-weight:700; color:${t.artist_color}; cursor:pointer;" onclick="openArtistModal('${t.artist_id}')">
            <span>●</span> ${escapeHtml(t.artist_name)}
          </span>
        </td>
        <td class="text-right streams-mono" style="font-weight:800; color:var(--text-main);">
          ${formatNum(t.total_streams)}
          <span style="font-size:0.75rem; color:var(--text-dim);">(${formatCompact(t.total_streams)})</span>
        </td>
        <td class="text-right streams-mono" style="color:var(--color-new);">${t.daily_streams ? '+' + formatNum(t.daily_streams) : '-'}</td>
        <td class="text-center">${statusBadge}</td>
        <td class="text-center">
          <a href="${t.spotify_url || `https://open.spotify.com/search/${encodeURIComponent(t.title + ' ' + t.artist_name)}`}" target="_blank" class="action-btn" title="Open Spotify">▶</a>
        </td>
      </tr>
    `;
  }).join("");
}

function filterCompareTracks(q) {
  renderCompareTracks(q);
}

function renderCompareChips() {
  const container = document.getElementById("compare-active-chips");
  if (!container) return;

  container.innerHTML = compareActiveArtists.map(artistName => `
    <span class="compare-active-pill">
      ${escapeHtml(artistName)}
      <button title="Remove ${escapeHtml(artistName)}" onclick="removeArtistFromCompare('${escapeHtml(artistName)}')">✕</button>
    </span>
  `).join("");
}

function populateCompareArtistDropdown() {
  const select = document.getElementById("compare-artist-select");
  if (!select) return;

  // Use gridData or dbArtistsData
  const available = (Array.isArray(gridData) && gridData.length) ? gridData : dbArtistsData;
  const filtered = (available || []).filter(a => a && a.name && !compareActiveArtists.includes(a.name));

  select.innerHTML = `<option value="">+ Quick Pick Artist...</option>` +
    filtered.map(a => `<option value="${escapeHtml(a.name)}">${a.flag || ''} ${escapeHtml(a.name)} (${escapeHtml(a.country || '')})</option>`).join("");
}

function removeArtistFromCompare(artistName) {
  compareActiveArtists = compareActiveArtists.filter(a => a.toLowerCase() !== artistName.toLowerCase());
  loadCompareView();
}

// 5.3 Interactive Spotify Royalty & Payout Calculator (High-Intent Google Ads Target)
async function loadCalculatorView() {
  await updateCalculatorEstimate();
  loadCalculatorEarners().catch(() => {});
}

async function updateCalculatorEstimate() {
  const elAvg = document.getElementById("calc-gross-avg");
  const elRange = document.getElementById("calc-gross-range");
  const elRate = document.getElementById("calc-effective-rate");
  const elMaster = document.getElementById("calc-master-rights");
  const elPub = document.getElementById("calc-pub-rights");

  try {
    const res = await fetch(`/api/calculator/estimate?streams=${calcActiveStreams}&currency=${calcActiveCurrency}`);
    if (!res.ok) return;
    const data = await res.json();

    if (elAvg) elAvg.textContent = data.formatted_avg;
    if (elRange) elRange.textContent = `${data.formatted_range} Range`;
    if (elRate) elRate.textContent = `${data.effective_rate_per_stream} / stream`;
    if (elMaster) elMaster.textContent = data.master_rights_payout;
    if (elPub) elPub.textContent = data.publishing_rights_payout;
  } catch (e) {
    console.error("Error updating calculator:", e);
  }
}

async function loadCalculatorEarners() {
  const tbody = document.getElementById("calc-earners-tbody");
  if (!tbody) return;

  try {
    const res = await fetch("/api/calculator/earners");
    if (!res.ok) return;
    const earners = await res.json();

    tbody.innerHTML = earners.map((e, idx) => `
      <tr>
        <td class="rank-cell ${idx < 3 ? 'rank-top' : ''}">#${idx + 1}</td>
        <td><strong style="color:var(--text-main);">${e.flag} ${escapeHtml(e.name)}</strong></td>
        <td class="text-right streams-mono" style="font-weight:800; color:var(--spotify-green);">
          ${formatNum(e.streams)}
          <span style="font-size:0.75rem; color:var(--text-dim);">(${formatCompact(e.streams)})</span>
        </td>
        <td class="text-right font-bold" style="color:#38bdf8; font-size:0.95rem;">${e.usd_payout}</td>
        <td class="text-right font-bold" style="color:#10b981; font-size:0.95rem;">${e.ngn_payout}</td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="5" class="loading-cell text-red-500">Failed to load earners.</td></tr>`;
  }
}

// 5.4 Most Streamed African Albums of All Time Hub
async function loadAlbumsView() {
  const grid = document.getElementById("african-albums-grid");
  if (!grid) return;

  if (!africanAlbumsData.length) {
    grid.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Fetching most streamed African albums in history...</div>`;
  }

  try {
    const res = await fetch("/api/albums/african");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    africanAlbumsData = await res.json();
    renderAfricanAlbums(africanAlbumsData);
  } catch (e) {
    grid.innerHTML = `<div class="loading-cell text-red-500">Error loading albums: ${e.message}</div>`;
  }
}

function renderAfricanAlbums(albums) {
  const grid = document.getElementById("african-albums-grid");
  if (!grid) return;

  if (!albums.length) {
    grid.innerHTML = `<div class="loading-cell">No matching African albums found.</div>`;
    return;
  }

  grid.innerHTML = albums.map(a => {
    const rankClass = a.rank <= 3 ? 'rank-top' : '';
    return `
      <div class="compare-card" style="padding:18px;">
        <div style="position:relative; width:100%; aspect-ratio:1; border-radius:8px; overflow:hidden; margin-bottom:14px; box-shadow:0 8px 24px rgba(0,0,0,0.6);">
          <img src="${a.cover_url}" 
               alt="${escapeHtml(a.title)}" 
               style="width:100%; height:100%; object-fit:cover;"
               onerror="this.src='https://i.scdn.co/image/ab67616d0000b273b43db029cf0d16d1ba5d0137'">
          <span style="position:absolute; top:10px; left:10px; background:rgba(0,0,0,0.75); color:#fff; font-size:0.8rem; font-weight:800; padding:3px 10px; border-radius:12px; backdrop-filter:blur(4px);">
            #${a.rank} All-Time
          </span>
        </div>



        <div style="flex:1; display:flex; flex-direction:column;">
          <h3 style="font-size:1.15rem; font-weight:800; color:var(--text-main); margin-bottom:2px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;" title="${escapeHtml(a.title)}">
            ${escapeHtml(a.title)}
          </h3>
          <div style="font-size:0.9rem; color:var(--spotify-green); font-weight:700; margin-bottom:8px;">
            ${a.flag} ${escapeHtml(a.artist)} • <span style="color:var(--text-muted); font-size:0.8rem;">${a.release_year}</span>
          </div>



          <div style="background:rgba(236,72,153,0.12); border:1px solid rgba(236,72,153,0.3); color:#f472b6; padding:4px 10px; border-radius:6px; font-size:0.75rem; font-weight:700; margin-bottom:12px;">
            ${a.record}
          </div>



          <div style="display:flex; justify-content:space-between; align-items:center; background:rgba(0,0,0,0.3); padding:10px 14px; border-radius:6px; margin-bottom:12px;">
            <div>
              <div style="font-size:0.68rem; text-transform:uppercase; color:var(--text-dim); font-weight:700;">Total Album Streams</div>
              <div style="font-size:1.25rem; font-weight:900; color:var(--text-main); font-family:var(--font-mono); margin-top:2px;">
                ${formatNum(a.total_streams)}
              </div>


            </div>


            <div style="text-align:right;">
              <span style="font-size:0.8rem; font-weight:700; color:var(--text-muted);">${a.track_count} Tracks</span>
            </div>


          </div>



          <div style="font-size:0.72rem; text-transform:uppercase; color:var(--text-dim); font-weight:700; margin-bottom:6px;">Top Biggest Hits:</div>
          <div style="font-size:0.78rem; color:var(--text-muted); margin-bottom:14px; line-height:1.4;">
            ${(a.top_hits || []).map(h => `<span style="display:inline-block; background:rgba(255,255,255,0.06); padding:2px 6px; border-radius:4px; margin:2px 4px 2px 0; color:var(--text-main);">• ${escapeHtml(h)}</span>`).join("")}
          </div>



          <div style="margin-top:auto;">
            <a href="${a.spotify_url}" target="_blank" class="action-btn" style="display:block; text-align:center; padding:8px 14px; border-radius:20px; background:var(--spotify-green); color:#000; font-weight:800; border:none; text-decoration:none;">
              Open Album on Spotify ▶
            </a>
          </div>


        </div>


      </div>


    `;
  }).join("");
}

function filterAfricanAlbums(q) {
  if (!Array.isArray(africanAlbumsData)) return;
  const filtered = africanAlbumsData.filter(a => 
    (a.title && a.title.toLowerCase().includes(q)) || 
    (a.artist && a.artist.toLowerCase().includes(q))
  );
  renderAfricanAlbums(filtered);
}

// 5.5 ChartMasters.org All-Time Streaming Integration
async function loadChartmasters() {
  await loadChartmastersArtists();
  // Background load songs and african data
  loadChartmastersSongs().catch(() => {});
  loadChartmastersAfrican().catch(() => {});
}

async function loadChartmastersArtists() {
  const tbody = document.getElementById("cm-artists-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="8" class="loading-cell"><div class="spinner"></div> Fetching ChartMasters Top 1,000 All-Time Artists...</td></tr>`;

  try {
    const res = await fetch("/api/chartmasters/artists?limit=1000");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    cmArtistsData = await res.json();
    renderChartmastersArtists(getFilteredCmArtists());
    if (cmArtistsData.length > 0) {
      const top = cmArtistsData[0];
      const elTopArt = document.getElementById("cm-top-artist");
      const elTopStreams = document.getElementById("cm-top-artist-streams");
      if (elTopArt) elTopArt.textContent = top.artist;
      if (elTopStreams) elTopStreams.textContent = `${formatCompact(top.total_streams)} streams`;
    }
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="8" class="loading-cell text-red-500">Error loading ChartMasters artists: ${e.message}</td></tr>`;
  }
}

async function loadChartmastersSongs() {
  const tbody = document.getElementById("cm-songs-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="7" class="loading-cell"><div class="spinner"></div> Fetching ChartMasters Top 4,000+ All-Time Songs...</td></tr>`;

  try {
    const res = await fetch("/api/chartmasters/songs?limit=2000");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    cmSongsData = await res.json();
    renderChartmastersSongs(getFilteredCmSongs());
    if (cmSongsData.length > 0) {
      const topSong = cmSongsData[0];
      const elTopSong = document.getElementById("cm-top-song");
      const elTopSongStreams = document.getElementById("cm-top-song-streams");
      if (elTopSong) elTopSong.textContent = topSong.song;
      if (elTopSongStreams) elTopSongStreams.textContent = `${formatCompact(topSong.streams)} streams`;
    }
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell text-red-500">Error loading ChartMasters songs: ${e.message}</td></tr>`;
  }
}

async function loadChartmastersAfrican() {
  const tbody = document.getElementById("cm-african-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="6" class="loading-cell"><div class="spinner"></div> Loading African stars on ChartMasters...</td></tr>`;

  try {
    const res = await fetch("/api/chartmasters/african/artists");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    cmAfricanData = await res.json();
    renderChartmastersAfrican(cmAfricanData);
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="6" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }
}

function getFilteredCmArtists() {
  if (!Array.isArray(cmArtistsData)) return [];
  if (cmActiveFilter === "1b") {
    return cmArtistsData.filter(a => a.tracks_over_1b && a.tracks_over_1b > 0);
  } else if (cmActiveFilter === "100m") {
    return cmArtistsData.filter(a => a.tracks_over_100m && a.tracks_over_100m > 0);
  } else if (cmActiveFilter === "african") {
    return cmArtistsData.filter(a => a.is_african);
  }
  return cmArtistsData;
}

function getFilteredCmSongs() {
  if (!Array.isArray(cmSongsData)) return [];
  if (cmActiveFilter === "1b") {
    return cmSongsData.filter(s => s.is_over_1b);
  } else if (cmActiveFilter === "100m") {
    return cmSongsData.filter(s => s.is_over_100m);
  } else if (cmActiveFilter === "african") {
    return cmSongsData.filter(s => s.is_african);
  }
  return cmSongsData;
}

function applyChartmastersFilter() {
  if (cmActiveSubpane === "artists") {
    renderChartmastersArtists(getFilteredCmArtists());
  } else if (cmActiveSubpane === "songs") {
    renderChartmastersSongs(getFilteredCmSongs());
  }
}

function renderChartmastersArtists(entries) {
  const tbody = document.getElementById("cm-artists-tbody");
  if (!tbody) return;
  if (!entries.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="loading-cell">No matching artists found in ChartMasters dataset.</td></tr>`;
    return;
  }

  tbody.innerHTML = entries.map(a => {
    const topClass = a.rank <= 3 ? "rank-top" : "";
    const africanBadge = a.is_african ? `<span style="background:rgba(245,158,11,0.2); color:#f59e0b; padding:2px 8px; border-radius:12px; font-size:0.75rem; font-weight:700; margin-left:6px;">${a.country || '🌍 African'}</span>` : '';

    return `
      <tr>
        <td class="rank-cell ${topClass}">#${a.rank}</td>
        <td>
          <div style="font-weight:700; color:var(--text-main); display:flex; align-items:center;">
            <span>${escapeHtml(a.artist)}</span>
            ${africanBadge}
          </div>


        </td>
        <td class="text-right streams-mono" style="color:var(--spotify-green); font-size:0.95rem; font-weight:700;">
          ${formatNum(a.total_streams)}
          <span style="font-size:0.75rem; color:var(--text-dim);">(${formatCompact(a.total_streams)})</span>
        </td>
        <td class="text-right streams-mono" style="color:var(--color-blue);">${a.lead_streams ? formatNum(a.lead_streams) : '-'}</td>
        <td class="text-right streams-mono" style="color:var(--text-muted);">${a.feat_streams ? formatNum(a.feat_streams) : '-'}</td>
        <td class="text-center font-bold" style="color:#ef4444;">${a.tracks_over_1b !== null && a.tracks_over_1b !== undefined ? a.tracks_over_1b : '-'}</td>
        <td class="text-center font-bold" style="color:#10b981;">${a.tracks_over_100m !== null && a.tracks_over_100m !== undefined ? a.tracks_over_100m : '-'}</td>
        <td style="color:var(--text-muted); font-size:0.85rem;">${escapeHtml(a.country || 'Global')}</td>
      </tr>
    `;
  }).join("");
}

function renderChartmastersSongs(entries) {
  const tbody = document.getElementById("cm-songs-tbody");
  if (!tbody) return;
  if (!entries.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell">No matching songs found in ChartMasters dataset.</td></tr>`;
    return;
  }

  tbody.innerHTML = entries.map(s => {
    const topClass = s.rank <= 3 ? "rank-top" : "";
    const badge = s.is_over_1b 
      ? `<span style="background:rgba(239,68,68,0.2); color:#ef4444; padding:2px 8px; border-radius:12px; font-size:0.75rem; font-weight:700;">💎 1B Club</span>`
      : s.is_over_100m 
      ? `<span style="background:rgba(16,185,129,0.2); color:#10b981; padding:2px 8px; border-radius:12px; font-size:0.75rem; font-weight:700;">⭐ 100M Club</span>`
      : '';
    const afrTag = s.is_african ? `<span style="background:rgba(245,158,11,0.2); color:#f59e0b; padding:1px 6px; border-radius:8px; font-size:0.72rem; margin-left:4px;">🌍 AFRICAN</span>` : '';

    return `
      <tr>
        <td class="rank-cell ${topClass}">#${s.rank}</td>
        <td>
          <div style="font-weight:700; color:var(--text-main);">
            ${escapeHtml(s.song)}
            ${afrTag}
          </div>


        </td>
        <td style="color:var(--spotify-green); font-weight:600;">${escapeHtml(s.artist)}</td>
        <td class="text-right streams-mono" style="color:#38bdf8; font-size:0.95rem; font-weight:700;">
          ${formatNum(s.streams)}
          <span style="font-size:0.75rem; color:var(--text-dim);">(${formatCompact(s.streams)})</span>
        </td>
        <td class="text-right streams-mono" style="color:var(--color-new);">${s.daily_streams ? '+' + formatNum(s.daily_streams) : '-'}</td>
        <td class="text-center" style="color:var(--text-muted); font-size:0.85rem;">${s.release_year || '-'}</td>
        <td class="text-center">${badge}</td>
      </tr>
    `;
  }).join("");
}

function renderChartmastersAfrican(entries) {
  const tbody = document.getElementById("cm-african-tbody");
  if (!tbody) return;
  if (!entries.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="loading-cell">No African artists found.</td></tr>`;
    return;
  }

  tbody.innerHTML = entries.map(a => `
    <tr>
      <td class="rank-cell rank-top" style="font-size:1.05rem;">#${a.rank}</td>
      <td>
        <div style="font-weight:700; font-size:0.95rem; color:var(--text-main);">${escapeHtml(a.artist)}</div>
      </td>
      <td style="font-weight:600; color:#f59e0b;">${escapeHtml(a.country || 'Africa')}</td>
      <td class="text-right streams-mono" style="color:var(--spotify-green); font-size:1rem; font-weight:800;">
        ${formatNum(a.total_streams)}
        <span style="font-size:0.75rem; color:var(--text-dim);">(${formatCompact(a.total_streams)})</span>
      </td>
      <td class="text-right streams-mono" style="color:var(--color-blue);">${a.lead_streams ? formatNum(a.lead_streams) : '-'}</td>
      <td class="text-center">
        <span style="background:rgba(34,197,94,0.15); color:var(--spotify-green); border:1px solid rgba(34,197,94,0.3); padding:3px 10px; border-radius:16px; font-size:0.78rem; font-weight:700;">
          Top 1,000 Global Icon
        </span>
      </td>
    </tr>
  `).join("");
}

// 5.8 SQLite Production Database Explorer
async function loadDatabaseView() {
  await loadDbStats();
  await loadDbTracks();
  loadDbArtists().catch(() => {});
  loadDbMilestones().catch(() => {});
}

async function loadDbStats() {
  try {
    const res = await fetch("/api/db/stats");
    if (!res.ok) return;
    const stats = await res.json();
    const counts = stats.counts || {};

    const elTracks = document.getElementById("db-kpi-tracks");
    const el100m = document.getElementById("db-kpi-100m");
    const el1b = document.getElementById("db-kpi-1b");
    const elStreams = document.getElementById("db-kpi-streams");
    const elSnapshots = document.getElementById("db-kpi-snapshots");
    const elFile = document.getElementById("db-file-label");
    const elSize = document.getElementById("db-size-label");
    const navCount = document.getElementById("db-nav-count");

    if (elTracks) elTracks.textContent = formatNum(counts.tracks || 0);
    if (el100m) el100m.textContent = formatNum(counts.tracks_over_100m || 0);
    if (el1b) el1b.textContent = formatNum(counts.tracks_over_1b || 0);
    if (elStreams) elStreams.textContent = formatCompact(stats.total_streams_tracked || 0);
    if (elSnapshots) elSnapshots.textContent = formatNum(counts.chart_snapshots || 0);
    if (elFile) elFile.textContent = stats.database_file || "data/spotify_kworb.db";
    if (elSize) elSize.textContent = `${stats.database_size_mb || 0} MB`;
    if (navCount) navCount.textContent = formatCompact(counts.tracks || 0);

    // Fetch Cloud Firestore Sync Metadata
    try {
      const fbRes = await fetch("/api/firebase/stats");
      if (fbRes.ok) {
        const fbData = await fbRes.json();
        const fbSummary = document.getElementById("fb-synced-summary");
        if (fbSummary && fbData.metadata) {
          fbSummary.textContent = `artists (${fbData.metadata.artists_count || 18}) • tracks (${fbData.metadata.tracks_count || '300+'}) • billions (${fbData.metadata.billions_count || 150})`;
        }
      }
    } catch (e) {}
  } catch (e) {
    console.error("Failed to load DB stats:", e);
  }
}

async function loadDbTracks() {
  const tbody = document.getElementById("db-tracks-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="7" class="loading-cell"><div class="spinner"></div> Querying SQLite Database Tracks...</td></tr>`;

  try {
    const res = await fetch("/api/db/tracks?limit=200");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    dbTracksData = await res.json();
    renderDbTracks(getFilteredDbTracks());
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }
}

async function loadDbArtists() {
  const tbody = document.getElementById("db-artists-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="7" class="loading-cell"><div class="spinner"></div> Loading SQLite Artists...</td></tr>`;

  try {
    const res = await fetch("/api/db/artists?limit=100");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    dbArtistsData = await res.json();
    renderDbArtists(dbArtistsData);
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }
}

async function loadDbMilestones() {
  const tbody = document.getElementById("db-milestones-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="6" class="loading-cell"><div class="spinner"></div> Loading SQLite Milestones...</td></tr>`;

  try {
    const res = await fetch("/api/db/milestones");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    dbMilestonesData = await res.json();
    renderDbMilestones(dbMilestonesData);
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="6" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }
}

function getFilteredDbTracks() {
  if (!Array.isArray(dbTracksData)) return [];
  if (dbActiveFilter === "100m") {
    return dbTracksData.filter(t => t.is_over_100m === 1);
  } else if (dbActiveFilter === "1b") {
    return dbTracksData.filter(t => t.is_over_1b === 1);
  } else if (dbActiveFilter === "african") {
    return dbTracksData.filter(t => t.is_african === 1);
  }
  return dbTracksData;
}

function applyDbFilter() {
  if (dbActiveSubpane === "tracks") {
    renderDbTracks(getFilteredDbTracks());
  } else if (dbActiveSubpane === "artists") {
    if (dbActiveFilter === "african") {
      renderDbArtists(dbArtistsData.filter(a => a.is_african === 1));
    } else {
      renderDbArtists(dbArtistsData);
    }
  }
}

function renderDbTracks(entries) {
  const tbody = document.getElementById("db-tracks-tbody");
  if (!tbody) return;
  if (!entries.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell">No matching tracks found in database.</td></tr>`;
    return;
  }

  tbody.innerHTML = entries.map(t => {
    const milestoneBadge = t.is_over_1b === 1
      ? `<span style="background:rgba(239,68,68,0.2); color:#ef4444; padding:2px 8px; border-radius:12px; font-size:0.75rem; font-weight:700;">💎 1B Club</span>`
      : t.is_over_100m === 1
      ? `<span style="background:rgba(16,185,129,0.2); color:#10b981; padding:2px 8px; border-radius:12px; font-size:0.75rem; font-weight:700;">⭐ 100M Club</span>`
      : `<span style="color:var(--text-dim);">-</span>`;

    const afrPill = t.is_african === 1
      ? `<span style="background:rgba(245,158,11,0.2); color:#f59e0b; padding:2px 6px; border-radius:10px; font-size:0.75rem; font-weight:600;">🌍 African</span>`
      : `<span style="color:var(--text-dim); font-size:0.8rem;">Global</span>`;

    const roleBadge = t.is_lead === 1
      ? `<span style="color:var(--color-up); font-weight:700;">Lead</span>`
      : `<span style="color:var(--text-dim);">Featured</span>`;

    return `
      <tr>
        <td>
          <div class="track-title" onclick="openTrackModal('${t.id}')">${escapeHtml(t.title)}</div>
        </td>
        <td>
          <span class="artist-link" onclick="openArtistModal('${t.artist_id}')">${escapeHtml(t.artist_name || 'Unknown')}</span>
        </td>
        <td class="text-right streams-mono" style="color:var(--spotify-green); font-size:0.95rem; font-weight:700;">
          ${formatNum(t.total_streams)}
          <span style="font-size:0.75rem; color:var(--text-dim);">(${formatCompact(t.total_streams)})</span>
        </td>
        <td class="text-center">${roleBadge}</td>
        <td class="text-center">${milestoneBadge}</td>
        <td>${afrPill}</td>
        <td class="text-center">
          <a href="${t.spotify_url}" target="_blank" class="action-btn" title="Open Spotify">▶</a>
        </td>
      </tr>
    `;
  }).join("");
}

function renderDbArtists(entries) {
  const tbody = document.getElementById("db-artists-tbody");
  if (!tbody) return;
  if (!entries.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell">No matching artists in database.</td></tr>`;
    return;
  }

  tbody.innerHTML = entries.map(a => `
    <tr>
      <td>
        <div style="display:flex; align-items:center; gap:10px;">
          ${a.image_url ? `<img src="${a.image_url}" style="width:36px; height:36px; border-radius:50%; object-fit:cover;">` : '<div style="width:36px; height:36px; border-radius:50%; background:#282828;"></div>'}
          <div>
            <div class="track-title" onclick="openArtistModal('${a.id}')">${a.flag || '🎤'} ${escapeHtml(a.name)}</div>
          </div>


        </div>


      </td>
      <td>
        <div style="font-weight:600; color:var(--text-main);">${escapeHtml(a.country || 'Global')}</div>
        <div style="font-size:0.75rem; color:var(--text-muted);">${escapeHtml(a.genre || '-')}</div>
      </td>
      <td class="text-right streams-mono" style="color:var(--spotify-green); font-weight:700;">
        ${formatNum(a.total_streams)}
        <span style="font-size:0.75rem; color:var(--text-dim);">(${formatCompact(a.total_streams)})</span>
      </td>
      <td class="text-right streams-mono" style="color:var(--color-new);">${a.daily_streams ? '+' + formatNum(a.daily_streams) : '-'}</td>
      <td class="text-center font-bold" style="color:#10b981; font-size:1rem;">${a.tracks_over_100m || 0}</td>
      <td class="text-center font-bold" style="color:#ef4444; font-size:1rem;">${a.tracks_over_1b || 0}</td>
      <td class="text-center">
        <button class="action-btn" onclick="openArtistModal('${a.id}')">Inspect</button>
      </td>
    </tr>
  `).join("");
}

function renderDbMilestones(entries) {
  const tbody = document.getElementById("db-milestones-tbody");
  if (!tbody) return;
  if (!entries.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="loading-cell">No milestones in database.</td></tr>`;
    return;
  }

  tbody.innerHTML = entries.map(m => `
    <tr>
      <td class="rank-cell">#${m.id}</td>
      <td>
        <div style="font-weight:700; color:var(--text-main);">${escapeHtml(m.milestone)}</div>
        <div style="font-size:0.75rem; color:var(--text-muted);">${escapeHtml(m.category || '')}</div>
      </td>
      <td>
        <div style="font-weight:600; color:var(--spotify-green);">${escapeHtml(m.artist)}</div>
        <div style="font-size:0.8rem; color:var(--text-main);">${escapeHtml(m.track)}</div>
      </td>
      <td class="text-center font-bold" style="color:#f59e0b;">${escapeHtml(m.year)}</td>
      <td class="text-center">
        <span style="background:rgba(16,185,129,0.15); color:#10b981; border:1px solid rgba(16,185,129,0.3); padding:3px 10px; border-radius:14px; font-size:0.75rem; font-weight:700;">
          🏆 ${escapeHtml(m.badge || '')}
        </span>
      </td>
      <td style="font-size:0.82rem; color:var(--text-muted); max-width:320px;">
        ${escapeHtml(m.details || '')}
      </td>
    </tr>
  `).join("");
}

// 6. Live Activity Feed
async function loadActivityFeed() {
  const list = document.getElementById("activity-feed-list");
  try {
    const res = await fetch(`/api/live/status`);
    const data = await res.json();
    const events = data.recent_events || [];
    document.getElementById("live-events-count").textContent = events.length;

    if (!events.length) {
      list.innerHTML = `<div class="feed-empty">No live events captured yet. The scraper monitors charts every ${data.poll_interval_seconds}s. Click "Trigger Instant Poll" above to run an on-demand check!</div>`;
      return;
    }

    list.innerHTML = events.map(ev => {
      const diff = ev.diff || {};
      const climbers = diff.top_climbers || [];
      const newEntries = diff.new_entries || [];

      return `
        <div class="activity-card">
          <div class="activity-icon"><i data-lucide="radio"></i></div>
          <div class="activity-content">
            <div class="activity-title">${ev.flag || '🌐'} Chart Update: ${ev.country_name || ev.country} Daily Chart</div>
            <div class="activity-meta">Timestamp: ${new Date(ev.timestamp).toLocaleTimeString()} • ${ev.total_entries || 200} Tracks Recorded</div>
            <div class="activity-details">
              ${ev.top_1 ? `<div>🏆 Current #1: <strong>${escapeHtml(ev.top_1.title)}</strong> by ${escapeHtml(ev.top_1.artist)} (${formatNum(ev.top_1.daily_streams)} streams)</div>` : ''}
              ${climbers.length > 0 ? `<div style="margin-top:6px; color:var(--color-up);">🚀 Top Climbers: ${climbers.map(c => `<strong>#${c.rank}</strong> (${c.jump}) ${escapeHtml(c.title)}`).join(", ")}</div>` : ''}
              ${newEntries.length > 0 ? `<div style="margin-top:6px; color:var(--color-new);">⭐ New Entries: ${newEntries.map(n => `<strong>#${n.rank}</strong> ${escapeHtml(n.title)}`).join(", ")}</div>` : ''}
            </div>


          </div>


        </div>


      `;
    }).join("");
    if (window.lucide) lucide.createIcons();
  } catch (e) {
    list.innerHTML = `<div class="feed-empty">Error loading activity: ${e.message}</div>`;
  }
}

// WebSocket Live updates
function connectWebSocket() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws/live`;

  try {
    websocket = new WebSocket(wsUrl);
    websocket.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === "chart_update") {
        // Increment counter
        const countEl = document.getElementById("live-events-count");
        if (countEl) countEl.textContent = parseInt(countEl.textContent || "0") + 1;
        if (currentTab === "activity") {
          loadActivityFeed();
        }
      }
    };
    websocket.onclose = () => {
      setTimeout(connectWebSocket, 5000);
    };
  } catch (e) {
    console.log("WebSocket init skipped:", e);
  }
}

// Filtering
function filterCurrentView(q) {
  if (currentTab === "grid") {
    if (!Array.isArray(gridData)) return;
    const filtered = gridData.filter(item => 
      item && (
        (item.name && item.name.toLowerCase().includes(q)) || 
        (item.genre && item.genre.toLowerCase().includes(q)) ||
        (item.country && item.country.toLowerCase().includes(q))
      )
    );
    renderSpotifyGrid(filtered);
  } else if (currentTab === "daily") {
    const filtered = dailyData.filter(d => 
      d.title.toLowerCase().includes(q) || 
      d.artist.toLowerCase().includes(q) || 
      (d.track_id && d.track_id.includes(q))
    );
    renderDailyTable(filtered);
  } else if (currentTab === "weekly") {
    const filtered = weeklyData.filter(d => 
      d.title.toLowerCase().includes(q) || 
      d.artist.toLowerCase().includes(q)
    );
    renderWeeklyTable(filtered);
  } else if (currentTab === "artists") {
    const filtered = artistsData.filter(a => a.artist_name.toLowerCase().includes(q));
    renderArtistsTable(filtered);
  } else if (currentTab === "listeners") {
    const filtered = listenersData.filter(l => l.artist_name.toLowerCase().includes(q));
    renderListenersTable(filtered);
  } else if (currentTab === "african") {
    if (africanActiveSubpane === "100m") {
      const filtered = africanTracksData.filter(t => t.title.toLowerCase().includes(q) || t.artist.toLowerCase().includes(q));
      renderAfrican100mTable(filtered);
    } else {
      const filtered = africanArtistsData.filter(a => a.artist_name.toLowerCase().includes(q) || a.country.toLowerCase().includes(q) || a.genre.toLowerCase().includes(q));
      renderAfricanArtistsTable(filtered);
    }
  } else if (currentTab === "billions") {
    const filtered = (billionsData || []).filter(b => 
      (b.song && b.song.toLowerCase().includes(q)) || 
      (b.artist && b.artist.toLowerCase().includes(q))
    );
    renderBillionsClub(filtered);
  } else if (currentTab === "compare") {
    filterCompareTracks(q);
  } else if (currentTab === "albums") {
    filterAfricanAlbums(q);
  } else if (currentTab === "chartmasters") {
    if (cmActiveSubpane === "artists") {
      const filtered = cmArtistsData.filter(a => a.artist.toLowerCase().includes(q) || (a.country && a.country.toLowerCase().includes(q)));
      renderChartmastersArtists(filtered);
    } else if (cmActiveSubpane === "songs") {
      const filtered = cmSongsData.filter(s => s.song.toLowerCase().includes(q) || s.artist.toLowerCase().includes(q));
      renderChartmastersSongs(filtered);
    } else if (cmActiveSubpane === "african") {
      const filtered = cmAfricanData.filter(a => a.artist.toLowerCase().includes(q) || (a.country && a.country.toLowerCase().includes(q)));
      renderChartmastersAfrican(filtered);
    }
  } else if (currentTab === "database") {
    if (dbActiveSubpane === "tracks") {
      const filtered = dbTracksData.filter(t => t.title.toLowerCase().includes(q) || (t.artist_name && t.artist_name.toLowerCase().includes(q)));
      renderDbTracks(filtered);
    } else if (dbActiveSubpane === "artists") {
      const filtered = dbArtistsData.filter(a => a.name.toLowerCase().includes(q) || (a.country && a.country.toLowerCase().includes(q)));
      renderDbArtists(filtered);
    } else if (dbActiveSubpane === "milestones") {
      const filtered = dbMilestonesData.filter(m => m.milestone.toLowerCase().includes(q) || m.artist.toLowerCase().includes(q) || m.track.toLowerCase().includes(q));
      renderDbMilestones(filtered);
    }
  }
}

// Modal Handlers
function setupModals() {
  document.querySelectorAll(".modal-close, .modal-backdrop").forEach(el => {
    el.addEventListener("click", () => {
      document.querySelectorAll(".modal").forEach(m => m.classList.remove("show"));
    });
  });
}

async function openTrackModal(trackId, fallbackTitle = "", fallbackArtist = "", fallbackStreams = 0, fallbackDaily = 0, fallbackUrl = "") {
  if (!trackId) return;
  const modal = document.getElementById("track-modal");
  const title = document.getElementById("modal-track-title");
  const body = document.getElementById("modal-track-body");

  title.textContent = fallbackTitle ? `${fallbackTitle}${fallbackArtist ? ' - ' + fallbackArtist : ''}` : `Loading Track Details...`;
  body.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Loading track analytics & country breakdown...</div>`;
  modal.classList.add("show");

  try {
    const res = await fetch(`/api/track/${encodeURIComponent(trackId)}`);
    const track = res.ok ? await res.json() : {};

    const trackTitle = track.title || fallbackTitle || "Track Analytics";
    const trackArtist = track.artist || fallbackArtist || "Unknown Artist";
    const totalStreams = (track.total_global_streams || 0) > 0 ? track.total_global_streams : (fallbackStreams || 0);
    const dailyStreams = (track.daily_streams || 0) > 0 ? track.daily_streams : (fallbackDaily || 0);
    const payoutUsd = track.payout_usd || Math.round(totalStreams * 0.0038);
    const spotifyUrl = track.spotify_url || fallbackUrl || (trackId.length === 22 ? `https://open.spotify.com/track/${trackId}` : "");
    const countries = track.countries || [];

    title.textContent = `${trackTitle}${trackArtist ? ' - ' + trackArtist : ''}`;
    body.innerHTML = `
      <div style="display:flex; gap:16px; margin-bottom:18px; align-items:center; flex-wrap:wrap;">
        ${track.cover_art_url ? `<img src="${track.cover_art_url}" style="width:92px; height:92px; border-radius:10px; object-fit:cover; box-shadow:0 6px 18px rgba(0,0,0,0.5);">` : `<div style="width:92px; height:92px; border-radius:10px; background:linear-gradient(135deg,#1db954,#1e293b); display:flex; align-items:center; justify-content:center; font-size:2rem;">🎵</div>`}
        <div style="flex:1; min-width:200px;">
          <h4 style="font-size:1.15rem; font-weight:800; color:var(--text-main); margin:0 0 4px;">${escapeHtml(trackTitle)}</h4>
          <p style="color:var(--spotify-green); font-size:0.9rem; font-weight:700; margin:0 0 8px; cursor:pointer;" onclick="document.getElementById('track-modal').classList.remove('show'); openArtistModal('${escapeHtml(track.artist_id || trackArtist)}');">
            ${escapeHtml(trackArtist)} ↗
          </p>
          ${track.album_name ? `<div style="font-size:0.78rem; color:var(--text-muted); margin-bottom:8px; cursor:pointer;" onclick="document.getElementById('track-modal').classList.remove('show'); openAlbumModal('${escapeHtml(track.album_name)}', '${escapeHtml(track.album_name)}', '${escapeHtml(trackArtist)}');">💿 Album: <strong style="color:var(--text-main); text-decoration:underline;">${escapeHtml(track.album_name)}</strong></div>` : ''}
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            ${spotifyUrl ? `<a href="${spotifyUrl}" target="_blank" class="btn btn-primary" style="padding:5px 12px; font-size:0.75rem; font-weight:800; border-radius:16px;">▶ Play on Spotify</a>` : ''}
            <button class="btn btn-secondary" onclick="document.getElementById('track-modal').classList.remove('show'); switchTab('compare'); document.querySelector('.compare-mode-btn[data-mode=songs]')?.click(); document.getElementById('hub-song-input-1').value='${escapeHtml(trackTitle)}'; runSongCompareHub('${escapeHtml(trackTitle)}', 'Calm Down');" style="padding:5px 12px; font-size:0.75rem; font-weight:700; border-radius:16px;">⚔️ Compare Song</button>
            <button class="btn btn-secondary share-matchup-btn" onclick="openShareModal({ type:'song', title:'🎵 ${escapeHtml(trackTitle)} on MAMA.STREAM', text:'🔥 ${escapeHtml(trackTitle)} by ${escapeHtml(trackArtist)} (${formatCompact(totalStreams)} streams) on MAMA.STREAM #MAMASTREAM', url: getPublicShareUrl('#grid') })" style="padding:5px 12px; font-size:0.75rem;">📤 Share</button>
          </div>
        </div>
      </div>

      <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(140px, 1fr)); gap:10px; margin-bottom:18px;">
        <div style="background:rgba(29,185,84,0.08); border:1px solid rgba(29,185,84,0.25); border-radius:10px; padding:12px;">
          <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Total Streams</div>
          <div class="streams-mono" style="font-size:1.15rem; font-weight:900; color:var(--spotify-green);">${totalStreams ? formatNum(totalStreams) : '-'}</div>
        </div>
        <div style="background:rgba(56,189,248,0.08); border:1px solid rgba(56,189,248,0.25); border-radius:10px; padding:12px;">
          <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Daily Velocity</div>
          <div class="streams-mono" style="font-size:1.15rem; font-weight:900; color:#38bdf8;">${dailyStreams ? '+' + formatNum(dailyStreams) : 'Tracking'}</div>
        </div>
        <div style="background:rgba(16,185,129,0.08); border:1px solid rgba(16,185,129,0.25); border-radius:10px; padding:12px;">
          <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Est. Payout</div>
          <div class="streams-mono" style="font-size:1.15rem; font-weight:900; color:#10b981;">$${formatNum(Math.round(payoutUsd))}</div>
        </div>
      </div>

      <h5 style="margin-bottom:10px; font-size:0.85rem; color:var(--text-muted); text-transform:uppercase;">Country Chart Breakdown:</h5>
      <div class="table-responsive" style="max-height:240px; overflow-y:auto;">
        <table class="data-table">
          <thead>
            <tr><th>Country</th><th class="text-right">Total Streams</th><th class="text-center">Peak Rank</th><th class="text-right">Peak Streams</th></tr>
          </thead>
          <tbody>
            ${countries.length ? countries.map(c => `
              <tr>
                <td>${escapeHtml(c.country_name)} (${c.country_code})</td>
                <td class="text-right streams-mono">${formatNum(c.total_streams)}</td>
                <td class="text-center font-bold">#${c.peak_rank || '-'}</td>
                <td class="text-right streams-mono">${formatNum(c.peak_streams)}</td>
              </tr>
            `).join("") : `<tr><td colspan="4" class="loading-cell" style="color:var(--text-muted); padding:18px;">Global catalog track — country chart history not separately listed on Kworb.</td></tr>`}
          </tbody>
        </table>
      </div>
    `;
  } catch (e) {
    body.innerHTML = `<div class="loading-cell text-red-500">Failed to load track: ${e.message}</div>`;
  }
}

async function openAlbumModal(albumIdOrTitle, fallbackTitle = "", fallbackArtist = "", fallbackCover = "", fallbackStreams = 0, fallbackYear = "") {
  if (!albumIdOrTitle) return;
  const modal = document.getElementById("album-modal");
  const titleEl = document.getElementById("modal-album-title");
  const body = document.getElementById("modal-album-body");
  if (!modal || !titleEl || !body) return;

  titleEl.textContent = fallbackTitle || albumIdOrTitle;
  body.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Loading album analytics & tracklist...</div>`;
  modal.classList.add("show");

  try {
    const qs = new URLSearchParams();
    if (fallbackTitle) qs.set("title", fallbackTitle);
    if (fallbackArtist) qs.set("artist", fallbackArtist);
    const res = await fetch(`/api/album/${encodeURIComponent(albumIdOrTitle)}${qs.toString() ? '?' + qs.toString() : ''}`);
    const alb = res.ok ? await res.json() : {};

    const albTitle = alb.title || fallbackTitle || albumIdOrTitle;
    const albArtist = alb.artist_name || fallbackArtist || "Unknown Artist";
    const cover = alb.cover_url || fallbackCover || "/static/placeholder.png";
    const year = alb.release_year || fallbackYear || "";
    const totalStreams = (alb.total_streams || 0) > 0 ? alb.total_streams : (fallbackStreams || 0);
    const tracks = alb.tracks || [];
    const trackCount = alb.track_count || tracks.length || 0;
    const avgStreams = alb.avg_per_track || (trackCount > 0 ? Math.round(totalStreams / trackCount) : 0);
    const payoutUsd = alb.payout_usd || Math.round(totalStreams * 0.0038);

    titleEl.textContent = `${albTitle} — ${albArtist}`;
    body.innerHTML = `
      <div style="display:flex; gap:18px; margin-bottom:20px; align-items:center; flex-wrap:wrap; background:var(--bg-card-alt); padding:16px; border-radius:12px; border:1px solid var(--border-color);">
        <img src="${cover}" alt="${escapeHtml(albTitle)}" style="width:104px; height:104px; border-radius:10px; object-fit:cover; box-shadow:0 8px 22px rgba(0,0,0,0.6);" onerror="this.src='https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=300'">
        <div style="flex:1; min-width:210px;">
          <div style="font-size:0.72rem; color:#f59e0b; font-weight:800; text-transform:uppercase; letter-spacing:0.6px; margin-bottom:4px;">💿 ${escapeHtml(alb.badge || 'Official Studio Album')} ${year ? '• ' + escapeHtml(String(year)) : ''}</div>
          <h3 style="font-size:1.3rem; font-weight:900; color:var(--text-main); margin:0 0 4px;">${escapeHtml(albTitle)}</h3>
          <div style="font-size:0.95rem; color:var(--spotify-green); font-weight:700; margin-bottom:10px; cursor:pointer;" onclick="document.getElementById('album-modal').classList.remove('show'); openArtistModal('${escapeHtml(alb.artist_id || albArtist)}');">
            by ${escapeHtml(albArtist)} ↗
          </div>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <button class="btn btn-primary" onclick="document.getElementById('album-modal').classList.remove('show'); compareAlbumWith('${escapeHtml(albTitle)}', '${escapeHtml(albArtist)}')" style="padding:5px 12px; font-size:0.76rem; font-weight:800; border-radius:16px;">⚔️ Compare Album</button>
            <button class="btn btn-secondary share-matchup-btn" onclick="shareAlbumMatchup('${escapeHtml(albTitle)}', '${escapeHtml(albArtist)}')" style="padding:5px 12px; font-size:0.76rem;">📤 Share Album</button>
            ${alb.spotify_url ? `<a href="${alb.spotify_url}" target="_blank" class="btn btn-secondary" style="padding:5px 12px; font-size:0.76rem; font-weight:700; border-radius:16px;">▶ Open on Spotify</a>` : ''}
          </div>
        </div>
      </div>

      <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(140px, 1fr)); gap:10px; margin-bottom:20px;">
        <div style="background:rgba(29,185,84,0.08); border:1px solid rgba(29,185,84,0.25); border-radius:10px; padding:12px;">
          <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Album Streams</div>
          <div class="streams-mono" style="font-size:1.15rem; font-weight:900; color:var(--spotify-green);">${totalStreams ? formatNum(totalStreams) : '-'}</div>
        </div>
        <div style="background:rgba(56,189,248,0.08); border:1px solid rgba(56,189,248,0.25); border-radius:10px; padding:12px;">
          <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Avg / Track</div>
          <div class="streams-mono" style="font-size:1.15rem; font-weight:900; color:#38bdf8;">${avgStreams ? formatCompact(avgStreams) : '-'}</div>
        </div>
        <div style="background:rgba(245,158,11,0.08); border:1px solid rgba(245,158,11,0.25); border-radius:10px; padding:12px;">
          <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Tracks</div>
          <div class="streams-mono" style="font-size:1.15rem; font-weight:900; color:#f59e0b;">${trackCount || '-'}</div>
        </div>
        <div style="background:rgba(16,185,129,0.08); border:1px solid rgba(16,185,129,0.25); border-radius:10px; padding:12px;">
          <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Est. Payout</div>
          <div class="streams-mono" style="font-size:1.15rem; font-weight:900; color:#10b981;">$${formatNum(Math.round(payoutUsd))}</div>
        </div>
      </div>

      <h5 style="margin-bottom:10px; font-size:0.85rem; color:var(--text-muted); text-transform:uppercase;">Album Tracklist & Stream Counts:</h5>
      <div class="table-responsive" style="max-height:300px; overflow-y:auto;">
        <table class="data-table">
          <thead>
            <tr><th width="45">#</th><th>Track Title</th><th class="text-right">Streams</th><th class="text-right">Daily</th><th class="text-center" width="55">Play</th></tr>
          </thead>
          <tbody>
            ${tracks.length ? tracks.map((t, idx) => `
              <tr style="cursor:pointer;" onclick="document.getElementById('album-modal').classList.remove('show'); openTrackModal('${escapeHtml(t.id || t.title)}', '${escapeHtml(t.title)}', '${escapeHtml(t.artist_name || albArtist)}', ${t.total_streams || 0}, ${t.daily_streams || 0}, '${escapeHtml(t.spotify_url || '')}');">
                <td class="rank-cell">${t.track_number || (idx + 1)}</td>
                <td><div class="track-title" style="font-weight:700; color:var(--text-main);">${escapeHtml(t.title)}</div></td>
                <td class="text-right streams-mono" style="color:var(--spotify-green); font-weight:700;">${t.total_streams ? formatNum(t.total_streams) : '-'}</td>
                <td class="text-right streams-mono" style="color:var(--color-up);">${t.daily_streams ? '+' + formatNum(t.daily_streams) : '-'}</td>
                <td class="text-center">${t.spotify_url ? `<a href="${t.spotify_url}" target="_blank" onclick="event.stopPropagation()" class="action-btn" style="padding:2px 8px; font-size:0.75rem;">▶</a>` : '-'}</td>
              </tr>
            `).join("") : `<tr><td colspan="5" class="loading-cell" style="color:var(--text-muted); padding:20px;">Tracklist not yet cached for this album. Click "Open on Spotify" or view Artist Profile for full discography.</td></tr>`}
          </tbody>
        </table>
      </div>
    `;
  } catch (e) {
    body.innerHTML = `<div class="loading-cell text-red-500">Failed to load album details: ${e.message}</div>`;
  }
}

const _clientArtistModalCache = new Map();
const _inflightArtistPrefetches = new Set();

function prefetchArtistModal(artistId) {
  if (!artistId || artistId === 'undefined' || artistId === 'null') return;
  if (_clientArtistModalCache.has(artistId) || _inflightArtistPrefetches.has(artistId)) return;
  _inflightArtistPrefetches.add(artistId);
  fetch(`/api/artist/${encodeURIComponent(artistId)}`)
    .then(res => res.ok ? res.json() : null)
    .then(disco => {
      if (disco && disco.artist_name) _clientArtistModalCache.set(artistId, disco);
    })
    .catch(() => {})
    .finally(() => _inflightArtistPrefetches.delete(artistId));
}

async function openArtistModal(artistId) {
  if (!artistId || artistId === 'undefined' || artistId === 'null') return;
  const modal = document.getElementById("artist-modal");
  const title = document.getElementById("modal-artist-name");
  const body = document.getElementById("modal-artist-body");

  // Check if artist is already in gridData to get real image & quick stats instantly
  const cachedArtist = Array.isArray(gridData) ? gridData.find(g => 
    g && (g.id === artistId || g.name?.toLowerCase() === artistId.toLowerCase())
  ) : null;
  let realImage = cachedArtist ? cachedArtist.image_url : null;

  modal.classList.add("show");

  // 0ms instant display if already in client memory
  if (_clientArtistModalCache.has(artistId)) {
    const disco = _clientArtistModalCache.get(artistId);
    _renderArtistModalBody(disco, cachedArtist, artistId);
    return;
  }

  title.textContent = '';
  const heroLoadBg = realImage || '';
  body.innerHTML = `
    <!-- Instant Spotify-style loading hero (before data arrives) -->
    <div class="spotify-artist-hero spotify-hero-loading" style="${heroLoadBg ? `background-image: url('${heroLoadBg}');` : 'background: linear-gradient(180deg, #1a1a2e 0%, #121212 100%);'}">
      <div class="spotify-artist-hero-content">
        <div class="spotify-verified-header">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="#38bdf8"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z"/></svg>
          <span>Verified Artist</span>
        </div>
        <h1 class="spotify-hero-name">${escapeHtml(cachedArtist?.name || artistId)}</h1>
        <div class="spotify-hero-listeners"><span style="opacity:0.7;">Loading live stats...</span></div>
        <div class="spotify-hero-chips">
          ${cachedArtist?.flag ? `<span class="spotify-hero-chip">${cachedArtist.flag} ${escapeHtml(cachedArtist.country || '')}</span>` : ''}
          ${cachedArtist?.total_streams ? `<span class="spotify-hero-chip" style="color:var(--spotify-green); font-weight:700;">${formatNum(cachedArtist.total_streams)} streams</span>` : ''}
        </div>
      </div>
    </div>
    <div class="loading-cell" style="margin-top:8px;"><div class="spinner"></div> Loading analytics...</div>
  `;

  try {
    // Fetch Kworb / Spotify discography streams with generous 25s timeout
    const resDisco = await fetch(`/api/artist/${encodeURIComponent(artistId)}`, { signal: AbortSignal.timeout(25000) });
    if (!resDisco.ok) {
      throw new Error(`Failed to load artist stats (HTTP ${resDisco.status})`);
    }
    const disco = await resDisco.json();
    _clientArtistModalCache.set(artistId, disco);
    if (disco.artist_id) _clientArtistModalCache.set(disco.artist_id, disco);
    if (disco.artist_name) _clientArtistModalCache.set(disco.artist_name, disco);
    _renderArtistModalBody(disco, cachedArtist, artistId);
  } catch (e) {
    console.warn("Artist modal fetch error:", e);
    // Graceful fallback: render artist using available card or basic data rather than empty error
    const fallbackDisco = {
      artist_name: cachedArtist?.name || artistId,
      artist_id: cachedArtist?.id || artistId,
      image_url: cachedArtist?.image_url || null,
      country: cachedArtist?.country || "Verified Artist",
      flag: cachedArtist?.flag || "🎵",
      genre: cachedArtist?.genre || "Music",
      summary: {
        Streams: { total: cachedArtist?.total_streams || 0 },
        Daily: { total: cachedArtist?.daily_streams || 0 },
        Tracks: { total: cachedArtist?.tracks_count || 0 }
      },
      songs: [],
      albums: []
    };
    _renderArtistModalBody(fallbackDisco, cachedArtist, artistId);
    const isTimeout = e.name === "TimeoutError" || e.message?.includes("timed out") || e.message?.includes("signal");
    const noticeDiv = document.createElement("div");
    noticeDiv.style.cssText = "background:rgba(245,158,11,0.12); border:1px solid rgba(245,158,11,0.3); border-radius:8px; padding:12px 16px; margin-bottom:16px; display:flex; justify-content:space-between; align-items:center; font-size:0.84rem; color:#f59e0b;";
    noticeDiv.innerHTML = `
      <span>${isTimeout ? "⏳ Full discography is currently syncing. Showing available artist profile." : "⚠️ Discography sync in progress."}</span>
      <button class="btn btn-secondary" style="font-size:0.75rem; padding:5px 12px; font-weight:700; cursor:pointer;" onclick="openArtistModal('${escapeHtml(artistId)}')">
        🔄 Refresh
      </button>
    `;
    body.insertBefore(noticeDiv, body.firstChild);
  }
}

function _renderArtistModalBody(disco, cachedArtist, artistId) {
  const title = document.getElementById("modal-artist-name");
  const body = document.getElementById("modal-artist-body");

  let realImage = cachedArtist ? cachedArtist.image_url : null;
  if (!realImage && disco.image_url) {
    realImage = disco.image_url;
  }

    const totalStreams = disco.summary?.Streams?.total || 0;
    const dailyStreams = disco.summary?.Daily?.total || 0;
    const monthlyListeners = disco.monthly_listeners || cachedArtist?.monthly_listeners || 0;
    const monthlyListenersFormatted = (disco.monthly_listeners_formatted && disco.monthly_listeners_formatted !== '0') ? disco.monthly_listeners_formatted : (monthlyListeners ? formatNum(monthlyListeners) : '-');
    const songsOver100m = (disco.songs || []).filter(s => (s.total_streams || 0) >= 100_000_000).length;

    const artistDisplayName = disco.artist_name || (cachedArtist ? cachedArtist.name : artistId);
    const rawCountry = (cachedArtist && cachedArtist.country && cachedArtist.country !== 'null')
      ? cachedArtist.country
      : ((disco.country && disco.country !== 'null') ? disco.country : 'Global');
    const rawFlag = (cachedArtist && cachedArtist.flag) ? cachedArtist.flag : (disco.flag || '🎵');
    const countryFlag = `${rawFlag} ${rawCountry}`;
    const genre = (cachedArtist && cachedArtist.genre && cachedArtist.genre !== 'null') ? cachedArtist.genre : (disco.genre || 'Music');

    // Extract multi-platform streaming statistics
    const platforms = disco.platforms || {};
    const boomplay = platforms.boomplay || {};
    const audiomack = platforms.audiomack || {};
    const yt = platforms.youtube || disco.youtube || {};
    const sp = platforms.spotify || {};
    const deezer = platforms.deezer || {};
    const lastfm = platforms.lastfm || {};
    const genius = platforms.genius || {};
    const soundcloud = platforms.soundcloud || {};
    const albums = disco.albums || [];

    const ytViews = Number(yt.view_count || yt.views || 0);
    const bmStreams = (boomplay && boomplay.is_published && boomplay.streams > 0) ? Number(boomplay.streams) : 0;
    const amPlays = (audiomack && audiomack.is_tracked && audiomack.plays > 0) ? Number(audiomack.plays) : 0;
    const computedCombined = (totalStreams || 0) + ytViews + bmStreams + amPlays;

    let totalCombinedFormatted = platforms.total_combined_formatted || (totalStreams ? formatNum(totalStreams) : '-');
    let dominantBadge = platforms.dominant_platform || 'Spotify Dominant 🟢';
    let spShare = sp.share_pct || (totalStreams > 0 ? 100 : 0);
    let bmShare = boomplay.share_pct || 0;
    let amShare = audiomack.share_pct || 0;
    let ytShare = yt.share_pct || 0;

    if (computedCombined > 0 && ytViews > 0 && ytShare === 0) {
      spShare = Math.round(((totalStreams || 0) / computedCombined) * 100);
      ytShare = Math.round((ytViews / computedCombined) * 100);
      bmShare = Math.round((bmStreams / computedCombined) * 100);
      amShare = Math.round((amPlays / computedCombined) * 100);
      totalCombinedFormatted = formatNum(computedCombined);
      if (ytShare > spShare && ytShare >= 55) dominantBadge = 'YouTube Dominant 🔴';
      else if (spShare >= 65) dominantBadge = 'Spotify Dominant 🟢';
      else dominantBadge = 'Multi-Platform Balanced 🌐';
    }

    // Build list of active tracked platform cards (excluding confidential & non-tracked platforms)
    const activePlatformCards = [];

    // 1. Spotify (always tracked)
    activePlatformCards.push(`
      <div style="background:rgba(29,185,84,0.07); border:1px solid rgba(29,185,84,0.28); border-radius:8px; padding:12px 14px; display:flex; flex-direction:column; justify-content:space-between; gap:8px;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <span style="color:#1db954; font-size:0.72rem; font-weight:800; text-transform:uppercase; letter-spacing:0.5px;">Spotify</span>
          <span id="modal-platform-sp-share" style="font-size:0.7rem; color:var(--text-muted); font-weight:700;">${spShare}%</span>
        </div>
        <div>
          <div style="font-size:clamp(0.95rem, 3.8vw, 1.15rem); font-weight:900; color:var(--text-main); font-family:var(--font-mono); overflow-wrap:anywhere;">${sp.streams_formatted || formatNum(totalStreams)}</div>
          <div style="font-size:0.72rem; color:var(--text-muted); margin-top:2px;">Streams</div>
        </div>
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
          <span style="font-size:0.68rem; color:#1db954; font-weight:700;">${songsOver100m}x 100M+</span>
          ${disco.spotify_url ? `<a href="${disco.spotify_url}" target="_blank" style="background:#1db954; color:#000; font-size:0.68rem; font-weight:800; padding:3px 8px; border-radius:4px; text-decoration:none;">Open ↗</a>` : ''}
        </div>
      </div>
    `);

    // 2. YouTube (always tracked)
    activePlatformCards.push(`
      <div style="background:rgba(239,68,68,0.07); border:1px solid rgba(239,68,68,0.28); border-radius:8px; padding:12px 14px; display:flex; flex-direction:column; justify-content:space-between; gap:8px;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <span style="color:#ef4444; font-size:0.72rem; font-weight:800; text-transform:uppercase; letter-spacing:0.5px;">YouTube</span>
          <span id="modal-platform-yt-share" style="font-size:0.7rem; color:var(--text-muted); font-weight:700;">${ytShare}%</span>
        </div>
        <div>
          <div id="modal-platform-yt-views" style="font-size:clamp(0.95rem, 3.8vw, 1.15rem); font-weight:900; color:#ef4444; font-family:var(--font-mono); overflow-wrap:anywhere;">${yt.views_formatted || (yt.view_count ? formatNum(yt.view_count) : '-')}</div>
          <div style="font-size:0.72rem; color:var(--text-muted); margin-top:2px;">Video Views</div>
        </div>
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
          <span id="modal-platform-yt-subs" style="font-size:0.68rem; color:#38bdf8; font-weight:700;">${yt.subscriber_count ? formatNum(yt.subscriber_count) + ' Subs' : 'Channel'}</span>
          <a id="modal-platform-yt-link" href="${yt.youtube_url || '#'}" target="_blank" style="background:#ef4444; color:#fff; font-size:0.68rem; font-weight:800; padding:3px 8px; border-radius:4px; text-decoration:none;">Channel ↗</a>
        </div>
      </div>
    `);

    // 3. Boomplay (ONLY if published and streams > 0)
    if (boomplay && boomplay.is_published && boomplay.streams > 0) {
      activePlatformCards.push(`
        <div style="background:rgba(249,115,22,0.07); border:1px solid rgba(249,115,22,0.28); border-radius:8px; padding:12px 14px; display:flex; flex-direction:column; justify-content:space-between; gap:8px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="color:#f97316; font-size:0.72rem; font-weight:800; text-transform:uppercase; letter-spacing:0.5px;">Boomplay</span>
            <span style="font-size:0.7rem; color:var(--text-muted); font-weight:700;">${bmShare > 0 ? bmShare + '%' : 'Milestone'}</span>
          </div>
          <div>
            <div style="font-size:1.15rem; font-weight:900; color:#f97316; font-family:var(--font-mono);">${boomplay.streams_formatted || formatNum(boomplay.streams)}</div>
            <div style="font-size:0.72rem; color:var(--text-muted); margin-top:2px;">Streams</div>
          </div>
          <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
            <span style="font-size:0.68rem; color:#f97316; font-weight:700;">${boomplay.club || boomplay.badge || 'Official Club'}</span>
            <a href="${boomplay.url || 'https://www.boomplay.com/search/' + encodeURIComponent(artistDisplayName)}" target="_blank" style="background:#f97316; color:var(--text-main); font-size:0.68rem; font-weight:800; padding:3px 8px; border-radius:4px; text-decoration:none;">Open ↗</a>
          </div>
        </div>
      `);
    }

    // 4. Audiomack (ONLY if tracked and plays > 0)
    if (audiomack && audiomack.is_tracked && audiomack.plays > 0) {
      activePlatformCards.push(`
        <div style="background:rgba(234,179,8,0.07); border:1px solid rgba(234,179,8,0.28); border-radius:8px; padding:12px 14px; display:flex; flex-direction:column; justify-content:space-between; gap:8px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="color:#eab308; font-size:0.72rem; font-weight:800; text-transform:uppercase; letter-spacing:0.5px;">Audiomack</span>
            <span style="font-size:0.7rem; color:var(--text-muted); font-weight:700;">${amShare}%</span>
          </div>
          <div>
            <div style="font-size:1.15rem; font-weight:900; color:#eab308; font-family:var(--font-mono);">${audiomack.plays_formatted || formatNum(audiomack.plays)}</div>
            <div style="font-size:0.72rem; color:var(--text-muted); margin-top:2px;">Plays</div>
          </div>
          <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
            <span style="font-size:0.68rem; color:#eab308; font-weight:700;">${audiomack.badge || 'Verified'}</span>
            <a href="${audiomack.url || 'https://audiomack.com/search?q=' + encodeURIComponent(artistDisplayName)}" target="_blank" style="background:#eab308; color:#000; font-size:0.68rem; font-weight:800; padding:3px 8px; border-radius:4px; text-decoration:none;">Open ↗</a>
          </div>
        </div>
      `);
    }

    // 5. Deezer (ONLY if tracked with fans > 0 or verified profile)
    if (deezer && (deezer.fans > 0 || deezer.is_verified)) {
      activePlatformCards.push(`
        <div style="background:rgba(168,85,247,0.07); border:1px solid rgba(168,85,247,0.28); border-radius:8px; padding:12px 14px; display:flex; flex-direction:column; justify-content:space-between; gap:8px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="color:#a855f7; font-size:0.72rem; font-weight:800; text-transform:uppercase; letter-spacing:0.5px;">Deezer</span>
            <span style="font-size:0.7rem; color:var(--text-muted); font-weight:700;">${deezer.is_verified ? 'Verified' : ''}</span>
          </div>
          <div>
            <div style="font-size:1.15rem; font-weight:900; color:#a855f7; font-family:var(--font-mono);">${deezer.fans_formatted || (deezer.fans ? formatNum(deezer.fans) : '-')}</div>
            <div style="font-size:0.72rem; color:var(--text-muted); margin-top:2px;">Fans</div>
          </div>
          <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
            <span style="font-size:0.68rem; color:#a855f7; font-weight:700;">${deezer.badge || 'Official'}</span>
            <a href="${deezer.url || 'https://www.deezer.com/search/' + encodeURIComponent(artistDisplayName)}" target="_blank" style="background:#a855f7; color:#fff; font-size:0.68rem; font-weight:800; padding:3px 8px; border-radius:4px; text-decoration:none;">Open ↗</a>
          </div>
        </div>
      `);
    }

    // 6. Last.fm (ONLY if tracked with scrobbles > 0)
    if (lastfm && (lastfm.scrobbles > 0 || lastfm.listeners > 0)) {
      activePlatformCards.push(`
        <div style="background:rgba(217,35,35,0.07); border:1px solid rgba(217,35,35,0.28); border-radius:8px; padding:12px 14px; display:flex; flex-direction:column; justify-content:space-between; gap:8px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="color:#d92323; font-size:0.72rem; font-weight:800; text-transform:uppercase; letter-spacing:0.5px;">Last.fm</span>
            <span style="font-size:0.7rem; color:var(--text-muted); font-weight:700;">Scrobbles</span>
          </div>
          <div>
            <div style="font-size:1.15rem; font-weight:900; color:var(--text-main); font-family:var(--font-mono);">${lastfm.scrobbles_formatted || formatNum(lastfm.scrobbles)}</div>
            <div style="font-size:0.72rem; color:var(--text-muted); margin-top:2px;">${lastfm.listeners_formatted ? lastfm.listeners_formatted + ' Listeners' : 'Scrobbles'}</div>
          </div>
          <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
            <span style="font-size:0.68rem; color:#d92323; font-weight:700;">${lastfm.badge || 'Scrobbler'}</span>
            <a href="${lastfm.lastfm_url || 'https://www.last.fm/music/' + encodeURIComponent(artistDisplayName)}" target="_blank" style="background:#d92323; color:#fff; font-size:0.68rem; font-weight:800; padding:3px 8px; border-radius:4px; text-decoration:none;">Open ↗</a>
          </div>
        </div>
      `);
    }

    // 7. Genius (ONLY if tracked with pageviews > 0)
    if (genius && (genius.pageviews > 0 || (genius.top_songs && genius.top_songs.length > 0))) {
      activePlatformCards.push(`
        <div style="background:rgba(255,255,100,0.07); border:1px solid rgba(255,255,100,0.28); border-radius:8px; padding:12px 14px; display:flex; flex-direction:column; justify-content:space-between; gap:8px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="color:#ffff64; font-size:0.72rem; font-weight:800; text-transform:uppercase; letter-spacing:0.5px;">Genius</span>
            <span style="font-size:0.7rem; color:var(--text-muted); font-weight:700;">Lyrics</span>
          </div>
          <div>
            <div style="font-size:1.15rem; font-weight:900; color:#ffff64; font-family:var(--font-mono);">${genius.pageviews_formatted || formatNum(genius.pageviews)}</div>
            <div style="font-size:0.72rem; color:var(--text-muted); margin-top:2px;">Pageviews</div>
          </div>
          <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
            <span style="font-size:0.68rem; color:#ffff64; font-weight:700;">${genius.badge || 'Verified'}</span>
            <a href="${genius.genius_url || 'https://genius.com/search?q=' + encodeURIComponent(artistDisplayName)}" target="_blank" style="background:#ffff64; color:#000; font-size:0.68rem; font-weight:800; padding:3px 8px; border-radius:4px; text-decoration:none;">Open ↗</a>
          </div>
        </div>
      `);
    }

    // 8. SoundCloud (ONLY if tracked with followers > 0 or tracks > 0)
    if (soundcloud && (soundcloud.followers > 0 || soundcloud.track_count > 0)) {
      activePlatformCards.push(`
        <div style="background:rgba(255,85,0,0.07); border:1px solid rgba(255,85,0,0.28); border-radius:8px; padding:12px 14px; display:flex; flex-direction:column; justify-content:space-between; gap:8px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="color:#ff5500; font-size:0.72rem; font-weight:800; text-transform:uppercase; letter-spacing:0.5px;">SoundCloud</span>
            <span style="font-size:0.7rem; color:var(--text-muted); font-weight:700;">Tracks</span>
          </div>
          <div>
            <div style="font-size:1.15rem; font-weight:900; color:#ff5500; font-family:var(--font-mono);">${soundcloud.followers_formatted || formatNum(soundcloud.followers)}</div>
            <div style="font-size:0.72rem; color:var(--text-muted); margin-top:2px;">Followers • ${soundcloud.track_count ? soundcloud.track_count + ' Tracks' : 'Catalog'}</div>
          </div>
          <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
            <span style="font-size:0.68rem; color:#ff5500; font-weight:700;">${soundcloud.badge || 'Profile'}</span>
            <a href="${soundcloud.soundcloud_url || 'https://soundcloud.com/search?q=' + encodeURIComponent(artistDisplayName)}" target="_blank" style="background:#ff5500; color:#fff; font-size:0.68rem; font-weight:800; padding:3px 8px; border-radius:4px; text-decoration:none;">Open ↗</a>
          </div>
        </div>
      `);
    }

    // Build verified share bars only for platforms with non-zero streams
    const sharePills = [];
    const shareBars = [];
    if (spShare > 0) {
      sharePills.push(`🟢 Spotify ${spShare}%`);
      shareBars.push(`<div style="width:${spShare}%; background:#1db954;" title="Spotify: ${spShare}%"></div>`);
    }
    if (ytShare > 0) {
      sharePills.push(`🔴 YouTube ${ytShare}%`);
      shareBars.push(`<div style="width:${ytShare}%; background:#ef4444;" title="YouTube: ${ytShare}%"></div>`);
    }
    if (bmShare > 0 && boomplay && boomplay.is_published && boomplay.streams > 0) {
      sharePills.push(`🟠 Boomplay ${bmShare}%`);
      shareBars.push(`<div style="width:${bmShare}%; background:#f97316;" title="Boomplay: ${bmShare}%"></div>`);
    }
    if (amShare > 0 && audiomack && audiomack.is_tracked && audiomack.plays > 0) {
      sharePills.push(`🟡 Audiomack ${amShare}%`);
      shareBars.push(`<div style="width:${amShare}%; background:#eab308;" title="Audiomack: ${amShare}%"></div>`);
    }

    const sumS = (disco.summary && disco.summary.Streams) || {};
    const sumD = (disco.summary && disco.summary.Daily) || {};
    const sumT = (disco.summary && disco.summary.Tracks) || {};
    const leadS = sumS.as_lead || 0;
    const soloS = sumS.solo || 0;
    const featS = sumS.as_feature || 0;
    const leadT = sumT.as_lead || 0;
    const soloT = sumT.solo || 0;
    const featT = sumT.as_feature || 0;
    const totalT = sumT.total || (disco.songs || []).length;

    const heroBgImage = realImage || 'https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4';
    title.textContent = escapeHtml(artistDisplayName);
    body.innerHTML = `
      <!-- Spotify Immersive Artist Hero with Perfect Background Blending -->
      <div class="spotify-artist-hero" style="background-image: url('${heroBgImage}');">
        <div class="spotify-artist-hero-content">
          <div class="spotify-verified-header">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="#38bdf8"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z"/></svg>
            <span>Verified Artist</span>
          </div>

          <h1 class="spotify-hero-name">${escapeHtml(artistDisplayName)}</h1>

          <div class="spotify-hero-listeners">
            <strong>${monthlyListenersFormatted}</strong> monthly listeners
          </div>

          <div class="spotify-hero-chips">
            <span class="spotify-hero-chip">${countryFlag}</span>
            <span class="spotify-hero-chip">${escapeHtml(genre)}</span>
            <span class="spotify-hero-chip" style="color:var(--color-new); font-weight:700;">${songsOver100m} tracks 100M+</span>
            <span class="spotify-hero-chip" style="color:#a855f7; font-weight:700;">🎧 ${formatCompact(monthlyListeners)} Listeners</span>
          </div>
        </div>
      </div>

      <!-- Spotify Action Ribbon (Compare, Share, Spotify Profile) -->
      <div class="spotify-action-ribbon">
        <button class="spotify-pill-btn btn-highlight" onclick="launchArtistCompare('${escapeHtml(artistDisplayName)}')" title="Compare ${escapeHtml(artistDisplayName)} head-to-head">
          <span>⚔️ Compare Artist</span>
        </button>

        <button class="spotify-pill-btn share-matchup-btn" onclick="shareArtist('${escapeHtml(artistDisplayName)}', '${formatNum(totalStreams)}')" title="Share ${escapeHtml(artistDisplayName)} on MAMA.STREAM">
          <i data-lucide="share-2"></i>
          <span>Share</span>
        </button>

        ${disco.spotify_url ? `
          <a href="${disco.spotify_url}" target="_blank" class="spotify-pill-btn btn-spotify" title="Open official artist profile on Spotify">
            <svg viewBox="0 0 24 24" fill="currentColor" width="14" height="14" style="margin-right:2px;"><path d="M12 0C5.4 0 0 5.4 0 12s5.4 12 12 12 12-5.4 12-12S18.66 0 12 0zm5.521 17.34c-.24.359-.66.48-1.021.24-2.82-1.74-6.36-2.101-10.561-1.141-.418.122-.779-.179-.899-.539-.12-.421.18-.78.54-.9 4.56-1.021 8.52-.6 11.64 1.32.42.18.479.659.301 1.02zm1.44-3.3c-.301.42-.841.6-1.262.3-3.239-1.98-8.159-2.58-11.939-1.38-.479.12-1.02-.12-1.14-.6-.12-.48.12-1.021.6-1.141C9.6 9.9 15 10.561 18.72 12.84c.361.181.54.78.241 1.2zm.12-3.36C15.24 8.4 8.82 8.16 5.16 9.301c-.6.179-1.2-.181-1.38-.721-.18-.601.18-1.2.72-1.381 4.26-1.26 11.28-1.02 15.721 1.621.539.3.719 1.02.419 1.56-.299.421-1.02.599-1.559.3z"/></svg>
            <span>Spotify ↗</span>
          </a>
        ` : ''}
      </div>

      <!-- 4-Metric Spotify Glass Cards Grid -->
      <div class="spotify-stat-grid">
        <div class="spotify-stat-card">
          <span class="spotify-stat-label">Monthly Listeners</span>
          <span class="spotify-stat-value" style="color:#a855f7;">${monthlyListenersFormatted}</span>
          <span class="spotify-stat-sub">Active Spotify audience</span>
        </div>

        <div class="spotify-stat-card">
          <span class="spotify-stat-label">Spotify Streams</span>
          <span class="spotify-stat-value" style="color:var(--spotify-green);">${formatNum(totalStreams)}</span>
          <span class="spotify-stat-sub">${formatCompact(totalStreams)} catalog streams</span>
        </div>

        <div class="spotify-stat-card">
          <span class="spotify-stat-label">Daily Streams</span>
          <span class="spotify-stat-value" style="color:var(--color-new);">${dailyStreams ? '+' + formatNum(dailyStreams) : '-'}</span>
          <span class="spotify-stat-sub">${dailyStreams ? formatCompact(dailyStreams) + ' added daily' : 'Daily tracking active'}</span>
        </div>

        <div class="spotify-stat-card">
          <span class="spotify-stat-label">Catalog & Hits</span>
          <span class="spotify-stat-value">${disco.total_songs || (disco.songs || []).length}</span>
          <span class="spotify-stat-sub">${songsOver100m} tracks over 100M+</span>
        </div>
      </div>

      <!-- Compact 1-Line Lead / Solo / Feature Breakdown (Tap to Expand) -->
      ${totalT > 0 ? `
      <details class="lead-breakdown-details">
        <summary class="lead-breakdown-summary">
          <span class="lead-summary-pills">
            <span>Lead: <strong>${formatCompact(leadS)}</strong> (${leadT})</span>
            <span>•</span>
            <span>Solo: <strong>${formatCompact(soloS)}</strong> (${soloT})</span>
            <span>•</span>
            <span>Feature: <strong>${formatCompact(featS)}</strong> (${featT})</span>
          </span>
          <span class="lead-toggle-label">▾ Breakdown</span>
        </summary>
        <div class="lead-breakdown-table-wrap">
          <table class="lead-breakdown-table">
            <thead>
              <tr><th></th><th>Total</th><th>As Lead</th><th>Solo</th><th>As Feature (*)</th></tr>
            </thead>
            <tbody>
              <tr>
                <td>Streams</td>
                <td>${formatNum(sumS.total || totalStreams)}</td>
                <td>${formatNum(leadS)}</td>
                <td>${formatNum(soloS)}</td>
                <td>${formatNum(featS)}</td>
              </tr>
              <tr>
                <td>Daily</td>
                <td>${formatNum(sumD.total || dailyStreams)}</td>
                <td>${formatNum(sumD.as_lead || 0)}</td>
                <td>${formatNum(sumD.solo || 0)}</td>
                <td>${formatNum(sumD.as_feature || 0)}</td>
              </tr>
              <tr>
                <td>Tracks</td>
                <td>${totalT}</td>
                <td>${leadT}</td>
                <td>${soloT}</td>
                <td>${featT}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </details>
      ` : ''}

      <!-- Multi-Platform Streaming -->
      <div class="multi-platform-hub">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px; border-bottom:1px solid var(--border-color); padding-bottom:12px;">
          <div style="display:flex; align-items:center; gap:8px;">
            <span style="font-size:1.05rem;">🌐</span>
            <span style="color:var(--text-main); font-size:1rem; font-weight:800; letter-spacing:0.2px;">Streaming Platforms</span>
            <span style="background:rgba(56,189,248,0.12); color:#38bdf8; border:1px solid rgba(56,189,248,0.3); font-size:0.68rem; font-weight:700; padding:2px 8px; border-radius:12px;">${activePlatformCards.length} Platforms</span>
          </div>

          <div style="text-align:right;">
            <div style="font-size:0.68rem; text-transform:uppercase; color:var(--text-muted); font-weight:700;">Total Streams</div>
            <div style="display:flex; align-items:center; gap:8px; justify-content:flex-end; flex-wrap:wrap;">
              <span id="modal-combined-total" style="font-size:clamp(1.05rem, 4.5vw, 1.3rem); font-weight:900; color:var(--text-main); font-family:var(--font-mono); letter-spacing:-0.5px;">${totalCombinedFormatted}</span>
              <span id="modal-dominant-badge" style="background:rgba(16,185,129,0.15); color:#10b981; border:1px solid #10b981; padding:2px 8px; border-radius:12px; font-weight:700; font-size:0.7rem;">${dominantBadge}</span>
            </div>
          </div>
        </div>

        <!-- Segmented Multi-Platform Distribution Share Bar -->
        <div style="margin-bottom:16px;">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; font-size:0.72rem; color:var(--text-muted); margin-bottom:6px; font-weight:600;">
            <span>Share</span>
            <span id="modal-share-pills">${sharePills.join(' • ')}</span>
          </div>

          <div id="modal-share-bar" style="height:6px; width:100%; background:rgba(255,255,255,0.06); border-radius:6px; display:flex; overflow:hidden; gap:2px;">
            ${shareBars.join('')}
          </div>
        </div>

        <!-- Verified Tracked Platforms Cards Grid -->
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:10px;">
          ${activePlatformCards.join('')}
        </div>
      </div>

      <!-- YouTube Section -->
      <div id="modal-youtube-widget" style="margin: 16px 0; background:rgba(255,255,255,0.02); border:1px solid rgba(255,255,255,0.08); border-radius:12px; padding:14px 18px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
          <div style="display:flex; align-items:center; gap:8px;">
            <span style="font-size:1.05rem;">🔴</span>
            <span style="color:var(--text-main); font-size:0.95rem; font-weight:700;">YouTube</span>
          </div>
          <span id="modal-yt-loading" style="font-size:0.78rem; color:var(--text-muted);"><div class="spinner inline-spinner"></div> Connecting YouTube...</span>
        </div>

        <div id="modal-yt-metrics" style="display:none; grid-template-columns:repeat(auto-fit, minmax(130px, 1fr)); gap:12px; margin-top:12px;">
          <div style="background:var(--bg-card); padding:10px 14px; border-radius:6px; border-left:3px solid #ff0000;">
            <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Music Videos</div>
            <div id="modal-yt-videos" style="font-size:1.15rem; font-weight:900; color:var(--text-main); font-family:var(--font-mono);">-</div>
          </div>

          <div style="background:var(--bg-card); padding:10px 14px; border-radius:6px; border-left:3px solid #f59e0b;">
            <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Video Views</div>
            <div id="modal-yt-views" style="font-size:1.15rem; font-weight:900; color:#f59e0b; font-family:var(--font-mono);">-</div>
          </div>

          <div style="background:var(--bg-card); padding:10px 14px; border-radius:6px; border-left:3px solid #38bdf8;">
            <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Subscribers</div>
            <div id="modal-yt-subs" style="font-size:1.15rem; font-weight:900; color:#38bdf8; font-family:var(--font-mono);">-</div>
          </div>

          <div style="background:var(--bg-card); padding:10px 14px; border-radius:6px; border-left:3px solid #10b981;">
            <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Avg Views / Video</div>
            <div id="modal-yt-avg" style="font-size:1.15rem; font-weight:900; color:#10b981; font-family:var(--font-mono);">-</div>
          </div>
        </div>
      </div>

      <!-- Studio Albums -->
      <div class="artist-albums-section" style="margin: 20px 0 24px; background: rgba(255,255,255,0.02); border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; padding: 18px 20px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px; border-bottom:1px solid rgba(255,255,255,0.06); padding-bottom:10px;">
          <div style="display:flex; align-items:center; gap:8px;">
            <span style="font-size:1.05rem;">💿</span>
            <span style="color:var(--text-main); font-size:1rem; font-weight:800; letter-spacing:0.2px;">Albums</span>
            <span style="background:rgba(16,185,129,0.12); color:#10b981; border:1px solid rgba(16,185,129,0.3); font-size:0.68rem; font-weight:700; padding:2px 8px; border-radius:12px;">${albums.length}</span>
          </div>
        </div>

        ${albums.length > 0 ? `
          <div class="artist-albums-grid" style="display:grid; grid-template-columns:repeat(auto-fit, minmax(280px, 1fr)); gap:12px; max-height:360px; overflow-y:auto; padding-right:4px;">
            ${albums.map(alb => `
              <div class="artist-album-card" onclick="openAlbumModal('${escapeHtml(alb.id || alb.title)}', '${escapeHtml(alb.title)}', '${escapeHtml(artistDisplayName)}', '${escapeHtml(alb.cover_url || '')}', ${alb.total_streams || 0}, '${escapeHtml(alb.release_year || '')}')" style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:10px; padding:12px 14px; display:flex; gap:12px; align-items:center; cursor:pointer; transition:all 0.2s;" onmouseover="this.style.borderColor='rgba(56,189,248,0.4)'; this.style.transform='translateY(-2px)'" onmouseout="this.style.borderColor='var(--border-color)'; this.style.transform='none'" title="Click to view ${escapeHtml(alb.title)} tracklist & streams">
                <img src="${alb.cover_url || '/static/placeholder.png'}" 
                     alt="${escapeHtml(alb.title)}" 
                     style="width:68px; height:68px; border-radius:8px; object-fit:cover; flex-shrink:0; box-shadow:0 4px 12px rgba(0,0,0,0.6);"
                     onerror="this.src='/static/placeholder.png'">
                <div style="flex:1; min-width:0;">
                  <div style="display:flex; align-items:center; justify-content:space-between; gap:4px;">
                    <span style="color:var(--text-main); font-weight:800; font-size:0.9rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;" title="${escapeHtml(alb.title)}">${escapeHtml(alb.title)}</span>
                    ${alb.release_year ? `<span style="font-size:0.72rem; color:var(--text-dim); font-weight:700;">${alb.release_year}</span>` : ''}
                  </div>
                  <div style="display:flex; align-items:baseline; gap:6px; margin:4px 0;">
                    <span style="color:var(--spotify-green); font-size:1.1rem; font-weight:900; font-family:var(--font-mono);">${alb.total_streams_compact}</span>
                    <span style="font-size:0.7rem; color:var(--text-muted); font-family:var(--font-mono);">(${alb.total_streams_formatted})</span>
                  </div>
                  <div style="font-size:0.68rem; color:#f59e0b; font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
                    ${escapeHtml(alb.badge)}
                  </div>
                  <div style="display:flex; gap:6px; margin-top:8px; flex-wrap:wrap;">
                    <button class="btn btn-secondary" onclick="event.stopPropagation(); openAlbumModal('${escapeHtml(alb.id || alb.title)}', '${escapeHtml(alb.title)}', '${escapeHtml(artistDisplayName)}', '${escapeHtml(alb.cover_url || '')}', ${alb.total_streams || 0}, '${escapeHtml(alb.release_year || '')}')" style="padding:4px 10px; font-size:0.7rem; font-weight:800; background:rgba(16,185,129,0.14); color:#10b981; border:1px solid rgba(16,185,129,0.35); border-radius:6px; cursor:pointer;" title="View ${escapeHtml(alb.title)} analytics & tracklist">
                      📊 Analytics
                    </button>
                    <button class="btn btn-secondary" onclick="event.stopPropagation(); compareAlbumWith('${escapeHtml(alb.title)}', '${escapeHtml(artistDisplayName)}')" style="padding:4px 10px; font-size:0.7rem; font-weight:800; background:rgba(56,189,248,0.12); color:#38bdf8; border:1px solid rgba(56,189,248,0.3); border-radius:6px; cursor:pointer;" title="Compare ${escapeHtml(alb.title)} head-to-head">
                      ⚔️ Compare
                    </button>
                    ${alb.spotify_url ? `<a href="${alb.spotify_url}" target="_blank" onclick="event.stopPropagation()" style="padding:4px 10px; font-size:0.7rem; font-weight:800; background:rgba(29,185,84,0.12); color:#1db954; border:1px solid rgba(29,185,84,0.3); border-radius:6px; text-decoration:none;" title="Open album in Spotify">Open ↗</a>` : ''}
                  </div>
                </div>
              </div>
            `).join('')}
          </div>
        ` : `
          <div class="feed-empty" style="padding:16px; text-align:center; color:var(--text-muted); font-size:0.82rem; background:rgba(255,255,255,0.02); border-radius:8px;">
            Studio albums tracked in track breakdown below.
          </div>
        `}
      </div>

      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; flex-wrap:wrap; gap:8px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <h4 style="font-size:0.88rem; text-transform:uppercase; color:var(--text-muted); font-weight:700; letter-spacing:0.5px; margin:0;">Top Tracks</h4>
          ${totalT > 0 ? `
          <div class="modal-track-filter-pills">
            <button type="button" class="mt-pill active" onclick="filterModalTracks('all', this)">All (${totalT})</button>
            <button type="button" class="mt-pill" onclick="filterModalTracks('lead', this)">Lead (${leadT})</button>
            <button type="button" class="mt-pill" onclick="filterModalTracks('solo', this)">Solo (${soloT})</button>
            <button type="button" class="mt-pill" onclick="filterModalTracks('feature', this)">Feature (${featT})</button>
          </div>
          ` : ''}
        </div>
        <div style="display:flex; gap:8px;">
          ${disco.spotify_url ? `<a href="${disco.spotify_url}" target="_blank" class="action-btn" style="padding:4px 12px; font-size:0.75rem;">Open in Spotify ↗</a>` : ''}
        </div>
      </div>



      <div class="table-responsive" style="max-height:360px; overflow-y:auto;">
        <table class="data-table">
          <thead>
            <tr>
              <th width="50">#</th>
              <th>Song Title</th>
              <th class="text-right">Total Streams</th>
              <th class="text-right">Daily Streams</th>
              <th width="80" class="text-center">Status</th>
              <th width="60" class="text-center">Play</th>
            </tr>
          </thead>
          <tbody id="modal-artist-tracks-tbody">
            ${(disco.songs && disco.songs.length) ? disco.songs.map(s => {
              const isLeadRow = s.role === 'Lead';
              const isSoloRow = s.is_solo !== undefined ? !!s.is_solo : (isLeadRow && !/\b(feat\.?|ft\.?|with)\b/i.test(s.title || ''));
              return `
              <tr data-role="${isLeadRow ? 'lead' : 'feature'}" data-solo="${isSoloRow ? '1' : '0'}">
                <td class="rank-cell">#${s.rank}</td>
                <td><strong style="color:var(--text-main);">${escapeHtml(s.title)}</strong></td>
                <td class="text-right streams-mono">${formatNum(s.total_streams)}</td>
                <td class="text-right streams-mono" style="color:var(--color-up);">${s.daily_streams ? '+' + formatNum(s.daily_streams) : '-'}</td>
                <td class="text-center">
                  ${s.total_streams >= 1_000_000_000 ? '<span class="spotify-card-100m-badge" style="background:#ef4444;">1B+</span>' : (s.total_streams >= 100_000_000 ? '<span class="spotify-card-100m-badge">100M+</span>' : '<span style="color:var(--text-dim); font-size:0.75rem;">-</span>')}
                </td>
                <td class="text-center">
                  ${s.spotify_url ? `<a href="${s.spotify_url}" target="_blank" class="action-btn" title="Open track">▶</a>` : ''}
                </td>
              </tr>
            `;}).join("") : `<tr><td colspan="6" class="loading-cell">No individual track breakdown available.</td></tr>`}
          </tbody>
        </table>
      </div>


    `;

    if (window.lucide) window.lucide.createIcons();
    const ytPromise = disco.youtube ? Promise.resolve(disco.youtube) : fetch(`/api/youtube/artist?artist=${encodeURIComponent(artistDisplayName)}`).then(r => r.ok ? r.json() : null);
    ytPromise.then(ytData => {
      if (!ytData) return;
      const loader = document.getElementById("modal-yt-loading");
      const metrics = document.getElementById("modal-yt-metrics");
      const vids = document.getElementById("modal-yt-videos");
      const views = document.getElementById("modal-yt-views");
      const subs = document.getElementById("modal-yt-subs");
      const avg = document.getElementById("modal-yt-avg");
      if (loader) {
        loader.innerHTML = `<a href="${ytData.youtube_url}" target="_blank" style="color:#ff4444; font-size:0.8rem; text-decoration:none; font-weight:700;">Open Channel (${ytData.handle || '@' + artistDisplayName}) ▶</a>`;
      }
      if (vids) vids.textContent = (ytData.video_count || 0).toLocaleString();
      if (views) views.textContent = formatNum(ytData.view_count || 0);
      if (subs) subs.textContent = formatNum(ytData.subscriber_count || 0);
      if (avg) avg.textContent = formatNum(ytData.avg_views_per_video || 0);
      if (metrics) metrics.style.display = 'grid';

      // Also enrich Multi-Platform YouTube card & recompute live platform shares
      const cardYtViews = document.getElementById("modal-platform-yt-views");
      const cardYtSubs = document.getElementById("modal-platform-yt-subs");
      const cardYtLink = document.getElementById("modal-platform-yt-link");
      if (cardYtViews && ytData.view_count) cardYtViews.textContent = formatNum(ytData.view_count);
      if (cardYtSubs && ytData.subscriber_count) cardYtSubs.textContent = `${formatNum(ytData.subscriber_count)} Subs`;
      if (cardYtLink && ytData.youtube_url) cardYtLink.href = ytData.youtube_url;

      const asyncYtViews = Number(ytData.view_count || 0);
      if (asyncYtViews > 0) {
        const comb = (totalStreams || 0) + asyncYtViews + bmStreams + amPlays;
        if (comb > 0) {
          const newSp = Math.round(((totalStreams || 0) / comb) * 100);
          const newYt = Math.round((asyncYtViews / comb) * 100);
          const newBm = Math.round((bmStreams / comb) * 100);
          const newAm = Math.round((amPlays / comb) * 100);
          const combEl = document.getElementById("modal-combined-total");
          const domEl = document.getElementById("modal-dominant-badge");
          const spEl = document.getElementById("modal-platform-sp-share");
          const ytEl = document.getElementById("modal-platform-yt-share");
          const pillsEl = document.getElementById("modal-share-pills");
          const barEl = document.getElementById("modal-share-bar");
          if (combEl) combEl.textContent = formatNum(comb);
          if (spEl) spEl.textContent = `${newSp}%`;
          if (ytEl) ytEl.textContent = `${newYt}%`;
          if (domEl) {
            if (newYt > newSp && newYt >= 55) domEl.textContent = "YouTube Dominant 🔴";
            else if (newSp >= 65) domEl.textContent = "Spotify Dominant 🟢";
            else domEl.textContent = "Multi-Platform Balanced 🌐";
          }
          if (pillsEl && barEl) {
            const pArr = [], bArr = [];
            if (newSp > 0) { pArr.push(`🟢 Spotify ${newSp}%`); bArr.push(`<div style="width:${newSp}%; background:#1db954;"></div>`); }
            if (newYt > 0) { pArr.push(`🔴 YouTube ${newYt}%`); bArr.push(`<div style="width:${newYt}%; background:#ef4444;"></div>`); }
            if (newBm > 0) { pArr.push(`🟠 Boomplay ${newBm}%`); bArr.push(`<div style="width:${newBm}%; background:#f97316;"></div>`); }
            if (newAm > 0) { pArr.push(`🟡 Audiomack ${newAm}%`); bArr.push(`<div style="width:${newAm}%; background:#eab308;"></div>`); }
            pillsEl.innerHTML = pArr.join(" • ");
            barEl.innerHTML = bArr.join("");
          }
        }
      }
    }).catch(() => {
      const loader = document.getElementById("modal-yt-loading");
      if (loader) loader.textContent = "YouTube data unavailable";
    });
}

function inspectArtist(id) {
  openArtistModal(id);
}

function filterModalTracks(mode, btn) {
  const tbody = document.getElementById("modal-artist-tracks-tbody");
  if (!tbody) return;
  if (btn && btn.parentElement) {
    btn.parentElement.querySelectorAll(".mt-pill").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
  }
  tbody.querySelectorAll("tr[data-role]").forEach(tr => {
    const role = tr.getAttribute("data-role");
    const isSolo = tr.getAttribute("data-solo") === "1";
    const show = mode === "all" || (mode === "lead" && role === "lead") || (mode === "feature" && role === "feature") || (mode === "solo" && isSolo);
    tr.style.display = show ? "" : "none";
  });
}

function inspectTrack(id) {
  openTrackModal(id);
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

// ==========================================
// Milestone Radar, Song Matchup & SEO Hub
// ==========================================
let radarDataCache = null;
let fastestDataCache = null;
let seoDataCache = null;

async function loadRadarView() {
  setupRadarListeners();
  
  // 1. Fetch Radar (Approaching 1B & 100M)
  try {
    const res = await fetch("/api/milestones/radar");
    radarDataCache = await res.json();
    const count1bEl = document.getElementById("radar-count-1b");
    const count100mEl = document.getElementById("radar-count-100m");
    if (count1bEl && radarDataCache.summary) count1bEl.textContent = radarDataCache.summary.approaching_1b_count;
    if (count100mEl && radarDataCache.summary) count100mEl.textContent = radarDataCache.summary.approaching_100m_count;
    renderRadar1B(radarDataCache.approaching_1b);
    renderRadar100M(radarDataCache.approaching_100m);
  } catch (e) {
    const el = document.getElementById("tbody-radar-1b");
    if (el) el.innerHTML = `<tr><td colspan="8" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }

  // 2. Fetch Fastest to 1B
  try {
    const res = await fetch("/api/milestones/fastest");
    fastestDataCache = await res.json();
    renderFastestCards(fastestDataCache);
  } catch (e) {
    console.error("Fastest error:", e);
  }

  // 3. Fetch SEO Demand & FAQs
  try {
    const res = await fetch("/api/seo/growth");
    seoDataCache = await res.json();
    renderSeoDemandTable(seoDataCache.keywords_demand);
    renderFaqAccordion(seoDataCache.streaming_faqs);
  } catch (e) {
    console.error("SEO error:", e);
  }

  // 4. Run default song comparison
  runSongCompare("Calm Down", "Water");
}

function renderRadar1B(tracks) {
  const tbody = document.getElementById("tbody-radar-1b");
  if (!tbody) return;
  if (!tracks || !tracks.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="text-center text-dim" style="padding:20px;">No songs currently approaching 1B.</td></tr>`;
    return;
  }

  tbody.innerHTML = tracks.map(t => {
    const daysBadge = t.days_remaining <= 60 
      ? `<span class="badge-live" style="background:#ef4444; color:#fff; font-weight:800; padding:3px 8px; border-radius:12px;">🔥 ~${t.days_remaining} DAYS</span>`
      : t.days_remaining <= 180
      ? `<span style="background:rgba(245,158,11,0.2); color:#f59e0b; font-weight:700; padding:3px 8px; border-radius:12px;">⚡ ~${t.days_remaining} days</span>`
      : `<span style="color:var(--text-muted); font-size:0.85rem;">~${t.days_remaining.toLocaleString()} days</span>`;

    return `
      <tr>
        <td>
          <div style="display:flex; align-items:center; gap:8px;">
            <strong style="color:var(--text-main); font-size:0.92rem;">${escapeHtml(t.title)}</strong>
            ${t.is_african ? '<span style="background:rgba(245,158,11,0.2); color:#f59e0b; font-size:0.7rem; font-weight:700; padding:1px 6px; border-radius:10px;">AFRICAN</span>' : ''}
          </div>


        </td>
        <td><span style="color:var(--color-spotify); font-weight:600;">${escapeHtml(t.artist)}</span></td>
        <td style="text-align:right;" class="streams-mono">${formatNum(t.total_streams)}</td>
        <td style="text-align:right; color:#f59e0b;" class="streams-mono">${formatCompact(t.gap)} (${formatNum(t.gap)})</td>
        <td style="text-align:right; color:var(--color-up);" class="streams-mono">+${formatNum(t.daily_streams)}/day</td>
        <td style="text-align:center;">
          <div style="background:rgba(255,255,255,0.08); border-radius:10px; height:8px; width:100%; overflow:hidden; margin-bottom:4px;">
            <div style="background:linear-gradient(90deg, #ef4444, #1db954); width:${t.progress_pct}%; height:100%;"></div>
          </div>


          <span style="font-size:0.75rem; color:var(--text-muted); font-weight:700;">${t.progress_pct}%</span>
        </td>
        <td style="text-align:center;">${daysBadge}</td>
        <td style="text-align:center;"><span class="tag-pill" style="background:rgba(255,255,255,0.06); color:var(--text-main);">${t.projected_date}</span></td>
      </tr>
    `;
  }).join("");
}

function renderRadar100M(tracks) {
  const tbody = document.getElementById("tbody-radar-100m");
  if (!tbody) return;
  if (!tracks || !tracks.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="text-center text-dim" style="padding:20px;">No songs currently approaching 100M.</td></tr>`;
    return;
  }

  tbody.innerHTML = tracks.map(t => {
    const daysBadge = t.days_remaining <= 30
      ? `<span class="badge-live" style="background:#10b981; color:#fff; font-weight:800; padding:3px 8px; border-radius:12px;">🚀 ~${t.days_remaining} DAYS</span>`
      : `<span style="background:rgba(245,158,11,0.2); color:#f59e0b; font-weight:700; padding:3px 8px; border-radius:12px;">~${t.days_remaining} days</span>`;

    return `
      <tr>
        <td>
          <div style="display:flex; align-items:center; gap:8px;">
            <strong style="color:var(--text-main); font-size:0.92rem;">${escapeHtml(t.title)}</strong>
            ${t.is_african ? '<span style="background:rgba(245,158,11,0.2); color:#f59e0b; font-size:0.7rem; font-weight:700; padding:1px 6px; border-radius:10px;">AFRICAN</span>' : ''}
          </div>


        </td>
        <td><span style="color:var(--color-spotify); font-weight:600;">${escapeHtml(t.artist)}</span></td>
        <td style="text-align:right;" class="streams-mono">${formatNum(t.total_streams)}</td>
        <td style="text-align:right; color:#f59e0b;" class="streams-mono">${formatCompact(t.gap)} (${formatNum(t.gap)})</td>
        <td style="text-align:right; color:var(--color-up);" class="streams-mono">+${formatNum(t.daily_streams)}/day</td>
        <td style="text-align:center;">
          <div style="background:rgba(255,255,255,0.08); border-radius:10px; height:8px; width:100%; overflow:hidden; margin-bottom:4px;">
            <div style="background:linear-gradient(90deg, #f59e0b, #10b981); width:${t.progress_pct}%; height:100%;"></div>
          </div>


          <span style="font-size:0.75rem; color:var(--text-muted); font-weight:700;">${t.progress_pct}%</span>
        </td>
        <td style="text-align:center;">${daysBadge}</td>
        <td style="text-align:center;"><span class="tag-pill" style="background:rgba(255,255,255,0.06); color:var(--text-main);">${t.projected_date}</span></td>
      </tr>
    `;
  }).join("");
}

function renderFastestCards(list) {
  const container = document.getElementById("fastest-cards-grid");
  if (!container || !list || !list.length) return;

  container.innerHTML = list.map(item => `
    <div style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:var(--radius-lg); padding:20px; display:flex; flex-direction:column; justify-content:space-between; position:relative; overflow:hidden;">
      <div style="position:absolute; top:12px; right:12px; background:rgba(245,158,11,0.15); color:#f59e0b; font-weight:800; font-size:0.75rem; padding:3px 10px; border-radius:20px; border:1px solid rgba(245,158,11,0.3);">
        ${item.badge}
      </div>


      <div>
        <div style="display:flex; align-items:center; gap:14px; margin-bottom:14px;">
          <img src="${item.cover}" alt="${escapeHtml(item.title)}" style="width:68px; height:68px; border-radius:var(--radius-md); object-fit:cover; box-shadow:0 6px 14px rgba(0,0,0,0.4);" onerror="this.src='/static/placeholder.png'">
          <div>
            <div style="font-size:1.1rem; font-weight:800; color:var(--text-main);">#${item.rank} ${escapeHtml(item.title)}</div>
            <div style="color:var(--color-spotify); font-weight:600; font-size:0.9rem;">${escapeHtml(item.artist)}</div>
          </div>


        </div>


        <p style="font-size:0.85rem; color:var(--text-muted); line-height:1.4; margin-bottom:14px;">
          ${item.record}
        </p>
      </div>


      <div style="border-top:1px solid var(--border-color); padding-top:12px; display:flex; justify-content:space-between; align-items:center;">
        <div>
          <span style="font-size:0.72rem; color:var(--text-dim); text-transform:uppercase;">Time to 1 Billion:</span>
          <div style="font-size:1.35rem; font-weight:800; color:#f59e0b;">${item.days} DAYS</div>
        </div>


        <div style="text-align:right;">
          <span style="font-size:0.72rem; color:var(--text-dim); text-transform:uppercase;">Milestone Date:</span>
          <div style="font-size:0.85rem; color:var(--text-main); font-weight:600;">${item.milestone_date}</div>
        </div>


      </div>


    </div>
  `).join("");
}

function renderSeoDemandTable(keywords) {
  const tbody = document.getElementById("tbody-seo-demand");
  if (!tbody || !keywords || !keywords.length) return;

  tbody.innerHTML = keywords.map(k => `
    <tr>
      <td><span class="tag-pill" style="background:rgba(168,85,247,0.15); color:#c084fc;">${escapeHtml(k.category)}</span></td>
      <td><strong style="color:var(--text-main); font-size:0.92rem;">${escapeHtml(k.query)}</strong></td>
      <td style="text-align:right; font-weight:800; color:var(--color-up); font-size:0.98rem;" class="streams-mono">${k.monthly_searches.toLocaleString()}/mo</td>
      <td style="text-align:center;"><span style="color:#10b981; font-weight:700; font-size:0.8rem;">${k.competition}</span></td>
      <td style="text-align:right; color:#38bdf8; font-weight:700;" class="streams-mono">${k.cpc}</td>
      <td><span style="color:var(--text-muted); font-size:0.85rem;">${escapeHtml(k.intent)}</span></td>
    </tr>
  `).join("");
}

function renderFaqAccordion(faqs) {
  const container = document.getElementById("faq-accordion-container");
  if (!container || !faqs || !faqs.length) return;

  container.innerHTML = faqs.map((f, i) => `
    <div style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:var(--radius-md); overflow:hidden;">
      <div style="padding:16px 20px; cursor:pointer; display:flex; justify-content:space-between; align-items:center; font-weight:700; font-size:0.98rem; color:var(--text-main);" onclick="const b = this.nextElementSibling; b.style.display = b.style.display === 'none' ? 'block' : 'none';">
        <span>❓ ${escapeHtml(f.question)}</span>
        <span style="color:var(--text-muted); font-size:1.1rem;">▾</span>
      </div>


      <div style="padding:0 20px 18px; color:var(--text-muted); font-size:0.9rem; line-height:1.6; display:${i === 0 ? 'block' : 'none'}; border-top:1px solid rgba(255,255,255,0.04); padding-top:14px;">
        ${escapeHtml(f.answer)}
      </div>


    </div>
  `).join("");
}

async function runSongCompare(s1, s2) {
  const resContainer = document.getElementById("song-compare-result");
  if (!resContainer) return;
  resContainer.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Comparing "${escapeHtml(s1)}" vs "${escapeHtml(s2)}"...</div>`;

  try {
    const res = await fetch(`/api/compare/songs?song1=${encodeURIComponent(s1)}&song2=${encodeURIComponent(s2)}`);
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Comparison failed");
    }
    const data = await res.json();
    const song1 = data.song1;
    const song2 = data.song2;
    const a = data.analysis;

    const isS1Leader = song1.total_streams >= song2.total_streams;

    resContainer.innerHTML = `
      <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(280px, 1fr)); gap:20px; margin-bottom:20px;">
        <!-- Song 1 Card -->
        <div style="background:var(--bg-card-alt); border:2px solid ${isS1Leader ? '#1db954' : 'var(--border-color)'}; border-radius:var(--radius-lg); padding:20px; position:relative;">
          ${isS1Leader ? '<span style="position:absolute; top:12px; right:12px; background:#1db954; color:#000; font-size:0.72rem; font-weight:800; padding:2px 8px; border-radius:10px;">👑 STREAM LEADER</span>' : ''}
          <div style="font-size:1.2rem; font-weight:800; color:var(--text-main);">${escapeHtml(song1.title)}</div>
          <div style="color:var(--color-spotify); font-weight:600; font-size:0.95rem; margin-top:2px;">${escapeHtml(song1.artist_name)}</div>
          <div style="margin-top:16px;">
            <div style="font-size:0.75rem; color:var(--text-dim); text-transform:uppercase;">Total Spotify Streams:</div>
            <div style="font-size:1.4rem; font-weight:800; color:var(--text-main);" class="streams-mono">${formatNum(song1.total_streams)}</div>
          </div>


          <div style="display:flex; justify-content:space-between; margin-top:12px; border-top:1px solid var(--border-color); padding-top:12px;">
            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Daily Velocity:</div>
              <div style="color:var(--color-up); font-weight:700;" class="streams-mono">+${formatNum(song1.daily_streams)}/day</div>
            </div>


            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Lifetime Payout:</div>
              <div style="color:#10b981; font-weight:700;" class="streams-mono">$${song1.payout_usd.toLocaleString()}</div>
            </div>


          </div>


        </div>



        <!-- Song 2 Card -->
        <div style="background:var(--bg-card-alt); border:2px solid ${!isS1Leader ? '#1db954' : 'var(--border-color)'}; border-radius:var(--radius-lg); padding:20px; position:relative;">
          ${!isS1Leader ? '<span style="position:absolute; top:12px; right:12px; background:#1db954; color:#000; font-size:0.72rem; font-weight:800; padding:2px 8px; border-radius:10px;">👑 STREAM LEADER</span>' : ''}
          <div style="font-size:1.2rem; font-weight:800; color:var(--text-main);">${escapeHtml(song2.title)}</div>
          <div style="color:var(--color-spotify); font-weight:600; font-size:0.95rem; margin-top:2px;">${escapeHtml(song2.artist_name)}</div>
          <div style="margin-top:16px;">
            <div style="font-size:0.75rem; color:var(--text-dim); text-transform:uppercase;">Total Spotify Streams:</div>
            <div style="font-size:1.4rem; font-weight:800; color:var(--text-main);" class="streams-mono">${formatNum(song2.total_streams)}</div>
          </div>


          <div style="display:flex; justify-content:space-between; margin-top:12px; border-top:1px solid var(--border-color); padding-top:12px;">
            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Daily Velocity:</div>
              <div style="color:var(--color-up); font-weight:700;" class="streams-mono">+${formatNum(song2.daily_streams)}/day</div>
            </div>


            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Lifetime Payout:</div>
              <div style="color:#10b981; font-weight:700;" class="streams-mono">$${song2.payout_usd.toLocaleString()}</div>
            </div>


          </div>


        </div>


      </div>



      <!-- Analysis Box -->
      <div style="background:linear-gradient(135deg, rgba(168,85,247,0.12), rgba(239,68,68,0.08)); border:1px solid rgba(168,85,247,0.3); border-radius:var(--radius-md); padding:16px 20px;">
        <div style="font-weight:700; color:var(--text-main); font-size:0.95rem;">⚡ Matchup Verdict & Forecast:</div>
        <div style="color:var(--text-main); font-size:0.9rem; margin-top:6px; line-height:1.5;">
          <strong>${escapeHtml(a.leader_title)}</strong> currently leads by <strong style="color:#f59e0b;">${formatNum(a.gap_streams)} streams</strong>. 
          Daily velocity advantage is <strong style="color:var(--color-up);">+${formatNum(a.daily_velocity_diff)} streams/day</strong> in favor of <em>${escapeHtml(a.faster_song)}</em>.
        </div>


        <div style="margin-top:8px; font-weight:700; color:#c084fc; font-size:0.92rem;">
          🔮 Forecast: ${escapeHtml(a.overtake_forecast)}
        </div>

        <div style="margin-top:14px; padding-top:12px; border-top:1px solid rgba(255,255,255,0.1); display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px;">
          <div style="font-size:0.75rem; color:var(--text-dim); font-weight:600;">MAMA.STREAM • Verified Playcount Comparison</div>
          <button class="btn btn-secondary share-matchup-btn" onclick="shareSongMatchup('${escapeHtml(s1)}', '${escapeHtml(s2)}')" title="Share this song matchup on social media">
            <i data-lucide="share-2"></i>
            <span>Share Song Matchup</span>
          </button>
        </div>


      </div>


    `;
  } catch (e) {
    resContainer.innerHTML = `<div class="loading-cell text-red-500">Failed to compare songs: ${e.message}</div>`;
  }
}

let radarListenersSetup = false;
function setupRadarListeners() {
  if (radarListenersSetup) return;
  radarListenersSetup = true;

  // Subtab switching
  document.querySelectorAll(".radar-subnav-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".radar-subnav-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      const targetSub = btn.getAttribute("data-subtab");

      document.querySelectorAll(".radar-panel").forEach(p => p.style.display = "none");
      const targetPanel = document.getElementById(`subtab-${targetSub}`);
      if (targetPanel) targetPanel.style.display = "block";
    });
  });

  // Song compare button
  const btnCompare = document.getElementById("btn-run-song-compare");
  if (btnCompare) {
    btnCompare.addEventListener("click", () => {
      const s1 = document.getElementById("song-input-1").value.trim();
      const s2 = document.getElementById("song-input-2").value.trim();
      if (s1 && s2) {
        runSongCompare(s1, s2);
      }
    });
  }

  // Preset buttons
  document.querySelectorAll(".song-preset-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const s1 = btn.getAttribute("data-s1");
      const s2 = btn.getAttribute("data-s2");
      document.getElementById("song-input-1").value = s1;
      document.getElementById("song-input-2").value = s2;
      runSongCompare(s1, s2);
    });
  });
}

// All-in-One Compare Hub Helpers (Songs & Albums)
async function runSongCompareHub(s1, s2) {
  const resContainer = document.getElementById("hub-song-compare-result");
  if (!resContainer) return;
  resContainer.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Comparing "${escapeHtml(s1)}" vs "${escapeHtml(s2)}"...</div>`;

  try {
    const res = await fetch(`/api/compare/songs?song1=${encodeURIComponent(s1)}&song2=${encodeURIComponent(s2)}`);
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Comparison failed");
    }
    const data = await res.json();
    const song1 = data.song1;
    const song2 = data.song2;
    const a = data.analysis;

    const isS1Leader = song1.total_streams >= song2.total_streams;

    resContainer.innerHTML = `
      <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(280px, 1fr)); gap:20px; margin-bottom:20px;">
        <!-- Song 1 Card -->
        <div style="background:var(--bg-card-alt); border:2px solid ${isS1Leader ? '#1db954' : 'var(--border-color)'}; border-radius:var(--radius-lg); padding:20px; position:relative;">
          ${isS1Leader ? '<span style="position:absolute; top:12px; right:12px; background:#1db954; color:#000; font-size:0.72rem; font-weight:800; padding:2px 8px; border-radius:10px;">👑 STREAM LEADER</span>' : ''}
          <div style="font-size:1.2rem; font-weight:800; color:var(--text-main);">${escapeHtml(song1.title)}</div>
          <div style="color:var(--color-spotify); font-weight:600; font-size:0.95rem; margin-top:2px;">${escapeHtml(song1.artist_name)}</div>
          <div style="margin-top:16px;">
            <div style="font-size:0.75rem; color:var(--text-dim); text-transform:uppercase;">Total Spotify Streams:</div>
            <div style="font-size:1.4rem; font-weight:800; color:var(--text-main);" class="streams-mono">${formatNum(song1.total_streams)}</div>
          </div>


          <div style="display:flex; justify-content:space-between; margin-top:12px; border-top:1px solid var(--border-color); padding-top:12px;">
            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Daily Velocity:</div>
              <div style="color:var(--color-up); font-weight:700;" class="streams-mono">+${formatNum(song1.daily_streams)}/day</div>
            </div>


            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Lifetime Payout:</div>
              <div style="color:#10b981; font-weight:700;" class="streams-mono">$${song1.payout_usd.toLocaleString()}</div>
            </div>


          </div>


        </div>



        <!-- Song 2 Card -->
        <div style="background:var(--bg-card-alt); border:2px solid ${!isS1Leader ? '#1db954' : 'var(--border-color)'}; border-radius:var(--radius-lg); padding:20px; position:relative;">
          ${!isS1Leader ? '<span style="position:absolute; top:12px; right:12px; background:#1db954; color:#000; font-size:0.72rem; font-weight:800; padding:2px 8px; border-radius:10px;">👑 STREAM LEADER</span>' : ''}
          <div style="font-size:1.2rem; font-weight:800; color:var(--text-main);">${escapeHtml(song2.title)}</div>
          <div style="color:var(--color-spotify); font-weight:600; font-size:0.95rem; margin-top:2px;">${escapeHtml(song2.artist_name)}</div>
          <div style="margin-top:16px;">
            <div style="font-size:0.75rem; color:var(--text-dim); text-transform:uppercase;">Total Spotify Streams:</div>
            <div style="font-size:1.4rem; font-weight:800; color:var(--text-main);" class="streams-mono">${formatNum(song2.total_streams)}</div>
          </div>


          <div style="display:flex; justify-content:space-between; margin-top:12px; border-top:1px solid var(--border-color); padding-top:12px;">
            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Daily Velocity:</div>
              <div style="color:var(--color-up); font-weight:700;" class="streams-mono">+${formatNum(song2.daily_streams)}/day</div>
            </div>


            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Lifetime Payout:</div>
              <div style="color:#10b981; font-weight:700;" class="streams-mono">$${song2.payout_usd.toLocaleString()}</div>
            </div>


          </div>


        </div>


      </div>



      <!-- Analysis Box -->
      <div style="background:linear-gradient(135deg, rgba(168,85,247,0.12), rgba(239,68,68,0.08)); border:1px solid rgba(168,85,247,0.3); border-radius:var(--radius-md); padding:16px 20px;">
        <div style="font-weight:700; color:var(--text-main); font-size:0.95rem;">⚡ Matchup Verdict & Forecast:</div>
        <div style="color:var(--text-main); font-size:0.9rem; margin-top:6px; line-height:1.5;">
          <strong>${escapeHtml(a.leader_title)}</strong> currently leads by <strong style="color:#f59e0b;">${formatNum(a.gap_streams)} streams</strong>. 
          Daily velocity advantage is <strong style="color:var(--color-up);">+${formatNum(a.daily_velocity_diff)} streams/day</strong> in favor of <em>${escapeHtml(a.faster_song)}</em>.
        </div>


        <div style="margin-top:8px; font-weight:700; color:#c084fc; font-size:0.92rem;">
          🔮 Forecast: ${escapeHtml(a.overtake_forecast)}
        </div>

        <div style="margin-top:14px; padding-top:12px; border-top:1px solid rgba(255,255,255,0.1); display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px;">
          <div style="font-size:0.75rem; color:var(--text-dim); font-weight:600;">MAMA.STREAM • Verified Playcount Comparison</div>
          <button class="btn btn-secondary share-matchup-btn" onclick="shareSongMatchup('${escapeHtml(s1)}', '${escapeHtml(s2)}')" title="Share this song matchup on social media">
            <i data-lucide="share-2"></i>
            <span>Share Song Matchup</span>
          </button>
        </div>


      </div>


    `;
  } catch (e) {
    resContainer.innerHTML = `<div class="loading-cell text-red-500">Failed to compare songs: ${e.message}</div>`;
  }
}

async function runAlbumCompare(alb1, alb2) {
  const container = document.getElementById("hub-album-compare-result");
  if (!container) return;
  container.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Comparing "${escapeHtml(alb1)}" vs "${escapeHtml(alb2)}"...</div>`;

  try {
    const res = await fetch(`/api/compare/albums?album1=${encodeURIComponent(alb1)}&album2=${encodeURIComponent(alb2)}`);
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Album comparison failed");
    }
    const data = await res.json();
    const a1 = data.album1;
    const a2 = data.album2;
    const a = data.analysis;

    const isA1Leader = a1.total_streams >= a2.total_streams;

    container.innerHTML = `
      <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(300px, 1fr)); gap:20px; margin-bottom:20px;">
        <!-- Album 1 Card -->
        <div style="background:var(--bg-card-alt); border:2px solid ${isA1Leader ? '#ec4899' : 'var(--border-color)'}; border-radius:var(--radius-lg); padding:20px; position:relative;">
          ${isA1Leader ? '<span style="position:absolute; top:12px; right:12px; background:#ec4899; color:#fff; font-size:0.72rem; font-weight:800; padding:2px 8px; border-radius:10px;">👑 STREAM LEADER</span>' : ''}
          <div style="display:flex; gap:14px; align-items:center;">
            <img src="${a1.cover_url || ''}" alt="${escapeHtml(a1.title)}" style="width:64px; height:64px; border-radius:8px; object-fit:cover;" onerror="this.src='/static/placeholder.png'">
            <div>
              <div style="font-size:1.2rem; font-weight:800; color:var(--text-main);">${escapeHtml(a1.title)}</div>
              <div style="color:var(--color-spotify); font-weight:600; font-size:0.95rem;">${a1.flag} ${escapeHtml(a1.artist)} (${a1.release_year})</div>
            </div>


          </div>


          <div style="margin-top:16px;">
            <div style="font-size:0.75rem; color:var(--text-dim); text-transform:uppercase;">Total Album Streams:</div>
            <div style="font-size:1.45rem; font-weight:800; color:var(--text-main);" class="streams-mono">${formatNum(a1.total_streams)}</div>
          </div>


          <div style="display:flex; justify-content:space-between; margin-top:12px; border-top:1px solid var(--border-color); padding-top:12px;">
            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Avg / Track:</div>
              <div style="color:var(--color-new); font-weight:700;" class="streams-mono">${formatCompact(a1.avg_streams_per_track)}</div>
            </div>


            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Tracks:</div>
              <div style="color:var(--text-main); font-weight:700;">${a1.track_count} songs</div>
            </div>


            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Lifetime Payout:</div>
              <div style="color:#10b981; font-weight:700;" class="streams-mono">$${a1.payout_usd.toLocaleString()}</div>
            </div>


          </div>


        </div>



        <!-- Album 2 Card -->
        <div style="background:var(--bg-card-alt); border:2px solid ${!isA1Leader ? '#ec4899' : 'var(--border-color)'}; border-radius:var(--radius-lg); padding:20px; position:relative;">
          ${!isA1Leader ? '<span style="position:absolute; top:12px; right:12px; background:#ec4899; color:#fff; font-size:0.72rem; font-weight:800; padding:2px 8px; border-radius:10px;">👑 STREAM LEADER</span>' : ''}
          <div style="display:flex; gap:14px; align-items:center;">
            <img src="${a2.cover_url || ''}" alt="${escapeHtml(a2.title)}" style="width:64px; height:64px; border-radius:8px; object-fit:cover;" onerror="this.src='/static/placeholder.png'">
            <div>
              <div style="font-size:1.2rem; font-weight:800; color:var(--text-main);">${escapeHtml(a2.title)}</div>
              <div style="color:var(--color-spotify); font-weight:600; font-size:0.95rem;">${a2.flag} ${escapeHtml(a2.artist)} (${a2.release_year})</div>
            </div>


          </div>


          <div style="margin-top:16px;">
            <div style="font-size:0.75rem; color:var(--text-dim); text-transform:uppercase;">Total Album Streams:</div>
            <div style="font-size:1.45rem; font-weight:800; color:var(--text-main);" class="streams-mono">${formatNum(a2.total_streams)}</div>
          </div>


          <div style="display:flex; justify-content:space-between; margin-top:12px; border-top:1px solid var(--border-color); padding-top:12px;">
            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Avg / Track:</div>
              <div style="color:var(--color-new); font-weight:700;" class="streams-mono">${formatCompact(a2.avg_streams_per_track)}</div>
            </div>


            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Tracks:</div>
              <div style="color:var(--text-main); font-weight:700;">${a2.track_count} songs</div>
            </div>


            <div>
              <div style="font-size:0.72rem; color:var(--text-dim);">Lifetime Payout:</div>
              <div style="color:#10b981; font-weight:700;" class="streams-mono">$${a2.payout_usd.toLocaleString()}</div>
            </div>


          </div>


        </div>


      </div>



      <!-- Analysis Box -->
      <div style="background:linear-gradient(135deg, rgba(236,72,153,0.12), rgba(168,85,247,0.08)); border:1px solid rgba(236,72,153,0.3); border-radius:var(--radius-md); padding:16px 20px;">
        <div style="font-weight:700; color:var(--text-main); font-size:0.95rem;">💿 Album Matchup Verdict:</div>
        <div style="color:var(--text-main); font-size:0.9rem; margin-top:6px; line-height:1.5;">
          <strong>${escapeHtml(a.leader_title)}</strong> by <strong>${escapeHtml(a.leader_artist)}</strong> leads by <strong style="color:#f59e0b;">${a.gap_streams_formatted} streams</strong>. 
          Average per-track stream difference is <strong style="color:var(--color-new);">${a.avg_per_track_diff.toLocaleString()} streams/track</strong>.
        </div>

        <div style="margin-top:14px; padding-top:12px; border-top:1px solid rgba(255,255,255,0.1); display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px;">
          <div style="font-size:0.75rem; color:var(--text-dim); font-weight:600;">MAMA.STREAM • Verified Album Stream Comparison</div>
          <button class="btn btn-secondary share-matchup-btn" onclick="shareAlbumMatchup('${escapeHtml(alb1)}', '${escapeHtml(alb2)}')" title="Share this album matchup on social media">
            <i data-lucide="share-2"></i>
            <span>Share Album Matchup</span>
          </button>
        </div>


      </div>


    `;
  } catch (e) {
    container.innerHTML = `<div class="loading-cell text-red-500">Failed to compare albums: ${e.message}</div>`;
  }
}

async function loadCrossPlatformLeaderboard() {
  const tbody = document.getElementById("cross-platform-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="7" class="loading-cell"><div class="spinner"></div> Calculating unified cross-platform totals...</td></tr>`;

  try {
    const res = await fetch("/api/african/cross-platform");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const list = await res.json();

    tbody.innerHTML = list.map(a => `
      <tr>
        <td class="rank-cell ${a.overall_rank <= 3 ? 'rank-top' : ''}">#${a.overall_rank}</td>
        <td>
          <strong style="color:var(--text-main); font-size:0.95rem; cursor:pointer; text-decoration:underline; text-decoration-color:rgba(255,255,255,0.2);" onclick="openArtistModal('${escapeHtml(a.name)}')">${a.flag} ${escapeHtml(a.name)}</strong>
          <span style="color:var(--text-dim); font-size:0.75rem; margin-left:4px;">(${escapeHtml(a.country)})</span>
        </td>
        <td class="text-right streams-mono" style="font-weight:900; color:#38bdf8; font-size:1.05rem;">
          ${formatCompact(a.total_combined_streams)}
          <div style="font-size:0.75rem; color:var(--text-dim);">${formatNum(a.total_combined_streams)}</div>
        </td>
        <td class="text-right streams-mono" style="color:var(--color-spotify); font-weight:700;">
          ${formatCompact(a.spotify_streams)}
          <span style="font-size:0.72rem; color:var(--text-dim);">(${a.platform_shares.spotify_pct}%)</span>
        </td>
        <td class="text-right streams-mono" style="color:#f59e0b; font-weight:700;">
          ${formatCompact(a.audiomack_plays)}
          <span style="font-size:0.72rem; color:var(--text-dim);">(${a.platform_shares.audiomack_pct}%)</span>
        </td>
        <td class="text-right streams-mono" style="color:#c084fc; font-weight:700;">
          ${formatCompact(a.boomplay_milestone)}
          <span style="font-size:0.72rem; color:var(--text-dim);">(${a.platform_shares.boomplay_pct}%)</span>
        </td>
        <td class="text-center">
          <span class="tag-pill" style="background:rgba(255,255,255,0.06); font-size:0.75rem; font-weight:700;">
            ${a.dominant_platform}
          </span>
        </td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }
}

async function loadAudiomackCharts() {
  const tbody = document.getElementById("audiomack-charts-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="5" class="loading-cell"><div class="spinner"></div> Scraping live Audiomack chart...</td></tr>`;

  try {
    const res = await fetch("/api/audiomack/charts?limit=10");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const list = await res.json();

    tbody.innerHTML = list.map(s => `
      <tr>
        <td class="rank-cell ${s.rank <= 3 ? 'rank-top' : ''}">#${s.rank}</td>
        <td>
          <div style="display:flex; align-items:center; gap:10px;">
            <img src="${s.image}" alt="${escapeHtml(s.title)}" style="width:38px; height:38px; border-radius:6px; object-fit:cover;" onerror="this.src='/static/placeholder.png'">
            <strong style="color:var(--text-main); font-size:0.92rem;">${escapeHtml(s.title)}</strong>
          </div>


        </td>
        <td style="color:#f59e0b; font-weight:700;">${escapeHtml(s.artist)}</td>
        <td style="color:var(--text-muted); font-size:0.85rem;">${escapeHtml(s.uploader || '-')}</td>
        <td class="text-center">
          <a href="${s.url}" target="_blank" class="action-btn" title="Open Audiomack">▶ Play</a>
        </td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="5" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }
}

document.getElementById("btn-refresh-cross-platform")?.addEventListener("click", () => {
  loadCrossPlatformLeaderboard();
  loadAudiomackCharts();
});

// ==========================================
// Mode 5: Official YouTube Music Videos & Streaming Analytics
// ==========================================
let ytInitialized = false;

function initYouTubeCompareView() {
  if (ytInitialized) return;
  ytInitialized = true;
  loadYouTubeLeaderboard();
  loadUnifiedPlatformLeaderboard();
}

async function loadYouTubeArtistData(artistName) {
  if (!artistName) return;
  const nameEl = document.getElementById("yt-artist-name");
  const handleEl = document.getElementById("yt-artist-handle");
  const bioEl = document.getElementById("yt-artist-bio");
  const avatarEl = document.getElementById("yt-artist-avatar");
  const linkEl = document.getElementById("yt-artist-channel-link");
  const kpiVideos = document.getElementById("yt-kpi-videos");
  const kpiViews = document.getElementById("yt-kpi-views");
  const kpiSubs = document.getElementById("yt-kpi-subs");
  const kpiAvg = document.getElementById("yt-kpi-avg");

  if (kpiVideos) kpiVideos.textContent = "...";
  if (kpiViews) kpiViews.textContent = "...";

  try {
    const res = await fetch(`/api/youtube/artist?artist=${encodeURIComponent(artistName)}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    if (nameEl) nameEl.textContent = data.artist_name || artistName;
    if (handleEl) handleEl.textContent = data.handle || `@${artistName.toLowerCase().replace(/\s+/g, '')}`;
    if (bioEl) bioEl.textContent = data.description || "Official YouTube channel and music videos.";
    if (avatarEl && data.avatar_url) avatarEl.src = data.avatar_url;
    if (linkEl && data.youtube_url) linkEl.href = data.youtube_url;

    if (kpiVideos) kpiVideos.textContent = (data.video_count || 0).toLocaleString();
    if (kpiViews) kpiViews.textContent = (data.view_count || 0).toLocaleString();
    if (kpiSubs) kpiSubs.textContent = (data.subscriber_count || 0).toLocaleString();
    if (kpiAvg) kpiAvg.textContent = (data.avg_views_per_video || 0).toLocaleString();

    // Fetch top music videos for this artist
    loadYouTubeArtistVideos(artistName);
  } catch (e) {
    if (nameEl) nameEl.textContent = artistName;
    if (kpiVideos) kpiVideos.textContent = "-";
  }
}

async function loadYouTubeArtistVideos(artistName, limit = 10) {
  const container = document.getElementById("yt-videos-grid");
  const countBadge = document.getElementById("yt-videos-count-badge");
  if (!container) return;
  container.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Fetching official music videos and views...</div>`;

  try {
    const res = await fetch(`/api/youtube/videos?artist=${encodeURIComponent(artistName)}&limit=${limit}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const videos = await res.json();

    if (countBadge) countBadge.textContent = `${videos.length} Hit Videos Tracked`;

    if (!videos || videos.length === 0) {
      container.innerHTML = `<div style="grid-column:1/-1; text-align:center; padding:24px; color:var(--text-muted);">No official music videos found for this artist.</div>`;
      return;
    }

    container.innerHTML = videos.map((v, i) => `
      <div style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:var(--radius-md); overflow:hidden; display:flex; flex-direction:column; transition:transform 0.2s ease, border-color 0.2s ease;"
           onmouseover="this.style.borderColor='#ff0000'; this.style.transform='translateY(-3px)'"
           onmouseout="this.style.borderColor='var(--border-color)'; this.style.transform='none'">
        <!-- Video Thumbnail with Badge & Play Button -->
        <div style="position:relative; width:100%; aspect-ratio:16/9; background:#000; overflow:hidden;">
          <img src="${v.thumbnail_url || 'https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4'}" 
               alt="${escapeHtml(v.title)}" 
               style="width:100%; height:100%; object-fit:cover;">
          <span style="position:absolute; top:8px; left:8px; background:rgba(0,0,0,0.75); color:#fff; font-size:0.75rem; font-weight:800; padding:2px 8px; border-radius:4px;">
            #${i + 1}
          </span>
          <span style="position:absolute; top:8px; right:8px; background:rgba(255,0,0,0.85); color:#fff; font-size:0.72rem; font-weight:700; padding:2px 8px; border-radius:12px;">
            ${v.milestone_badge}
          </span>
          <a href="${v.youtube_url}" target="_blank" style="position:absolute; inset:0; display:flex; align-items:center; justify-content:center; background:rgba(0,0,0,0.25); text-decoration:none; opacity:0.85;"
             onmouseover="this.style.opacity='1'" onmouseout="this.style.opacity='0.85'">
            <div style="width:48px; height:48px; background:#ff0000; border-radius:50%; display:flex; align-items:center; justify-content:center; box-shadow:0 0 16px rgba(255,0,0,0.6);">
              <svg viewBox="0 0 24 24" width="22" height="22" fill="#fff"><polygon points="5 3 19 12 5 21 5 3"/></svg>
            </div>


          </a>
        </div>



        <!-- Video Metadata -->
        <div style="padding:14px; display:flex; flex-direction:column; justify-content:space-between; flex:1;">
          <div>
            <h4 style="font-size:0.92rem; font-weight:700; color:var(--text-main); line-height:1.35; margin:0 0 8px 0; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden;" title="${escapeHtml(v.title)}">
              ${escapeHtml(v.title)}
            </h4>
            <div style="font-size:0.78rem; color:var(--text-muted); margin-bottom:10px;">
              ${v.channel_title ? escapeHtml(v.channel_title) : ''}
            </div>


          </div>



          <div style="border-top:1px solid var(--border-color); padding-top:10px; display:flex; justify-content:space-between; align-items:center;">
            <div>
              <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Views</div>
              <div style="font-size:1.05rem; font-weight:900; color:#f59e0b; font-family:var(--font-mono);">${(v.view_count || 0).toLocaleString()}</div>
            </div>


            ${v.like_count ? `
              <div style="text-align:right;">
                <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Likes</div>
                <div style="font-size:0.92rem; font-weight:700; color:#10b981; font-family:var(--font-mono);">${formatCompact(v.like_count)}</div>
              </div>


            ` : ''}
          </div>


        </div>


      </div>


    `).join("");
  } catch (e) {
    container.innerHTML = `<div class="loading-cell text-red-500">Failed to load videos: ${e.message}</div>`;
  }
}

async function loadYouTubeBattle(artist1, artist2) {
  const container = document.getElementById("yt-battle-results-container");
  if (!container) return;
  container.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Simulating YouTube battle between ${escapeHtml(artist1)} and ${escapeHtml(artist2)}...</div>`;

  try {
    const res = await fetch(`/api/youtube/compare?artist1=${encodeURIComponent(artist1)}&artist2=${encodeURIComponent(artist2)}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const a1 = data.artist1;
    const a2 = data.artist2;
    const d = data.deltas;

    const totalViews = (a1.view_count || 0) + (a2.view_count || 0);
    const a1ViewPct = totalViews ? Math.round((a1.view_count / totalViews) * 100) : 50;
    const a2ViewPct = 100 - a1ViewPct;

    container.innerHTML = `
      <div style="display:grid; grid-template-columns:1fr auto 1fr; gap:16px; align-items:center;">
        <!-- Artist 1 Card -->
        <div style="background:var(--bg-card-alt); border:2px solid ${d.view_leader === a1.artist_name ? '#ff0000' : 'var(--border-color)'}; border-radius:var(--radius-lg); padding:20px; text-align:center;">
          <img src="${a1.avatar_url || 'https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4'}" alt="${escapeHtml(a1.artist_name)}" style="width:72px; height:72px; border-radius:50%; object-fit:cover; margin:0 auto 10px auto; border:2px solid #ff0000;">
          <h4 style="font-size:1.2rem; font-weight:800; color:var(--text-main); margin:0;">${escapeHtml(a1.artist_name)}</h4>
          <span style="font-size:0.78rem; color:var(--text-muted);">${a1.handle || ''}</span>

          <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-top:16px;">
            <div style="background:var(--bg-card); padding:10px; border-radius:6px;">
              <div style="font-size:0.7rem; color:var(--text-muted);">Total Videos</div>
              <div style="font-size:1.15rem; font-weight:900; color:var(--text-main); font-family:var(--font-mono);">${(a1.video_count || 0).toLocaleString()}</div>
            </div>


            <div style="background:var(--bg-card); padding:10px; border-radius:6px;">
              <div style="font-size:0.7rem; color:var(--text-muted);">Total Views</div>
              <div style="font-size:1.15rem; font-weight:900; color:#f59e0b; font-family:var(--font-mono);">${formatCompact(a1.view_count)}</div>
            </div>


            <div style="background:var(--bg-card); padding:10px; border-radius:6px;">
              <div style="font-size:0.7rem; color:var(--text-muted);">Subscribers</div>
              <div style="font-size:1.15rem; font-weight:900; color:#38bdf8; font-family:var(--font-mono);">${formatCompact(a1.subscriber_count)}</div>
            </div>


            <div style="background:var(--bg-card); padding:10px; border-radius:6px;">
              <div style="font-size:0.7rem; color:var(--text-muted);">Avg / Video</div>
              <div style="font-size:1.15rem; font-weight:900; color:#10b981; font-family:var(--font-mono);">${formatCompact(a1.avg_views_per_video)}</div>
            </div>


          </div>


        </div>



        <!-- Center VS / Delta Badge -->
        <div style="text-align:center;">
          <div style="width:48px; height:48px; background:#ff0000; border-radius:50%; display:flex; align-items:center; justify-content:center; font-weight:900; color:#fff; font-size:1.1rem; margin:0 auto; box-shadow:0 0 16px rgba(255,0,0,0.4);">
            VS
          </div>


          <div style="margin-top:10px; font-size:0.78rem; font-weight:700; color:#ff4444;">
            ${escapeHtml(d.view_leader)} Leads
          </div>


          <div style="font-size:0.72rem; color:var(--text-muted);">
            +${formatCompact(d.view_difference)} views
          </div>


        </div>



        <!-- Artist 2 Card -->
        <div style="background:var(--bg-card-alt); border:2px solid ${d.view_leader === a2.artist_name ? '#ff0000' : 'var(--border-color)'}; border-radius:var(--radius-lg); padding:20px; text-align:center;">
          <img src="${a2.avatar_url || 'https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4'}" alt="${escapeHtml(a2.artist_name)}" style="width:72px; height:72px; border-radius:50%; object-fit:cover; margin:0 auto 10px auto; border:2px solid #ff0000;">
          <h4 style="font-size:1.2rem; font-weight:800; color:var(--text-main); margin:0;">${escapeHtml(a2.artist_name)}</h4>
          <span style="font-size:0.78rem; color:var(--text-muted);">${a2.handle || ''}</span>

          <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-top:16px;">
            <div style="background:var(--bg-card); padding:10px; border-radius:6px;">
              <div style="font-size:0.7rem; color:var(--text-muted);">Total Videos</div>
              <div style="font-size:1.15rem; font-weight:900; color:var(--text-main); font-family:var(--font-mono);">${(a2.video_count || 0).toLocaleString()}</div>
            </div>


            <div style="background:var(--bg-card); padding:10px; border-radius:6px;">
              <div style="font-size:0.7rem; color:var(--text-muted);">Total Views</div>
              <div style="font-size:1.15rem; font-weight:900; color:#f59e0b; font-family:var(--font-mono);">${formatCompact(a2.view_count)}</div>
            </div>


            <div style="background:var(--bg-card); padding:10px; border-radius:6px;">
              <div style="font-size:0.7rem; color:var(--text-muted);">Subscribers</div>
              <div style="font-size:1.15rem; font-weight:900; color:#38bdf8; font-family:var(--font-mono);">${formatCompact(a2.subscriber_count)}</div>
            </div>


            <div style="background:var(--bg-card); padding:10px; border-radius:6px;">
              <div style="font-size:0.7rem; color:var(--text-muted);">Avg / Video</div>
              <div style="font-size:1.15rem; font-weight:900; color:#10b981; font-family:var(--font-mono);">${formatCompact(a2.avg_views_per_video)}</div>
            </div>


          </div>


        </div>


      </div>



      <!-- View Share Comparison Bar -->
      <div style="margin-top:20px; background:var(--bg-card-alt); border-radius:var(--radius-md); padding:14px;">
        <div style="display:flex; justify-content:space-between; font-size:0.8rem; font-weight:700; margin-bottom:6px;">
          <span style="color:#ff4444;">${escapeHtml(a1.artist_name)} (${a1ViewPct}%)</span>
          <span style="color:var(--text-muted);">YouTube View Share</span>
          <span style="color:#f59e0b;">${escapeHtml(a2.artist_name)} (${a2ViewPct}%)</span>
        </div>


        <div style="height:10px; border-radius:5px; display:flex; overflow:hidden; background:rgba(255,255,255,0.06);">
          <div style="width:${a1ViewPct}%; background:#ff0000; height:100%;"></div>
          <div style="width:${a2ViewPct}%; background:#f59e0b; height:100%;"></div>
        </div>


      </div>


    `;
  } catch (e) {
    container.innerHTML = `<div class="loading-cell text-red-500">Battle failed: ${e.message}</div>`;
  }
}

async function loadYouTubeLeaderboard() {
  const tbody = document.getElementById("yt-leaderboard-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="7" class="loading-cell"><div class="spinner"></div> Fetching African YouTube leaderboard...</td></tr>`;

  try {
    const res = await fetch("/api/youtube/leaderboard");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const list = await res.json();

    tbody.innerHTML = list.map(a => `
      <tr>
        <td class="rank-cell ${a.rank <= 3 ? 'rank-top' : ''}">#${a.rank}</td>
        <td>
          <div style="display:flex; align-items:center; gap:10px;">
            <img src="${a.avatar_url || 'https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4'}" alt="${escapeHtml(a.artist_name)}" style="width:36px; height:36px; border-radius:50%; object-fit:cover; border:1px solid #ff0000; cursor:pointer;" onclick="openArtistModal('${escapeHtml(a.artist_name)}')">
            <div>
              <strong style="color:var(--text-main); font-size:0.92rem; cursor:pointer; text-decoration:underline; text-decoration-color:rgba(255,255,255,0.2);" onclick="openArtistModal('${escapeHtml(a.artist_name)}')" title="Click to view full artist data">${a.flag} ${escapeHtml(a.artist_name)}</strong>
              <div style="font-size:0.75rem; color:var(--text-dim);">${escapeHtml(a.genre)} • ${escapeHtml(a.handle)}</div>
            </div>


          </div>


        </td>
        <td class="text-right streams-mono" style="color:var(--text-main); font-weight:700;">${(a.video_count || 0).toLocaleString()}</td>
        <td class="text-right streams-mono" style="color:#f59e0b; font-weight:900;">${(a.view_count || 0).toLocaleString()}</td>
        <td class="text-right streams-mono" style="color:#38bdf8;">${formatCompact(a.subscriber_count)}</td>
        <td class="text-right streams-mono" style="color:#10b981;">${formatCompact(a.avg_views_per_video)}</td>
        <td class="text-center">
          <a href="${a.youtube_url}" target="_blank" class="action-btn" style="background:rgba(255,0,0,0.18); border-color:#ff0000; color:#ff4444;" title="Open YouTube Channel">▶ YouTube</a>
        </td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }
}

async function loadUnifiedPlatformLeaderboard() {
  const tbody = document.getElementById("yt-unified-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="7" class="loading-cell"><div class="spinner"></div> Calculating unified 4-platform reach...</td></tr>`;

  try {
    const res = await fetch("/api/cross-platform/unified");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const list = await res.json();

    tbody.innerHTML = list.map(a => `
      <tr>
        <td class="rank-cell ${a.rank <= 3 ? 'rank-top' : ''}">#${a.rank}</td>
        <td>
          <div style="display:flex; align-items:center; gap:10px;">
            <img src="${a.avatar_url || 'https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4'}" alt="${escapeHtml(a.artist_name)}" style="width:34px; height:34px; border-radius:50%; object-fit:cover; cursor:pointer;" onclick="openArtistModal('${escapeHtml(a.artist_name)}')">
            <div>
              <strong style="color:var(--text-main); font-size:0.92rem; cursor:pointer; text-decoration:underline; text-decoration-color:rgba(255,255,255,0.2);" onclick="openArtistModal('${escapeHtml(a.artist_name)}')" title="Click to view full artist data">${a.flag} ${escapeHtml(a.artist_name)}</strong>
              <div style="font-size:0.75rem; color:var(--text-dim);">${escapeHtml(a.genre)}</div>
            </div>


          </div>


        </td>
        <td class="text-right streams-mono" style="color:#38bdf8; font-weight:900; font-size:1.02rem;">
          ${formatNum(a.total_combined_digital)}
        </td>
        <td class="text-right streams-mono" style="color:var(--spotify-green);">
          ${formatCompact(a.spotify_streams)}
          <span style="font-size:0.72rem; color:var(--text-dim);">(${a.spotify_share_pct}%)</span>
        </td>
        <td class="text-right streams-mono" style="color:#ff4444; font-weight:700;">
          ${formatCompact(a.youtube_views)}
          <span style="font-size:0.72rem; color:var(--text-dim);">(${a.youtube_share_pct}%)</span>
        </td>
        <td class="text-right streams-mono" style="color:#f59e0b;">
          ${formatCompact(a.audiomack_plays)}
          <span style="font-size:0.72rem; color:var(--text-dim);">(${a.audiomack_share_pct}%)</span>
        </td>
        <td class="text-right streams-mono" style="color:#c084fc;">
          ${formatCompact(a.boomplay_streams)}
          <span style="font-size:0.72rem; color:var(--text-dim);">(${a.boomplay_share_pct}%)</span>
        </td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }
}

// Event Listeners for YouTube Mode
document.getElementById("btn-yt-artist-search")?.addEventListener("click", () => {
  const input = document.getElementById("yt-artist-search-input");
  if (input && input.value.trim()) {
    loadYouTubeArtistData(input.value.trim());
  }
});

document.getElementById("yt-artist-search-input")?.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    const val = e.target.value.trim();
    if (val) loadYouTubeArtistData(val);
  }
});

document.querySelectorAll(".yt-quick-chip").forEach(chip => {
  chip.addEventListener("click", () => {
    document.querySelectorAll(".yt-quick-chip").forEach(c => c.classList.remove("active"));
    chip.classList.add("active");
    const artist = chip.getAttribute("data-artist");
    const input = document.getElementById("yt-artist-search-input");
    if (input) input.value = artist;
    loadYouTubeArtistData(artist);
  });
});

document.getElementById("btn-yt-run-battle")?.addEventListener("click", () => {
  const a1 = document.getElementById("yt-battle-artist1")?.value;
  const a2 = document.getElementById("yt-battle-artist2")?.value;
  if (a1 && a2) {
    loadYouTubeBattle(a1, a2);
  }
});

document.getElementById("btn-refresh-yt-leaderboard")?.addEventListener("click", () => {
  loadYouTubeLeaderboard();
  loadUnifiedPlatformLeaderboard();
});




function launchArtistCompare(artistName, rivalName) {
  closeArtistModal();
  switchTab("compare");
  const artistModeBtn = document.querySelector('.compare-mode-btn[data-mode="artists"]');
  if (artistModeBtn) artistModeBtn.click();

  if (rivalName) {
    compareActiveArtists = [artistName, rivalName];
  } else {
    // Only compare this artist, do not force any default suggestions
    compareActiveArtists = [artistName];
  }
  loadCompareView();
}

function compareAlbumWith(albumTitle, artistName) {
  closeArtistModal();
  switchTab("compare");
  const albumModeBtn = document.querySelector('.compare-mode-btn[data-mode="albums"]');
  if (albumModeBtn) albumModeBtn.click();
  const inp1 = document.getElementById("hub-album-input-1");
  const inp2 = document.getElementById("hub-album-input-2");
  if (inp1) inp1.value = albumTitle;
  if (inp2) {
    const t = (albumTitle || "").toLowerCase();
    if (t.includes("love, damini") || t.includes("african giant") || t.includes("i told them")) {
      inp2.value = "Made In Lagos";
    } else if (t.includes("made in lagos") || t.includes("more love")) {
      inp2.value = "Love, Damini";
    } else if (t.includes("timeless") || t.includes("a good time")) {
      inp2.value = "Love, Damini";
    } else if (t.includes("raves & roses") || t.includes("heis")) {
      inp2.value = "Made In Lagos";
    } else if (t.includes("work of art") || t.includes("mr. money")) {
      inp2.value = "Timeless";
    } else if (t.includes("tyla")) {
      inp2.value = "Raves & Roses";
    } else if (t.includes("certified lover boy") || t.includes("for all the dogs") || t.includes("scorpion")) {
      inp2.value = "DAMN.";
    } else {
      inp2.value = "Made In Lagos";
    }
  }
  runAlbumCompare(inp1 ? inp1.value : albumTitle, inp2 ? inp2.value : "Made In Lagos");
}

function closeArtistModal() {
  const modal = document.getElementById("artist-modal");
  if (modal) modal.classList.remove("show");
}

// ============================================================================
// Real-time Search Suggestions & Autocomplete
// ============================================================================
function setupSearchSuggestions() {
  const searchInput = document.getElementById("grid-search-filter-input");
  const dropdown = document.getElementById("search-suggestions-dropdown");
  const clearBtn = document.getElementById("search-clear-btn");
  if (!searchInput || !dropdown) return;

  let debounceTimer = null;
  let activeIndex = -1;
  let currentItems = [];

  function highlightMatch(text, query) {
    if (!text || !query) return escapeHtml(text || "");
    const escapedText = escapeHtml(text);
    const escapedQuery = escapeHtml(query.trim());
    if (!escapedQuery) return escapedText;
    const regex = new RegExp(`(${escapedQuery.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, "gi");
    return escapedText.replace(regex, "<mark>$1</mark>");
  }

  function hideDropdown() {
    dropdown.style.display = "none";
    dropdown.innerHTML = "";
    activeIndex = -1;
    currentItems = [];
  }

  function updateActiveItem() {
    const items = dropdown.querySelectorAll(".suggestion-item");
    items.forEach((item, idx) => {
      if (idx === activeIndex) {
        item.classList.add("active");
        item.scrollIntoView({ block: "nearest" });
      } else {
        item.classList.remove("active");
      }
    });
  }

  async function fetchSuggestions(query) {
    const q = query.trim();
    if (!q) {
      hideDropdown();
      if (clearBtn) clearBtn.style.display = "none";
      return;
    }

    if (clearBtn) clearBtn.style.display = "flex";

    try {
      const res = await fetch(`/api/search/suggestions?q=${encodeURIComponent(q)}&limit=7`);
      if (!res.ok) return;
      const data = await res.json();
      renderSuggestions(data, q);
    } catch (err) {
      console.warn("Suggestions error:", err);
    }
  }

  function renderSuggestions(data, query) {
    const artists = data.artists || [];
    const albums = data.albums || [];
    const tracks = data.tracks || [];
    currentItems = [];

    // Check if user entered a Spotify ID or URL
    const isSpotifyUrlOrId = /^[0-9A-Za-z]{22}$/.test(query) || query.includes("open.spotify.com") || query.startsWith("spotify:");

    if (artists.length === 0 && albums.length === 0 && tracks.length === 0 && !isSpotifyUrlOrId) {
      const itemIdx = currentItems.length;
      currentItems.push({ type: "universal_live", data: { query } });
      dropdown.innerHTML = `
        <div class="suggestion-item active" data-index="${itemIdx}" data-type="universal_live" style="cursor:pointer; padding:12px 16px;">
          <div class="suggestion-left">
            <div class="suggestion-avatar" style="background:var(--spotify-green); color:#000;">
              <i data-lucide="search" style="width:16px;height:16px;"></i>
            </div>
            <div class="suggestion-info">
              <div class="suggestion-primary" style="font-weight:700;">Search live catalog for "${escapeHtml(query)}"</div>
              <div class="suggestion-secondary">
                <span class="suggestion-badge" style="background:rgba(29,185,84,0.18); color:var(--spotify-green);">SPOTIFY LIVE</span>
                <span>Press Enter or tap to search</span>
              </div>
            </div>
          </div>
        </div>
      `;
      dropdown.style.display = "block";
      if (window.lucide) window.lucide.createIcons();
      dropdown.querySelectorAll(".suggestion-item").forEach(item => {
        item.addEventListener("click", () => {
          hideDropdown();
          triggerUniversalSearch(query);
        });
      });
      return;
    }

    let html = "";

    // Direct Spotify ID option if applicable
    if (isSpotifyUrlOrId) {
      const itemIdx = currentItems.length;
      currentItems.push({ type: "spotify_direct", data: { query } });
      html += `
        <div class="suggestion-item active" data-index="${itemIdx}" data-type="spotify_direct">
          <div class="suggestion-left">
            <div class="suggestion-avatar" style="background:#1db954; color:#000;">
              <i data-lucide="sparkles" style="width:18px;height:18px;"></i>
            </div>
            <div class="suggestion-info">
              <div class="suggestion-primary">Direct Spotify Entity Search</div>
              <div class="suggestion-secondary">
                <span class="suggestion-badge" style="background:#1db954; color:#000;">SPOTIFY ID</span>
                <span>Open direct API deep-dive</span>
              </div>
            </div>
          </div>
        </div>
      `;
    }

    // Albums section
    if (albums.length > 0) {
      html += `<div class="suggestion-group-title"><i data-lucide="disc-3" style="width:12px;height:12px;"></i> Studio Albums (${albums.length})</div>`;
      albums.forEach(alb => {
        const itemIdx = currentItems.length;
        currentItems.push({ type: "album", data: alb });
        const coverHtml = alb.cover_url
          ? `<img src="${alb.cover_url}" class="suggestion-album-thumb" alt="${escapeHtml(alb.title)}" onerror="this.outerHTML='<div class=\\'suggestion-album-thumb\\'>💿</div>'">`
          : `<div class="suggestion-album-thumb">💿</div>`;
        const year = alb.release_year ? `${alb.release_year}` : "";
        const tracksCount = alb.track_count ? `${alb.track_count}t` : "";
        const meta = [year, tracksCount].filter(Boolean).join(" • ");
        const streams = alb.total_streams ? formatCompact(alb.total_streams) : "";

        html += `
          <div class="suggestion-item" data-index="${itemIdx}" data-type="album" data-title="${escapeHtml(alb.title)}">
            <div class="suggestion-left">
              ${coverHtml}
              <div class="suggestion-info">
                <div class="suggestion-primary" title="${escapeHtml(alb.title)}">${highlightMatch(alb.title, query)}</div>
                <div class="suggestion-secondary">
                  <span class="suggestion-badge album-badge">ALBUM</span>
                  <span class="sub-text">by <strong>${escapeHtml(alb.artist_name || alb.artist || 'Unknown')}</strong>${meta ? ` (${meta})` : ''}</span>
                </div>
              </div>
            </div>
            <div class="suggestion-right">
              ${streams ? `<span class="suggestion-metric" style="color:var(--spotify-green); font-weight:800;">${streams}</span>` : ""}
              <span class="suggestion-submetric" style="color:#f59e0b;">ALBUM</span>
            </div>
          </div>
        `;
      });
    }

    // Artists section
    if (artists.length > 0) {
      html += `<div class="suggestion-group-title" style="margin-top:6px;"><i data-lucide="users" style="width:12px;height:12px;"></i> Artists (${artists.length})</div>`;
      artists.forEach(a => {
        const itemIdx = currentItems.length;
        currentItems.push({ type: "artist", data: a });
        const avatarHtml = a.image_url
          ? `<img src="${a.image_url}" class="suggestion-avatar" alt="${escapeHtml(a.name)}" onerror="this.outerHTML='<div class=\\'suggestion-avatar\\'>${escapeHtml(a.name.slice(0, 1))}</div>'">`
          : `<div class="suggestion-avatar">${escapeHtml(a.name.slice(0, 1))}</div>`;
        const flag = a.flag || (a.is_african ? "🇳🇬" : "🌐");
        const genre = a.genre ? escapeHtml(a.genre) : "Artist";
        const streams = a.total_streams ? formatCompact(a.total_streams) : "0";
        const daily = a.daily_streams ? `+${formatCompact(a.daily_streams)}/d` : "";

        html += `
          <div class="suggestion-item" data-index="${itemIdx}" data-type="artist" data-id="${escapeHtml(a.id)}">
            <div class="suggestion-left">
              ${avatarHtml}
              <div class="suggestion-info">
                <div class="suggestion-primary" title="${escapeHtml(a.name)}">${highlightMatch(a.name, query)}</div>
                <div class="suggestion-secondary">
                  <span class="suggestion-badge artist-badge">ARTIST</span>
                  <span class="sub-text">${flag} ${genre}</span>
                </div>
              </div>
            </div>
            <div class="suggestion-right">
              <span class="suggestion-metric">${streams}</span>
              ${daily ? `<span class="suggestion-submetric" style="color:var(--color-up);">${daily}</span>` : ""}
            </div>
          </div>
        `;
      });
    }

    // Tracks section
    if (tracks.length > 0) {
      html += `<div class="suggestion-group-title" style="margin-top:6px;"><i data-lucide="music" style="width:12px;height:12px;"></i> Top Matching Songs (${tracks.length})</div>`;
      tracks.forEach(t => {
        const itemIdx = currentItems.length;
        currentItems.push({ type: "track", data: t });
        const streams = t.total_streams ? formatCompact(t.total_streams) : "";
        const daily = t.daily_streams ? `+${formatCompact(t.daily_streams)}/d` : "";

        html += `
          <div class="suggestion-item" data-index="${itemIdx}" data-type="track" data-id="${escapeHtml(t.id)}">
            <div class="suggestion-left">
              <div class="suggestion-track-thumb">
                <i data-lucide="disc" style="width:18px;height:18px;"></i>
              </div>
              <div class="suggestion-info">
                <div class="suggestion-primary" title="${escapeHtml(t.title)}">${highlightMatch(t.title, query)}</div>
                <div class="suggestion-secondary">
                  <span class="suggestion-badge track-badge">TRACK</span>
                  <span class="sub-text">by ${escapeHtml(t.artist_name || 'Unknown')}</span>
                </div>
              </div>
            </div>
            <div class="suggestion-right">
              ${streams ? `<span class="suggestion-metric">${streams}</span>` : ""}
              ${daily ? `<span class="suggestion-submetric" style="color:var(--color-up);">${daily}</span>` : ""}
            </div>
          </div>
        `;
      });
    }

    // Footer with keyboard shortcut hint
    html += `
      <div class="suggestion-footer">
        <span>Use <strong>↑</strong> <strong>↓</strong> to navigate, <strong>Enter</strong> to open</span>
        <span>Esc to close</span>
      </div>
    `;

    dropdown.innerHTML = html;
    dropdown.style.display = "block";
    activeIndex = -1;
    if (window.lucide) window.lucide.createIcons();

    // Attach click events
    dropdown.querySelectorAll(".suggestion-item").forEach(item => {
      item.addEventListener("click", () => {
        const idx = parseInt(item.getAttribute("data-index"), 10);
        selectItem(currentItems[idx]);
      });
    });
  }

  function selectItem(itemObj) {
    if (!itemObj) return;
    if (itemObj.type === "album") {
      const alb = itemObj.data;
      searchInput.value = alb.title;
      hideDropdown();
      if (clearBtn) clearBtn.style.display = "flex";
      triggerUniversalSearch(alb.title);
      if (typeof openAlbumModal === "function") {
        openAlbumModal(alb.id || alb.title, alb.title, alb.artist_name || alb.artist || "", alb.cover_url || "", alb.total_streams || 0, alb.release_year || "");
      }
    } else if (itemObj.type === "artist") {
      const a = itemObj.data;
      searchInput.value = a.name;
      hideDropdown();
      if (clearBtn) clearBtn.style.display = "flex";
      loadSpotifyGrid(true);
      if (typeof openArtistModal === "function") {
        openArtistModal(a.id);
      }
    } else if (itemObj.type === "track") {
      const t = itemObj.data;
      searchInput.value = t.title;
      hideDropdown();
      if (clearBtn) clearBtn.style.display = "flex";
      triggerUniversalSearch(t.title);
      if (typeof openTrackModal === "function") {
        openTrackModal(t.id || t.track_id || t.title, t.title, t.artist_name || "", t.total_streams || 0, t.daily_streams || 0, t.spotify_url || "");
      }
    } else if (itemObj.type === "universal_live") {
      hideDropdown();
      if (clearBtn) clearBtn.style.display = "flex";
      triggerUniversalSearch(itemObj.data.query);
    } else if (itemObj.type === "spotify_direct") {
      hideDropdown();
      if (clearBtn) clearBtn.style.display = "flex";
      triggerUniversalSearch(itemObj.data.query);
    }
  }

  searchInput.addEventListener("focus", () => {
    const val = searchInput.value.trim();
    if (val) {
      fetchSuggestions(val);
    } else {
      hideDropdown();
    }
  });

  searchInput.addEventListener("input", () => {
    clearTimeout(debounceTimer);
    const val = searchInput.value;
    if (!val.trim()) {
      hideDropdown();
      if (clearBtn) clearBtn.style.display = "none";
      return;
    }
    debounceTimer = setTimeout(() => {
      fetchSuggestions(val);
    }, 150);
  });

  searchInput.addEventListener("keydown", (e) => {
    if (dropdown.style.display === "none") return;

    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (currentItems.length > 0) {
        activeIndex = (activeIndex + 1) % currentItems.length;
        updateActiveItem();
      }
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (currentItems.length > 0) {
        activeIndex = (activeIndex - 1 + currentItems.length) % currentItems.length;
        updateActiveItem();
      }
    } else if (e.key === "Enter") {
      if (activeIndex >= 0 && activeIndex < currentItems.length) {
        e.preventDefault();
        selectItem(currentItems[activeIndex]);
      } else {
        hideDropdown();
      }
    } else if (e.key === "Escape") {
      hideDropdown();
    }
  });

  // Clear button click
  clearBtn?.addEventListener("click", () => {
    searchInput.value = "";
    clearBtn.style.display = "none";
    hideDropdown();
    searchInput.focus();
    loadSpotifyGrid(true);
  });

  // Close when clicking outside
  document.addEventListener("click", (e) => {
    if (!searchInput.contains(e.target) && !dropdown.contains(e.target) && !clearBtn?.contains(e.target)) {
      hideDropdown();
    }
  });
}

// ============================================================================
// Head-to-Head Compare Search (Artists, Songs & Albums)
// ============================================================================
function setupCompareSearch() {
  // 1. Artist Compare Live Search & Autocomplete
  const artistInput = document.getElementById("compare-artist-search-input");
  const artistDropdown = document.getElementById("compare-artist-search-dropdown");
  const artistClearBtn = document.getElementById("compare-artist-search-clear");

  if (artistInput && artistDropdown) {
    let debounceTimer = null;
    let activeIndex = -1;
    let currentArtists = [];

    function hideDropdown() {
      artistDropdown.style.display = "none";
      artistDropdown.innerHTML = "";
      activeIndex = -1;
      currentArtists = [];
    }

    artistClearBtn?.addEventListener("click", () => {
      artistInput.value = "";
      artistClearBtn.style.display = "none";
      hideDropdown();
      artistInput.focus();
    });

    artistInput.addEventListener("focus", async () => {
      const q = artistInput.value.trim() || "a";
      try {
        const res = await fetch(`/api/search/suggestions?q=${encodeURIComponent(q)}&limit=8`);
        if (!res.ok) return;
        const data = await res.json();
        renderArtistSuggestions(data.artists || [], artistInput.value.trim());
      } catch (e) {}
    });

    artistInput.addEventListener("input", () => {
      const q = artistInput.value.trim();
      if (artistClearBtn) artistClearBtn.style.display = q ? "flex" : "none";
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(async () => {
        try {
          const res = await fetch(`/api/search/suggestions?q=${encodeURIComponent(q || "a")}&limit=8`);
          if (!res.ok) return;
          const data = await res.json();
          renderArtistSuggestions(data.artists || [], q);
        } catch (e) {
          console.warn("Compare search suggestions error:", e);
        }
      }, 160);
    });

    artistInput.addEventListener("keydown", (e) => {
      if (artistDropdown.style.display === "none") return;
      const items = artistDropdown.querySelectorAll(".compare-search-item");
      if (e.key === "ArrowDown") {
        e.preventDefault();
        if (items.length > 0) {
          activeIndex = (activeIndex + 1) % items.length;
          updateActive(items);
        }
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        if (items.length > 0) {
          activeIndex = (activeIndex - 1 + items.length) % items.length;
          updateActive(items);
        }
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (activeIndex >= 0 && activeIndex < currentArtists.length) {
          addArtistToCompareDirect(currentArtists[activeIndex].name);
        } else if (artistInput.value.trim()) {
          addArtistToCompareDirect(artistInput.value.trim());
        }
      } else if (e.key === "Escape") {
        hideDropdown();
      }
    });

    function updateActive(items) {
      items.forEach((it, idx) => {
        if (idx === activeIndex) {
          it.classList.add("active");
          it.scrollIntoView({ block: "nearest" });
        } else {
          it.classList.remove("active");
        }
      });
    }

    function renderArtistSuggestions(artists, query) {
      currentArtists = artists;
      if (!artists.length) {
        artistDropdown.innerHTML = `
          <div style="padding:12px 14px; text-align:center; color:var(--text-muted); font-size:0.82rem;">
            No local match for "<strong>${escapeHtml(query)}</strong>"<br>
            <button id="btn-compare-spotify-direct" class="btn btn-primary" style="margin-top:8px; font-size:0.75rem; padding:5px 14px; border-radius:14px; cursor:pointer;">
              Search Spotify live & add "${escapeHtml(query)}" ↗
            </button>
          </div>
        `;
        document.getElementById("btn-compare-spotify-direct")?.addEventListener("click", () => {
          addArtistToCompareDirect(query);
        });
        artistDropdown.style.display = "block";
        return;
      }

      const activeSet = new Set(compareActiveArtists.map(a => a.toLowerCase()));

      artistDropdown.innerHTML = artists.map((a, idx) => {
        const isInMatchup = activeSet.has(a.name.toLowerCase());
        const regex = new RegExp(`(${query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, "gi");
        const highlighted = escapeHtml(a.name).replace(regex, "<mark>$1</mark>");
        const streamsText = a.total_streams ? formatCompact(a.total_streams) + " streams" : (a.genre || "Artist");

        return `
          <div class="compare-search-item" data-idx="${idx}">
            <div class="compare-search-item-left">
              <img src="${a.image_url || 'https://i.scdn.co/image/ab6761610000e5ebc2074e9ac0e35662936cde67'}" 
                   class="compare-search-avatar" 
                   alt="${escapeHtml(a.name)}"
                   onerror="this.src='https://i.scdn.co/image/ab6761610000e5eb22810feeeab2be7a87df8dac'">
              <div class="compare-search-info">
                <div class="compare-search-name">${highlighted} ${a.flag || ''}</div>
                <div class="compare-search-sub">${escapeHtml(a.country || '')} ${a.genre ? '• ' + escapeHtml(a.genre) : ''} • <strong style="color:var(--color-spotify);">${streamsText}</strong></div>
              </div>
            </div>
            <div>
              ${isInMatchup ? `
                <span class="compare-search-action-btn added">✓ In Matchup</span>
              ` : `
                <button class="compare-search-action-btn" data-artist="${escapeHtml(a.name)}">+ Add</button>
              `}
            </div>
          </div>
        `;
      }).join("");

      artistDropdown.querySelectorAll(".compare-search-item").forEach(item => {
        item.addEventListener("click", () => {
          const idx = parseInt(item.getAttribute("data-idx"), 10);
          if (!isNaN(idx) && currentArtists[idx]) {
            addArtistToCompareDirect(currentArtists[idx].name);
          }
        });
      });

      artistDropdown.style.display = "block";
    }

    document.addEventListener("click", (e) => {
      if (!artistInput.contains(e.target) && !artistDropdown.contains(e.target) && !artistClearBtn?.contains(e.target)) {
        hideDropdown();
      }
    });
  }

  // 2. Songs Compare Autocomplete
  setupInputAutocomplete("hub-song-input-1", "hub-song-dropdown-1", "tracks");
  setupInputAutocomplete("hub-song-input-2", "hub-song-dropdown-2", "tracks");

  // 3. Albums Compare Autocomplete
  setupInputAutocomplete("hub-album-input-1", "hub-album-dropdown-1", "albums");
  setupInputAutocomplete("hub-album-input-2", "hub-album-dropdown-2", "albums");

  // 4. Inspector, YouTube & Radar Song Matchup Autocomplete
  setupInputAutocomplete("inspector-input", "inspector-search-dropdown", "all", () => {
    document.getElementById("btn-spotify-search")?.click();
  });
  setupInputAutocomplete("yt-artist-search-input", "yt-artist-search-dropdown", "artists", (item) => {
    if (typeof loadYouTubeArtistData === "function") loadYouTubeArtistData(item.name || item.title);
  });
  setupInputAutocomplete("song-input-1", "radar-song-dropdown-1", "tracks");
  setupInputAutocomplete("song-input-2", "radar-song-dropdown-2", "tracks");
}

function addArtistToCompareDirect(artistName) {
  if (!artistName) return;
  const name = artistName.trim();
  const lower = name.toLowerCase();
  if (!compareActiveArtists.map(a => a.toLowerCase()).includes(lower)) {
    compareActiveArtists.push(name);
    loadCompareView();
  }
  const input = document.getElementById("compare-artist-search-input");
  const dropdown = document.getElementById("compare-artist-search-dropdown");
  const clearBtn = document.getElementById("compare-artist-search-clear");
  if (input) input.value = "";
  if (clearBtn) clearBtn.style.display = "none";
  if (dropdown) {
    dropdown.style.display = "none";
    dropdown.innerHTML = "";
  }
}

function setupInputAutocomplete(inputId, dropdownId, type, onSelect = null) {
  const input = document.getElementById(inputId);
  const dropdown = document.getElementById(dropdownId);
  if (!input || !dropdown) return;

  let timer = null;
  let activeSubFilter = "all"; // all | african | 100m | 1b

  async function loadAndRender(q) {
    const query = q || "a";
    try {
      const res = await fetch(`/api/search/suggestions?q=${encodeURIComponent(query)}&limit=10`);
      if (!res.ok) return;
      const data = await res.json();
      let list = [];
      if (type === "tracks") {
        list = (data.tracks || []).map(t => ({ ...t, _kind: "TRACK", _label: t.title, _sub: `${t.artist_name || t.artist || ''} • ${formatCompact(t.total_streams || 0)} streams` }));
      } else if (type === "albums") {
        list = (data.albums || []).map(a => ({ ...a, _kind: "ALBUM", _label: a.title, _sub: `${a.artist_name || a.artist || ''} • ${formatCompact(a.total_streams || 0)} streams` }));
      } else if (type === "artists") {
        list = (data.artists || []).map(a => ({ ...a, _kind: "ARTIST", _label: a.name, _sub: `${a.flag || ''} ${a.country || a.genre || 'Artist'} • ${formatCompact(a.total_streams || 0)} streams` }));
      } else {
        const arts = (data.artists || []).slice(0, 4).map(a => ({ ...a, _kind: "ARTIST", _label: a.name, _sub: `${a.flag || ''} ${a.country || a.genre || 'Artist'} • ${formatCompact(a.total_streams || 0)} streams` }));
        const albs = (data.albums || []).slice(0, 3).map(a => ({ ...a, _kind: "ALBUM", _label: a.title, _sub: `${a.artist_name || a.artist || ''} • ${formatCompact(a.total_streams || 0)} streams` }));
        const trks = (data.tracks || []).slice(0, 4).map(t => ({ ...t, _kind: "TRACK", _label: t.title, _sub: `${t.artist_name || t.artist || ''} • ${formatCompact(t.total_streams || 0)} streams` }));
        list = [...arts, ...albs, ...trks];
      }

      if (activeSubFilter === "african") {
        list = list.filter(it => it.is_african);
      } else if (activeSubFilter === "100m") {
        list = list.filter(it => (it.total_streams || 0) >= 100_000_000);
      } else if (activeSubFilter === "1b") {
        list = list.filter(it => (it.total_streams || 0) >= 1_000_000_000);
      }

      const filterBarHtml = `
        <div class="dropdown-filter-bar" style="display:flex; gap:6px; padding:6px 8px; border-bottom:1px solid rgba(255,255,255,0.08); overflow-x:auto; scrollbar-width:none;">
          <button type="button" class="tier-pill ac-filter-pill ${activeSubFilter === 'all' ? 'active' : ''}" data-ac-filter="all" style="padding:3px 9px; font-size:0.7rem;">All</button>
          <button type="button" class="tier-pill ac-filter-pill ${activeSubFilter === 'african' ? 'active' : ''}" data-ac-filter="african" style="padding:3px 9px; font-size:0.7rem;">🌍 African</button>
          <button type="button" class="tier-pill ac-filter-pill ${activeSubFilter === '100m' ? 'active' : ''}" data-ac-filter="100m" style="padding:3px 9px; font-size:0.7rem;">🔥 100M+</button>
          <button type="button" class="tier-pill ac-filter-pill ${activeSubFilter === '1b' ? 'active' : ''}" data-ac-filter="1b" style="padding:3px 9px; font-size:0.7rem;">💎 1B+</button>
        </div>
      `;

      const itemsHtml = list.length ? list.map(item => `
        <div class="compare-search-item" style="padding:8px 10px; cursor:pointer; display:flex; align-items:center; justify-content:space-between; gap:8px;">
          <div style="flex:1; min-width:0;">
            <div style="font-weight:700; color:var(--text-main); font-size:0.85rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
              <span style="font-size:0.65rem; padding:1px 5px; border-radius:4px; background:rgba(56,189,248,0.15); color:#38bdf8; margin-right:5px; font-weight:800;">${item._kind}</span>${escapeHtml(item._label)}
            </div>
            <div style="font-size:0.72rem; color:var(--text-muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
              ${escapeHtml(item._sub)}
            </div>
          </div>
          <span style="font-size:0.7rem; color:var(--spotify-green); font-weight:800;">Select ↵</span>
        </div>
      `).join("") : `<div style="padding:12px; text-align:center; font-size:0.78rem; color:var(--text-muted);">No matches for this filter.</div>`;

      dropdown.innerHTML = filterBarHtml + itemsHtml;

      dropdown.querySelectorAll(".ac-filter-pill").forEach(pill => {
        pill.addEventListener("click", (e) => {
          e.stopPropagation();
          activeSubFilter = pill.getAttribute("data-ac-filter") || "all";
          loadAndRender(input.value.trim());
        });
      });

      dropdown.querySelectorAll(".compare-search-item").forEach((el, idx) => {
        el.addEventListener("click", () => {
          const picked = list[idx];
          input.value = picked._label;
          dropdown.style.display = "none";
          dropdown.innerHTML = "";
          if (typeof onSelect === "function") onSelect(picked);
        });
      });

      dropdown.style.display = "block";
    } catch (err) {
      console.warn("Input autocomplete error:", err);
    }
  }

  input.addEventListener("focus", () => {
    loadAndRender(input.value.trim());
  });

  input.addEventListener("input", () => {
    const q = input.value.trim();
    clearTimeout(timer);
    timer = setTimeout(() => loadAndRender(q), 160);
  });

  document.addEventListener("click", (e) => {
    if (!input.contains(e.target) && !dropdown.contains(e.target)) {
      dropdown.style.display = "none";
    }
  });
}

// =========================================================================
// MAMA.STREAM SOCIAL SHARING, IMAGE CARDS & VIRALITY ENGINE
// =========================================================================
let _currentSharePayload = {
  type: "global",
  title: "MAMA.STREAM - Live Multi-Platform Music Streaming Intelligence",
  text: "⚡ Check out live verified music streaming intelligence & daily velocities on MAMA.STREAM! #MAMASTREAM",
  url: "https://mama.stream/"
};

function getPublicShareUrl(pathAndHash = "") {
  const isLocal = window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1";
  const origin = isLocal ? "https://mama.stream" : window.location.origin;
  if (!pathAndHash) {
    const currentHash = window.location.hash || "#grid";
    return `${origin}/${currentHash}`;
  }
  return pathAndHash.startsWith("http") ? pathAndHash : `${origin}/${pathAndHash.replace(/^\//, '')}`;
}

function showShareToast(message = "Link copied to clipboard! (MAMA.STREAM)") {
  let container = document.getElementById("mama-toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "mama-toast-container";
    container.className = "mama-toast-container";
    document.body.appendChild(container);
  }
  const toast = document.createElement("div");
  toast.className = "mama-toast";
  toast.innerHTML = `
    <span class="mama-toast-icon">🚀</span>
    <span class="mama-toast-text">${escapeHtml(message)}</span>
  `;
  container.appendChild(toast);
  setTimeout(() => {
    toast.classList.add("show");
  }, 10);
  setTimeout(() => {
    toast.classList.remove("show");
    setTimeout(() => toast.remove(), 350);
  }, 3200);
}

function loadImageSafe(src) {
  return new Promise((resolve) => {
    if (!src) { resolve(null); return; }
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
    setTimeout(() => resolve(null), 2000);
  });
}

function drawRoundedRect(ctx, x, y, width, height, radius) {
  if (ctx.roundRect) {
    ctx.beginPath();
    ctx.roundRect(x, y, width, height, radius);
    return;
  }
  ctx.beginPath();
  ctx.moveTo(x + radius, y);
  ctx.lineTo(x + width - radius, y);
  ctx.quadraticCurveTo(x + width, y, x + width, y + radius);
  ctx.lineTo(x + width, y + height - radius);
  ctx.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
  ctx.lineTo(x + radius, y + height);
  ctx.quadraticCurveTo(x, y + height, x, y + height - radius);
  ctx.lineTo(x, y + radius);
  ctx.quadraticCurveTo(x, y, x + radius, y);
  ctx.closePath();
}

async function drawAvatarCircle(ctx, imgUrl, x, y, radius, borderColor, fallbackLetter = "M") {
  ctx.save();
  ctx.shadowColor = borderColor || "#1db954";
  ctx.shadowBlur = 16;
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  ctx.strokeStyle = borderColor || "#1db954";
  ctx.lineWidth = 5;
  ctx.stroke();
  ctx.shadowBlur = 0;

  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  ctx.clip();

  let img = null;
  if (imgUrl) {
    img = await loadImageSafe(imgUrl);
  }

  if (img) {
    ctx.drawImage(img, x - radius, y - radius, radius * 2, radius * 2);
  } else {
    const grad = ctx.createLinearGradient(x - radius, y - radius, x + radius, y + radius);
    grad.addColorStop(0, "#1f2937");
    grad.addColorStop(1, "#111827");
    ctx.fillStyle = grad;
    ctx.fill();

    ctx.fillStyle = "#ffffff";
    ctx.font = `bold ${Math.round(radius * 0.9)}px 'Plus Jakarta Sans', sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText((fallbackLetter || "M").slice(0, 1).toUpperCase(), x, y);
  }
  ctx.restore();
}

// -------------------------------------------------------------------------
// HIGH-DEFINITION VISUAL IMAGE CARD GENERATOR (1080x1080)
// -------------------------------------------------------------------------
async function renderShareCardToCanvas(payload) {
  const canvas = document.getElementById("share-card-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const w = 1080;
  const h = 1080;
  canvas.width = w;
  canvas.height = h;

  // 1. Base Gradient Background
  const bgGrad = ctx.createLinearGradient(0, 0, w, h);
  bgGrad.addColorStop(0, "#08090f");
  bgGrad.addColorStop(0.5, "#101322");
  bgGrad.addColorStop(1, "#0a0c16");
  ctx.fillStyle = bgGrad;
  ctx.fillRect(0, 0, w, h);

  // 2. Ambient Lighting Glow Orbs
  const glow1 = ctx.createRadialGradient(180, 180, 20, 180, 180, 480);
  glow1.addColorStop(0, "rgba(29, 185, 84, 0.22)");
  glow1.addColorStop(1, "rgba(29, 185, 84, 0)");
  ctx.fillStyle = glow1;
  ctx.fillRect(0, 0, w, h);

  const glow2 = ctx.createRadialGradient(900, 900, 30, 900, 900, 500);
  glow2.addColorStop(0, "rgba(56, 189, 248, 0.18)");
  glow2.addColorStop(1, "rgba(56, 189, 248, 0)");
  ctx.fillStyle = glow2;
  ctx.fillRect(0, 0, w, h);

  // Outer border with subtle glow
  drawRoundedRect(ctx, 24, 24, w - 48, h - 48, 36);
  ctx.strokeStyle = "rgba(255, 255, 255, 0.12)";
  ctx.lineWidth = 3;
  ctx.stroke();

  // 3. Top Brand Header
  // Pill Tag: MAMA.STREAM
  drawRoundedRect(ctx, 64, 64, 210, 52, 26);
  ctx.fillStyle = "#1db954";
  ctx.fill();

  ctx.fillStyle = "#000000";
  ctx.font = "900 24px 'Plus Jakarta Sans', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("MAMA.STREAM", 64 + 105, 64 + 26);

  // Subheader badge beside pill
  ctx.fillStyle = "#38bdf8";
  ctx.font = "800 18px 'Plus Jakarta Sans', sans-serif";
  ctx.textAlign = "left";
  ctx.fillText("⚡ LIVE STREAMING INTEL", 295, 64 + 27);

  // Top right URL watermark
  ctx.fillStyle = "rgba(255, 255, 255, 0.75)";
  ctx.font = "700 22px 'JetBrains Mono', monospace";
  ctx.textAlign = "right";
  ctx.fillText("mama.stream", w - 64, 64 + 27);

  // Dividing header line
  ctx.strokeStyle = "rgba(255, 255, 255, 0.1)";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(64, 136);
  ctx.lineTo(w - 64, 136);
  ctx.stroke();

  // 4. Content Rendering by Type
  if (payload.type === "compare") {
    const a1 = payload.artist1 || { name: "Artist 1" };
    const a2 = payload.artist2 || { name: "Artist 2" };

    // Section Title
    ctx.fillStyle = "#f59e0b";
    ctx.font = "800 22px 'Plus Jakarta Sans', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("⚔️ STREAMING SHOWDOWN MATCHUP", w / 2, 175);

    // Left Artist (x=270, y=340)
    await drawAvatarCircle(ctx, a1.image, 270, 310, 100, "#38bdf8", a1.name);

    ctx.fillStyle = "#ffffff";
    ctx.font = "900 36px 'Plus Jakarta Sans', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText((a1.name || "Artist 1").slice(0, 18), 270, 445);

    ctx.fillStyle = "rgba(255, 255, 255, 0.65)";
    ctx.font = "600 20px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText(`${a1.flag || '🎵'} ${a1.country || 'Verified'}`, 270, 480);

    // Left Stats Box
    drawRoundedRect(ctx, 100, 520, 340, 160, 20);
    ctx.fillStyle = "rgba(255, 255, 255, 0.04)";
    ctx.fill();
    ctx.strokeStyle = "rgba(56, 189, 248, 0.35)";
    ctx.stroke();

    ctx.fillStyle = "rgba(255, 255, 255, 0.6)";
    ctx.font = "700 15px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText("TOTAL SPOTIFY STREAMS", 270, 555);

    ctx.fillStyle = "#38bdf8";
    ctx.font = "900 34px 'JetBrains Mono', monospace";
    ctx.fillText(formatCompact(a1.streams || 0), 270, 600);

    ctx.fillStyle = "#10b981";
    ctx.font = "700 19px 'JetBrains Mono', monospace";
    ctx.fillText(`+${formatCompact(a1.daily || 0)} / day`, 270, 642);

    // Center VS Element (x=540, y=310)
    ctx.save();
    ctx.shadowColor = "#ef4444";
    ctx.shadowBlur = 24;
    ctx.beginPath();
    ctx.arc(w / 2, 310, 48, 0, Math.PI * 2);
    ctx.fillStyle = "#1e1b2e";
    ctx.fill();
    ctx.strokeStyle = "#ef4444";
    ctx.lineWidth = 4;
    ctx.stroke();
    ctx.shadowBlur = 0;

    ctx.fillStyle = "#ef4444";
    ctx.font = "900 34px 'Plus Jakarta Sans', sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("VS", w / 2, 310);
    ctx.restore();

    // Right Artist (x=810, y=310)
    await drawAvatarCircle(ctx, a2.image, 810, 310, 100, "#f59e0b", a2.name);

    ctx.fillStyle = "#ffffff";
    ctx.font = "900 36px 'Plus Jakarta Sans', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText((a2.name || "Artist 2").slice(0, 18), 810, 445);

    ctx.fillStyle = "rgba(255, 255, 255, 0.65)";
    ctx.font = "600 20px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText(`${a2.flag || '🎵'} ${a2.country || 'Verified'}`, 810, 480);

    // Right Stats Box
    drawRoundedRect(ctx, 640, 520, 340, 160, 20);
    ctx.fillStyle = "rgba(255, 255, 255, 0.04)";
    ctx.fill();
    ctx.strokeStyle = "rgba(245, 158, 11, 0.35)";
    ctx.stroke();

    ctx.fillStyle = "rgba(255, 255, 255, 0.6)";
    ctx.font = "700 15px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText("TOTAL SPOTIFY STREAMS", 810, 555);

    ctx.fillStyle = "#f59e0b";
    ctx.font = "900 34px 'JetBrains Mono', monospace";
    ctx.fillText(formatCompact(a2.streams || 0), 810, 600);

    ctx.fillStyle = "#10b981";
    ctx.font = "700 19px 'JetBrains Mono', monospace";
    ctx.fillText(`+${formatCompact(a2.daily || 0)} / day`, 810, 642);

    // Market Share Proportion Bar (y=715)
    const totalMatchup = (a1.streams || 0) + (a2.streams || 0);
    const pct1 = totalMatchup > 0 ? Math.round((a1.streams / totalMatchup) * 100) : 50;
    const pct2 = 100 - pct1;
    const barW = 920;
    const barX = 80;
    const barY = 720;
    const barH = 26;

    drawRoundedRect(ctx, barX, barY, barW, barH, 13);
    ctx.fillStyle = "#1e2235";
    ctx.fill();

    const w1 = Math.max(20, Math.round((barW * pct1) / 100));
    drawRoundedRect(ctx, barX, barY, w1, barH, 13);
    ctx.fillStyle = "#38bdf8";
    ctx.fill();

    ctx.font = "800 18px 'JetBrains Mono', monospace";
    ctx.textAlign = "left";
    ctx.fillStyle = "#38bdf8";
    ctx.fillText(`${pct1}% ${a1.name}`, barX, barY - 10);

    ctx.textAlign = "right";
    ctx.fillStyle = "#f59e0b";
    ctx.fillText(`${a2.name} ${pct2}%`, barX + barW, barY - 10);

    // Stream Velocity Verdict Card (y=775)
    drawRoundedRect(ctx, 80, 775, 920, 165, 22);
    ctx.fillStyle = "rgba(168, 85, 247, 0.1)";
    ctx.fill();
    ctx.strokeStyle = "rgba(168, 85, 247, 0.35)";
    ctx.stroke();

    ctx.fillStyle = "#c084fc";
    ctx.font = "800 20px 'Plus Jakarta Sans', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("⚡ STREAM VELOCITY FORECAST", w / 2, 815);

    const verdictLine = payload.gapAnalysis?.stream_gap_formatted
      ? `${payload.gapAnalysis.leader_name} leads by +${payload.gapAnalysis.stream_gap_formatted} streams`
      : `${(a1.streams >= a2.streams ? a1.name : a2.name)} leading matchup in total plays`;

    ctx.fillStyle = "#ffffff";
    ctx.font = "800 26px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText(verdictLine, w / 2, 860);

    const subStatus = payload.gapAnalysis?.velocity_status || "Live audio streaming velocity tracking across global charts.";
    ctx.fillStyle = "#38bdf8";
    ctx.font = "600 20px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText(subStatus, w / 2, 905);

  } else if (payload.type === "artist") {
    const art = payload.artist || { name: "Verified Artist" };

    ctx.fillStyle = "#1db954";
    ctx.font = "800 22px 'Plus Jakarta Sans', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("📊 OFFICIAL STREAMING INTELLIGENCE PROFILE", w / 2, 175);

    // Central Giant Avatar
    await drawAvatarCircle(ctx, art.image, w / 2, 310, 110, "#1db954", art.name);

    ctx.fillStyle = "#ffffff";
    ctx.font = "900 48px 'Plus Jakarta Sans', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(art.name || "Artist Profile", w / 2, 465);

    ctx.fillStyle = "#38bdf8";
    ctx.font = "700 22px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText(`${art.flag || '🎵'} ${art.country || 'Verified'} • ${art.genre || 'Music'} • Verified Artist`, w / 2, 505);

    // 4 Stats Cards (2x2 Grid)
    const gridY = 550;
    const cardW = 445;
    const cardH = 175;

    // Card 1: Total Streams
    drawRoundedRect(ctx, 80, gridY, cardW, cardH, 20);
    ctx.fillStyle = "rgba(29, 185, 84, 0.08)";
    ctx.fill();
    ctx.strokeStyle = "rgba(29, 185, 84, 0.35)";
    ctx.stroke();

    ctx.fillStyle = "rgba(255, 255, 255, 0.6)";
    ctx.font = "700 16px 'Plus Jakarta Sans', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("TOTAL SPOTIFY STREAMS", 80 + cardW / 2, gridY + 45);

    ctx.fillStyle = "#1db954";
    ctx.font = "900 38px 'JetBrains Mono', monospace";
    ctx.fillText(formatCompact(art.streams || 0), 80 + cardW / 2, gridY + 105);

    ctx.fillStyle = "rgba(255, 255, 255, 0.5)";
    ctx.font = "600 16px 'JetBrains Mono', monospace";
    ctx.fillText(`(${formatNum(art.streams || 0)})`, 80 + cardW / 2, gridY + 145);

    // Card 2: Daily Velocity
    drawRoundedRect(ctx, 555, gridY, cardW, cardH, 20);
    ctx.fillStyle = "rgba(56, 189, 248, 0.08)";
    ctx.fill();
    ctx.strokeStyle = "rgba(56, 189, 248, 0.35)";
    ctx.stroke();

    ctx.fillStyle = "rgba(255, 255, 255, 0.6)";
    ctx.font = "700 16px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText("DAILY STREAM VELOCITY", 555 + cardW / 2, gridY + 45);

    ctx.fillStyle = "#38bdf8";
    ctx.font = "900 38px 'JetBrains Mono', monospace";
    ctx.fillText(art.daily ? `+${formatCompact(art.daily)}` : "Live Tracking", 555 + cardW / 2, gridY + 105);

    ctx.fillStyle = "#10b981";
    ctx.font = "700 16px 'JetBrains Mono', monospace";
    ctx.fillText("+Gain Every 24h", 555 + cardW / 2, gridY + 145);

    // Card 3: 100M+ Hits
    drawRoundedRect(ctx, 80, gridY + 195, cardW, 160, 20);
    ctx.fillStyle = "rgba(245, 158, 11, 0.08)";
    ctx.fill();
    ctx.strokeStyle = "rgba(245, 158, 11, 0.35)";
    ctx.stroke();

    ctx.fillStyle = "rgba(255, 255, 255, 0.6)";
    ctx.font = "700 16px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText("100M+ STREAM HITS", 80 + cardW / 2, gridY + 195 + 45);

    ctx.fillStyle = "#f59e0b";
    ctx.font = "900 36px 'JetBrains Mono', monospace";
    ctx.fillText(`${art.songs100m || 0} Tracks`, 80 + cardW / 2, gridY + 195 + 100);

    ctx.fillStyle = "rgba(255, 255, 255, 0.5)";
    ctx.font = "600 15px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText("Major Spotify Milestone Records", 80 + cardW / 2, gridY + 195 + 135);

    // Card 4: Global Rank / Status
    drawRoundedRect(ctx, 555, gridY + 195, cardW, 160, 20);
    ctx.fillStyle = "rgba(236, 72, 153, 0.08)";
    ctx.fill();
    ctx.strokeStyle = "rgba(236, 72, 153, 0.35)";
    ctx.stroke();

    ctx.fillStyle = "rgba(255, 255, 255, 0.6)";
    ctx.font = "700 16px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText("DATA VERIFICATION", 555 + cardW / 2, gridY + 195 + 45);

    ctx.fillStyle = "#ec4899";
    ctx.font = "900 32px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText("100% AUDITABLE", 555 + cardW / 2, gridY + 195 + 100);

    ctx.fillStyle = "#38bdf8";
    ctx.font = "700 15px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText("Spotify Open API Verified", 555 + cardW / 2, gridY + 195 + 135);

  } else {
    // Generic / Song / Global Card
    ctx.fillStyle = "#1db954";
    ctx.font = "800 24px 'Plus Jakarta Sans', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("🎧 LIVE MUSIC STREAMING INTELLIGENCE", w / 2, 260);

    ctx.fillStyle = "#ffffff";
    ctx.font = "900 48px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText(payload.title?.replace("on MAMA.STREAM", "") || "MAMA.STREAM", w / 2, 380);

    drawRoundedRect(ctx, 100, 480, 880, 360, 24);
    ctx.fillStyle = "rgba(255, 255, 255, 0.04)";
    ctx.fill();
    ctx.strokeStyle = "rgba(29, 185, 84, 0.4)";
    ctx.stroke();

    ctx.fillStyle = "#38bdf8";
    ctx.font = "800 24px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText("⚡ VERIFIED STREAM TALLIES & PLAYCOUNTS", w / 2, 560);

    ctx.fillStyle = "rgba(255, 255, 255, 0.9)";
    ctx.font = "600 22px 'Plus Jakarta Sans', sans-serif";
    ctx.fillText("Track real-time streaming velocity, milestone charts & artist discography.", w / 2, 630);
    ctx.fillText("Live on Spotify, YouTube, Audiomack and Boomplay.", w / 2, 680);

    ctx.fillStyle = "#10b981";
    ctx.font = "800 26px 'JetBrains Mono', monospace";
    ctx.fillText("mama.stream", w / 2, 770);
  }

  // 5. Bottom Branded Footer
  ctx.strokeStyle = "rgba(255, 255, 255, 0.1)";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(64, 980);
  ctx.lineTo(w - 64, 980);
  ctx.stroke();

  ctx.fillStyle = "rgba(255, 255, 255, 0.6)";
  ctx.font = "600 18px 'Plus Jakarta Sans', sans-serif";
  ctx.textAlign = "left";
  ctx.fillText("📊 Verified Multi-Platform Data • MAMA.STREAM", 64, 1018);

  ctx.fillStyle = "#1db954";
  ctx.font = "800 20px 'JetBrains Mono', monospace";
  ctx.textAlign = "right";
  ctx.fillText("Track live at mama.stream", w - 64, 1018);
}

function openShareModal(options = {}) {
  const brand = "MAMA.STREAM";
  let title = options.title || `${brand} - Live Music Streaming Intelligence`;
  if (!title.includes(brand)) title = `${title} - ${brand}`;

  let text = options.text || `⚡ Explore real-time streaming data & analytics on ${brand}!`;
  if (!text.includes(brand)) text = `⚡ ${text} - Verified on ${brand} #MAMASTREAM`;

  const url = options.url || getPublicShareUrl();

  _currentSharePayload = { ...options, title, text, url };

  const modal = document.getElementById("share-modal");
  const modalTitle = document.getElementById("modal-share-title");
  const copyInput = document.getElementById("share-copy-input");

  if (modalTitle) modalTitle.textContent = title;
  if (copyInput) copyInput.value = url;

  if (modal) modal.classList.add("show");
  if (window.lucide) window.lucide.createIcons();

  // Generate visual image card on canvas
  renderShareCardToCanvas(_currentSharePayload);
}

function downloadShareCardImage() {
  const canvas = document.getElementById("share-card-canvas");
  if (!canvas) return;
  const link = document.createElement("a");
  const rawTitle = _currentSharePayload.title || "mamastream-card";
  const slug = rawTitle.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 40);
  link.download = `mama-stream-${slug}.png`;
  link.href = canvas.toDataURL("image/png");
  link.click();
  showShareToast("📸 Image downloaded! Ready to post on Instagram / X (MAMA.STREAM)");
}

function copyShareCardImage() {
  const canvas = document.getElementById("share-card-canvas");
  if (!canvas) return;
  if (canvas.toBlob && navigator.clipboard && navigator.clipboard.write) {
    canvas.toBlob(blob => {
      if (!blob) { downloadShareCardImage(); return; }
      try {
        navigator.clipboard.write([
          new ClipboardItem({ "image/png": blob })
        ]).then(() => {
          showShareToast("📋 Image copied to clipboard! Paste in WhatsApp / chat (MAMA.STREAM)");
        }).catch(err => {
          console.warn("Clipboard image write failed, falling back to download:", err);
          downloadShareCardImage();
        });
      } catch (err) {
        downloadShareCardImage();
      }
    }, "image/png");
  } else {
    downloadShareCardImage();
  }
}

function shareCardImageNative() {
  const canvas = document.getElementById("share-card-canvas");
  if (!canvas) return;
  if (canvas.toBlob && navigator.share && navigator.canShare) {
    canvas.toBlob(blob => {
      if (!blob) { copyShareCardImage(); return; }
      const file = new File([blob], "mama-stream-card.png", { type: "image/png" });
      if (navigator.canShare({ files: [file] })) {
        navigator.share({
          title: _currentSharePayload.title,
          text: _currentSharePayload.text,
          files: [file]
        }).catch(() => {});
        return;
      }
      copyShareCardImage();
    }, "image/png");
  } else {
    copyShareCardImage();
  }
}

function copyShareUrlToClipboard() {
  const url = _currentSharePayload.url || getPublicShareUrl();
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(url).then(() => {
      showShareToast("✅ Link copied to clipboard! (MAMA.STREAM)");
    }).catch(() => {
      _fallbackCopy(url);
    });
  } else {
    _fallbackCopy(url);
  }
}

function _fallbackCopy(text) {
  const input = document.getElementById("share-copy-input");
  if (input) {
    input.select();
    input.setSelectionRange(0, 99999);
    try {
      document.execCommand("copy");
      showShareToast("✅ Link copied to clipboard! (MAMA.STREAM)");
    } catch (e) {
      prompt("Copy this link to share (MAMA.STREAM):", text);
    }
  }
}

function shareToSocial(channel) {
  const { text, url, title } = _currentSharePayload;
  let targetUrl = "";

  switch (channel) {
    case "x":
    case "twitter":
      targetUrl = `https://twitter.com/intent/tweet?text=${encodeURIComponent(text)}&url=${encodeURIComponent(url)}`;
      break;
    case "whatsapp":
      targetUrl = `https://api.whatsapp.com/send?text=${encodeURIComponent(text + '\n' + url)}`;
      break;
    case "telegram":
      targetUrl = `https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(text)}`;
      break;
    case "facebook":
      targetUrl = `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}`;
      break;
    case "linkedin":
      targetUrl = `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(url)}`;
      break;
    case "native":
      shareCardImageNative();
      return;
  }

  if (targetUrl) {
    window.open(targetUrl, "_blank", "width=600,height=520,menubar=no,toolbar=no,status=no,resizable=yes");
  }
}

function shareCurrentMatchup() {
  const artists = (compareActiveArtists && compareActiveArtists.length) ? compareActiveArtists : ["Burna Boy", "Wizkid"];
  const vsString = artists.join(" vs ");
  const shareUrl = getPublicShareUrl(`#compare?artists=${encodeURIComponent(artists.join(','))}`);
  const title = `⚔️ ${vsString} on MAMA.STREAM`;
  const text = `⚡ Streaming Matchup on MAMA.STREAM: ${vsString}! Check out live stream velocity, market share & discography on MAMA.STREAM 🎧\n#MAMASTREAM #Afrobeats #MusicData`;

  let a1Data = compareData?.artists?.[0];
  let a2Data = compareData?.artists?.[1];
  if (!a1Data && Array.isArray(gridData)) {
    a1Data = gridData.find(g => g && g.name?.toLowerCase() === artists[0]?.toLowerCase());
  }
  if (!a2Data && Array.isArray(gridData)) {
    a2Data = gridData.find(g => g && g.name?.toLowerCase() === artists[1]?.toLowerCase());
  }

  openShareModal({
    type: "compare",
    title,
    text,
    url: shareUrl,
    artist1: a1Data ? {
      name: a1Data.name,
      image: a1Data.image_url,
      streams: a1Data.total_streams || 0,
      daily: a1Data.daily_streams || 0,
      flag: a1Data.flag || '🎵',
      country: a1Data.country || ''
    } : { name: artists[0] || 'Artist 1' },
    artist2: a2Data ? {
      name: a2Data.name,
      image: a2Data.image_url,
      streams: a2Data.total_streams || 0,
      daily: a2Data.daily_streams || 0,
      flag: a2Data.flag || '🎵',
      country: a2Data.country || ''
    } : { name: artists[1] || 'Artist 2' },
    gapAnalysis: compareData?.gap_analysis
  });
}

function shareArtist(artistName, totalStreamsFormatted) {
  if (!artistName) return;
  const artistSlug = encodeURIComponent(artistName);
  const shareUrl = getPublicShareUrl(`#artist/${artistSlug}`);
  const title = `📊 ${artistName} Streaming Analytics - MAMA.STREAM`;
  const streamInfo = totalStreamsFormatted ? ` with ${totalStreamsFormatted} streams` : '';
  const cleanTag = artistName.replace(/[^a-zA-Z0-9]/g, '');
  const text = `🔥 Check out ${artistName}'s verified streaming numbers${streamInfo} on MAMA.STREAM! Live multi-platform analytics, album breakdowns & velocity 🎧\n#MAMASTREAM #${cleanTag} #MusicData`;

  const artistObj = (Array.isArray(gridData) ? gridData.find(g => g && g.name?.toLowerCase() === artistName.toLowerCase()) : null) ||
                    _clientArtistModalCache.get(artistName);

  openShareModal({
    type: "artist",
    title,
    text,
    url: shareUrl,
    artist: {
      name: artistName,
      image: artistObj?.image_url,
      streams: artistObj?.total_streams || 0,
      daily: artistObj?.daily_streams || 0,
      flag: artistObj?.flag || '🎵',
      country: artistObj?.country || 'Verified Artist',
      genre: artistObj?.genre || 'Music',
      songs100m: artistObj?.songs_over_100m || 0,
      rank: artistObj?.rank || 1
    }
  });
}

function shareSongMatchup(song1, song2) {
  const s1 = song1 || "Calm Down";
  const s2 = song2 || "Water";
  const shareUrl = getPublicShareUrl(`#compare?mode=songs&s1=${encodeURIComponent(s1)}&s2=${encodeURIComponent(s2)}`);
  const title = `🎵 ${s1} vs ${s2} on MAMA.STREAM`;
  const text = `🔥 Song Showdown on MAMA.STREAM: ${s1} vs ${s2}! Track daily streaming velocity, lifetime payout & forecast on MAMA.STREAM 🎧\n#MAMASTREAM #SpotifyCharts`;

  openShareModal({
    type: "song",
    title,
    text,
    url: shareUrl,
    song1: s1,
    song2: s2
  });
}

function shareAlbumMatchup(alb1, alb2) {
  const a1 = alb1 || "Raves & Roses";
  const a2 = alb2 || "Made In Lagos";
  const shareUrl = getPublicShareUrl(`#compare?mode=albums&a1=${encodeURIComponent(a1)}&a2=${encodeURIComponent(a2)}`);
  const title = `💿 ${a1} vs ${a2} on MAMA.STREAM`;
  const text = `📀 Album Showdown on MAMA.STREAM: ${a1} vs ${a2}! Compare total streams, average track plays & certifications on MAMA.STREAM 🎧\n#MAMASTREAM #AlbumData`;

  openShareModal({
    type: "album",
    title,
    text,
    url: shareUrl,
    alb1: a1,
    alb2: a2
  });
}

function shareGlobalApp() {
  const shareUrl = getPublicShareUrl("#grid");
  const title = `MAMA.STREAM - Live Multi-Platform Music Streaming Intelligence`;
  const text = `⚡ Discover live verified streaming intelligence, daily chart velocity & artist discographies on MAMA.STREAM! 🎧\n#MAMASTREAM #Afrobeats #MusicData`;

  openShareModal({
    type: "global",
    title,
    text,
    url: shareUrl
  });
}

// =========================================================================
// THEME SWITCHER (LIGHT / DARK MODE)
// =========================================================================
function applyTheme(theme) {
  const isLight = theme === "light";
  document.body.classList.toggle("light-mode", isLight);
  localStorage.setItem("mama_theme", isLight ? "light" : "dark");

  const sidebarBtn = document.getElementById("sidebar-theme-toggle");
  if (sidebarBtn) {
    sidebarBtn.innerHTML = isLight
      ? `<i data-lucide="moon"></i> <span>Dark Mode</span>`
      : `<i data-lucide="sun"></i> <span>Light Mode</span>`;
  }
  const mobileBtn = document.getElementById("mobile-theme-toggle");
  if (mobileBtn) {
    mobileBtn.innerHTML = isLight ? `<i data-lucide="moon"></i>` : `<i data-lucide="sun"></i>`;
  }
  if (window.lucide) window.lucide.createIcons();
}

function toggleTheme() {
  const isCurrentlyLight = document.body.classList.contains("light-mode");
  applyTheme(isCurrentlyLight ? "dark" : "light");
}

// Apply saved theme on startup
applyTheme(localStorage.getItem("mama_theme") || "dark");

// =========================================================================
// ROAD TO MILESTONE & ETA TIMELINE (REPLACES WEEKLY CHARTS)
// =========================================================================
let _timelineListenersBound = false;
let _timelineActiveFeedTarget = "100m";

function setupTimelineListeners() {
  if (_timelineListenersBound) return;
  _timelineListenersBound = true;

  setupInputAutocomplete("timeline-song-input", "timeline-song-dropdown", "tracks", (picked) => {
    const targetSel = document.getElementById("timeline-target-select");
    const tVal = targetSel?.value ? parseInt(targetSel.value, 10) : null;
    runSongTimeline(picked._label, tVal);
  });

  const input = document.getElementById("timeline-song-input");
  const targetSel = document.getElementById("timeline-target-select");
  const btnPredict = document.getElementById("btn-timeline-predict");

  btnPredict?.addEventListener("click", () => {
    const q = input?.value?.trim() || "Water";
    const tVal = targetSel?.value ? parseInt(targetSel.value, 10) : null;
    runSongTimeline(q, tVal);
  });

  input?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const q = input.value.trim();
      const tVal = targetSel?.value ? parseInt(targetSel.value, 10) : null;
      if (q) runSongTimeline(q, tVal);
    }
  });

  document.querySelectorAll(".timeline-quick-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const s = btn.getAttribute("data-song");
      const t = btn.getAttribute("data-target");
      if (input && s) input.value = s;
      if (targetSel && t) targetSel.value = t;
      runSongTimeline(s, t ? parseInt(t, 10) : null);
    });
  });

  document.querySelectorAll(".timeline-feed-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".timeline-feed-btn").forEach(b => {
        b.classList.remove("active", "btn-primary");
        b.classList.add("btn-secondary");
      });
      btn.classList.add("active", "btn-primary");
      btn.classList.remove("btn-secondary");
      _timelineActiveFeedTarget = btn.getAttribute("data-target") || "100m";
      const afrOnly = document.getElementById("timeline-african-only")?.checked || false;
      loadTimelineFeed(_timelineActiveFeedTarget, afrOnly);
    });
  });

  document.getElementById("timeline-african-only")?.addEventListener("change", (e) => {
    loadTimelineFeed(_timelineActiveFeedTarget, e.target.checked);
  });
}

async function loadTimelineView() {
  setupTimelineListeners();
  const input = document.getElementById("timeline-song-input");
  const targetSel = document.getElementById("timeline-target-select");
  const initialSong = input?.value?.trim() || "Water";
  const initialTarget = targetSel?.value ? parseInt(targetSel.value, 10) : 1000000000;
  if (input && !input.value) input.value = initialSong;
  await Promise.all([
    runSongTimeline(initialSong, initialTarget),
    loadTimelineFeed(_timelineActiveFeedTarget, document.getElementById("timeline-african-only")?.checked || false)
  ]);
}

async function runSongTimeline(query, targetMilestone = null) {
  const container = document.getElementById("timeline-song-result");
  if (!container) return;
  container.innerHTML = `<div class="loading-cell"><div class="spinner"></div> Calculating milestone roadmap for "${escapeHtml(query)}"...</div>`;

  try {
    let url = `/api/timeline/song?q=${encodeURIComponent(query)}`;
    if (targetMilestone) url += `&target=${targetMilestone}`;
    const res = await fetch(url);
    const data = await res.json();

    if (data.error) {
      container.innerHTML = `<div class="loading-cell" style="color:#f59e0b;">${escapeHtml(data.error)}</div>`;
      return;
    }

    const t = data.track;
    const focus = data.focus_milestone;
    const milestones = data.milestones || [];

    const etaHeadline = focus.achieved
      ? `✅ Already surpassed ${focus.label}!`
      : `🏁 Projected to hit ${focus.label} in ~${formatNum(focus.days_remaining)} days (${focus.projected_date})`;

    container.innerHTML = `
      <div style="background:linear-gradient(135deg, rgba(56,189,248,0.1), rgba(29,185,84,0.08)); border:1px solid rgba(56,189,248,0.3); border-radius:12px; padding:12px 14px; margin-bottom:12px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div style="min-width:0;">
            <div style="font-size:0.68rem; font-weight:800; color:#38bdf8; text-transform:uppercase; letter-spacing:0.6px;">ACTIVE MILESTONE FORECAST</div>
            <div style="display:flex; align-items:baseline; gap:8px; flex-wrap:wrap; margin-top:2px;">
              <h3 style="font-size:1.1rem; font-weight:900; color:var(--text-main); margin:0;">${escapeHtml(t.title)}</h3>
              <span style="font-size:0.82rem; color:var(--spotify-green); font-weight:700; cursor:pointer;" onclick="openArtistModal('${escapeHtml(t.artist_id || t.artist)}')">by ${escapeHtml(t.artist)} ↗</span>
            </div>
          </div>
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            <button class="btn btn-secondary share-matchup-btn" onclick="openShareModal({ type:'song', title:'🏁 ${escapeHtml(t.title)} Road to ${escapeHtml(focus.label)} on MAMA.STREAM', text:'🚀 ${escapeHtml(t.title)} by ${escapeHtml(t.artist)} — ${escapeHtml(etaHeadline)} on MAMA.STREAM! #MAMASTREAM', url: getPublicShareUrl('#timeline') })" style="padding:4px 10px; font-size:0.74rem;">
              📤 Share ETA
            </button>
            ${t.spotify_url ? `<a href="${t.spotify_url}" target="_blank" class="btn btn-primary" style="padding:4px 10px; font-size:0.74rem; font-weight:800; border-radius:16px;">▶ Spotify</a>` : ''}
          </div>
        </div>

        <div class="timeline-stats-grid">
          <div class="timeline-stat-box">
            <div style="font-size:0.64rem; color:var(--text-muted); text-transform:uppercase;">Streams</div>
            <div class="streams-mono" style="font-size:0.95rem; font-weight:900; color:var(--spotify-green); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${formatCompact(t.total_streams)}</div>
          </div>
          <div class="timeline-stat-box">
            <div style="font-size:0.64rem; color:var(--text-muted); text-transform:uppercase;">Daily ${t.velocity_estimated ? '(Est)' : ''}</div>
            <div class="streams-mono" style="font-size:0.95rem; font-weight:900; color:#38bdf8; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">+${formatCompact(t.daily_streams)}/d</div>
          </div>
          <div class="timeline-stat-box">
            <div style="font-size:0.64rem; color:var(--text-muted); text-transform:uppercase;">Remaining</div>
            <div class="streams-mono" style="font-size:0.95rem; font-weight:900; color:#f59e0b; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${focus.achieved ? '0' : formatCompact(focus.streams_remaining)}</div>
          </div>
        </div>

        <div style="margin-top:10px; font-size:0.86rem; font-weight:800; color:var(--text-main);">
          ${escapeHtml(etaHeadline)}
        </div>
        <div style="width:100%; height:8px; background:var(--border-color); border-radius:999px; overflow:hidden; margin-top:6px;">
          <div style="width:${focus.progress_pct}%; height:100%; background:linear-gradient(90deg, #1db954, #38bdf8); border-radius:999px;"></div>
        </div>
        <div style="display:flex; justify-content:space-between; font-size:0.72rem; color:var(--text-muted); margin-top:4px;">
          <span>${focus.progress_pct}% complete</span>
          <span>Target: ${formatCompact(focus.target)}</span>
        </div>
      </div>

      <!-- Horizontal Swipe-to-Side Milestone Ladder -->
      <div class="timeline-ladder-rail">
        ${milestones.map(m => {
          const border = m.achieved ? "rgba(29,185,84,0.4)" : (m.is_next ? "rgba(56,189,248,0.6)" : "var(--border-color)");
          const bg = m.achieved ? "rgba(29,185,84,0.08)" : (m.is_next ? "rgba(56,189,248,0.1)" : "var(--bg-card-alt)");
          const badge = m.achieved ? "✅ Done" : (m.is_next ? "🚀 Next" : "⏳ Soon");
          return `
            <div class="timeline-ladder-step" style="background:${bg}; border:1px solid ${border};">
              <div style="display:flex; justify-content:space-between; align-items:center; gap:4px;">
                <span style="font-weight:900; color:var(--text-main); font-size:0.84rem; white-space:nowrap;">${escapeHtml(m.label)}</span>
                <span style="font-size:0.64rem; font-weight:800; color:${m.achieved ? '#1db954' : (m.is_next ? '#38bdf8' : 'var(--text-muted)')};">${badge}</span>
              </div>
              <div style="font-size:0.76rem; font-weight:800; color:${m.achieved ? '#1db954' : '#f59e0b'};">
                ${m.achieved ? 'Achieved' : `${formatNum(m.days_remaining)}d`}
              </div>
              <div style="font-size:0.68rem; color:var(--text-muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
                ${m.achieved ? '100%' : `${m.progress_pct}% • ${escapeHtml(m.projected_date)}`}
              </div>
            </div>
          `;
        }).join("")}
      </div>
    `;
    if (window.lucide) window.lucide.createIcons();
  } catch (e) {
    container.innerHTML = `<div class="loading-cell text-red-500">Failed to calculate timeline: ${e.message}</div>`;
  }
}

async function loadTimelineFeed(target = "100m", africanOnly = false) {
  const tbody = document.getElementById("timeline-feed-tbody");
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="6" class="loading-cell"><div class="spinner"></div> Loading Road to ${target.toUpperCase()} countdown...</td></tr>`;

  try {
    const res = await fetch(`/api/timeline/feed?target=${encodeURIComponent(target)}&african_only=${africanOnly}&limit=30`);
    const data = await res.json();
    const items = data.items || [];

    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="loading-cell">No tracks currently in this milestone range.</td></tr>`;
      return;
    }

    tbody.innerHTML = items.map(it => `
      <tr style="cursor:pointer;" onclick="document.getElementById('timeline-song-input').value='${escapeHtml(it.title)}'; document.getElementById('timeline-target-select').value='${data.goal}'; runSongTimeline('${escapeHtml(it.title)}', ${data.goal}); window.scrollTo({top:0, behavior:'smooth'});">
        <td>
          <div class="track-title" style="font-weight:700; color:var(--text-main);">${escapeHtml(it.title)}</div>
          <div class="artist-sub"><span class="artist-link" onclick="event.stopPropagation(); openArtistModal('${escapeHtml(it.artist_id || it.artist)}')">${escapeHtml(it.artist)}</span></div>
        </td>
        <td class="text-right streams-mono">${formatNum(it.total_streams)}</td>
        <td class="text-right streams-mono" style="color:var(--color-up);">+${formatNum(it.daily_streams)}</td>
        <td>
          <div style="display:flex; align-items:center; gap:8px;">
            <div style="flex:1; height:6px; background:rgba(255,255,255,0.08); border-radius:4px; overflow:hidden;">
              <div style="width:${it.progress_pct}%; height:100%; background:linear-gradient(90deg,#1db954,#38bdf8);"></div>
            </div>
            <span style="font-size:0.74rem; color:var(--text-muted); font-family:var(--font-mono);">${it.progress_pct}%</span>
          </div>
        </td>
        <td class="text-right streams-mono" style="color:#f59e0b; font-weight:800;">${formatNum(it.days_remaining)}d</td>
        <td class="text-right" style="color:#38bdf8; font-weight:700;">${escapeHtml(it.projected_date)}</td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="6" class="loading-cell text-red-500">Error: ${e.message}</td></tr>`;
  }
}

// ============================================================================
// COUNTRY CHARTS MATRIX (SPOTIFY • APPLE MUSIC • SHAZAM • YOUTUBE)
// ============================================================================
let ccActiveCountry = "ng";
let ccActivePlatform = "spotify";
let ccCachedData = {};
let ccMatrixCache = null;
let ccWired = false;

function wireCountryChartControls() {
  if (ccWired) return;
  ccWired = true;
  document.querySelectorAll(".cc-country-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".cc-country-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      ccActiveCountry = btn.getAttribute("data-cc") || "ng";
      if (ccActivePlatform === "matrix") {
        ccActivePlatform = "spotify";
        document.querySelectorAll(".cc-platform-btn").forEach(b => {
          b.classList.toggle("active", b.getAttribute("data-platform") === "spotify");
        });
      }
      loadCountryChartsView();
    });
  });

  document.querySelectorAll(".cc-platform-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".cc-platform-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      ccActivePlatform = btn.getAttribute("data-platform") || "spotify";
      loadCountryChartsView();
    });
  });
}

async function loadCountryChartsView() {
  wireCountryChartControls();
  const tbody = document.getElementById("cc-table-tbody");
  const thead = document.getElementById("cc-table-head");
  const titleEl = document.getElementById("cc-table-title");
  const subEl = document.getElementById("cc-table-sub");
  if (!tbody || !thead) return;

  if (ccActivePlatform === "matrix") {
    if (titleEl) titleEl.textContent = "🌍 Global #1 Matrix — Spotify, Apple Music, Shazam & YouTube";
    if (subEl) subEl.textContent = "Tap any country row to view its full Top 50";
    thead.innerHTML = `<tr><th>Country</th><th>💚 Spotify #1</th><th>🍎 Apple Music #1</th><th>⚡ Shazam #1</th><th>▶️ YouTube #1</th></tr>`;
    if (!ccMatrixCache) {
      tbody.innerHTML = `<tr><td colspan="5" class="loading-cell"><div class="spinner"></div> Loading #1 Matrix across 14 markets...</td></tr>`;
      try {
        const res = await fetch("/api/country-charts/matrix");
        if (res.ok) ccMatrixCache = await res.json();
      } catch (e) {
        tbody.innerHTML = `<tr><td colspan="5" class="loading-cell">Failed to load matrix.</td></tr>`;
        return;
      }
    }
    const rows = ccMatrixCache || [];
    tbody.innerHTML = rows.map(r => `
      <tr style="cursor:pointer;" onclick="ccActiveCountry='${r.country}'; ccActivePlatform='spotify'; document.querySelectorAll('.cc-country-btn').forEach(b=>b.classList.toggle('active', b.getAttribute('data-cc')==='${r.country}')); document.querySelectorAll('.cc-platform-btn').forEach(b=>b.classList.toggle('active', b.getAttribute('data-platform')==='spotify')); loadCountryChartsView();">
        <td><strong style="color:var(--text-main);">${r.flag} ${escapeHtml(r.name)}</strong></td>
        <td style="font-size:0.82rem; color:var(--text-main);">${escapeHtml(r.spotify_1)}</td>
        <td style="font-size:0.82rem; color:var(--text-main);">${escapeHtml(r.apple_1)}</td>
        <td style="font-size:0.82rem; color:var(--text-main);">${escapeHtml(r.shazam_1)}</td>
        <td style="font-size:0.82rem; color:var(--text-main);">${escapeHtml(r.youtube_1)}</td>
      </tr>
    `).join("");
    return;
  }

  let data = ccCachedData[ccActiveCountry];
  if (!data) {
    tbody.innerHTML = `<tr><td colspan="3" class="loading-cell"><div class="spinner"></div> Fetching live charts...</td></tr>`;
    try {
      const res = await fetch(`/api/country-charts?country=${encodeURIComponent(ccActiveCountry)}&limit=50`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      data = await res.json();
      ccCachedData[ccActiveCountry] = data;
    } catch (e) {
      tbody.innerHTML = `<tr><td colspan="3" class="loading-cell">Failed to load chart: ${escapeHtml(e.message)}</td></tr>`;
      return;
    }
  }

  const pNames = {
    spotify: "💚 Spotify Daily Top 50",
    apple_music: "🍎 Apple Music Top 50",
    shazam: "⚡ Shazam Discovery Top 50",
    youtube: "▶️ YouTube Top 50"
  };
  if (titleEl) titleEl.textContent = `${data.flag} ${data.name} — ${pNames[ccActivePlatform] || ccActivePlatform}`;
  if (subEl) subEl.textContent = `Live chart positions & movement`;

  const list = data[ccActivePlatform] || [];
  const hasStreams = ccActivePlatform === "spotify" || ccActivePlatform === "youtube";
  thead.innerHTML = `<tr><th width="52">#</th><th>Song &amp; Artist</th>${hasStreams ? '<th class="text-right">Streams / Peak</th>' : '<th class="text-right">Move</th>'}</tr>`;

  if (!list.length) {
    tbody.innerHTML = `<tr><td colspan="3" class="loading-cell">No ${pNames[ccActivePlatform] || ccActivePlatform} data available for ${escapeHtml(data.name)}.</td></tr>`;
    return;
  }

  tbody.innerHTML = list.map(row => {
    const mv = row.move || "=";
    const mvColor = mv.startsWith("+") || mv === "NEW" ? "var(--color-up)" : mv.startsWith("-") ? "#ef4444" : "var(--text-dim)";
    return `
      <tr>
        <td>
          <div class="rank-cell ${row.pos <= 3 ? 'rank-top' : ''}">#${row.pos}</div>
          <div style="font-size:0.68rem; font-weight:700; color:${mvColor}; text-align:center;">${escapeHtml(mv)}</div>
        </td>
        <td>
          <div class="track-title" style="font-weight:700; color:var(--text-main);">${escapeHtml(row.title)}</div>
          <div class="artist-sub" style="color:var(--text-muted); font-size:0.78rem;">${escapeHtml(row.artist)}</div>
        </td>
        <td class="text-right streams-mono" style="font-size:0.82rem;">
          ${hasStreams
            ? `<div style="color:var(--spotify-green); font-weight:800;">${escapeHtml(row.streams || "-")}</div><div style="font-size:0.7rem; color:var(--text-dim);">Pk #${escapeHtml(row.peak || "-")}</div>`
            : `<span style="color:${mvColor}; font-weight:700;">${escapeHtml(mv)}</span>`
          }
        </td>
      </tr>
    `;
  }).join("");
}

// ============================================================================
// TOP SONGS BY YEAR & DECADE
// ============================================================================
let syActivePeriod = "2024";
let syWired = false;
let sySearchTimer = null;

function wireSongsByYearControls() {
  if (syWired) return;
  syWired = true;

  document.querySelectorAll(".sy-period-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".sy-period-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      syActivePeriod = btn.getAttribute("data-period") || "2024";
      loadSongsByYearView();
    });
  });

  const searchEl = document.getElementById("sy-search-input");
  if (searchEl) {
    searchEl.addEventListener("input", () => {
      clearTimeout(sySearchTimer);
      sySearchTimer = setTimeout(() => loadSongsByYearView(), 200);
    });
  }
}

async function loadSongsByYearView() {
  wireSongsByYearControls();
  const tbody = document.getElementById("sy-table-tbody");
  const titleEl = document.getElementById("sy-table-title");
  const subEl = document.getElementById("sy-table-sub");
  const q = document.getElementById("sy-search-input")?.value.trim() || "";
  if (!tbody) return;

  tbody.innerHTML = `<tr><td colspan="4" class="loading-cell"><div class="spinner"></div> Loading ${escapeHtml(syActivePeriod)} songs...</td></tr>`;
  try {
    const res = await fetch(`/api/songs/by-year?period=${encodeURIComponent(syActivePeriod)}&q=${encodeURIComponent(q)}&limit=100`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (titleEl) titleEl.textContent = data.label || `${syActivePeriod} Top Songs`;
    if (subEl) subEl.textContent = `${data.total} matching tracks • Spotify all-time & daily streams`;

    const items = data.items || [];
    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="4" class="loading-cell">No tracks matched your filter.</td></tr>`;
      return;
    }

    tbody.innerHTML = items.map(it => `
      <tr>
        <td class="rank-cell ${it.rank <= 3 ? 'rank-top' : ''}">#${it.rank}</td>
        <td>
          <div class="track-title" style="font-weight:700; color:var(--text-main);">${escapeHtml(it.title)}</div>
          <div class="artist-sub" style="color:var(--text-muted); font-size:0.78rem;">${escapeHtml(it.artist)}</div>
        </td>
        <td class="text-right streams-mono" style="color:var(--spotify-green); font-weight:800;">${escapeHtml(it.streams)}</td>
        <td class="text-right streams-mono" style="color:var(--color-up); font-size:0.8rem;">+${escapeHtml(it.daily)}</td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="4" class="loading-cell">Failed to load songs: ${escapeHtml(e.message)}</td></tr>`;
  }
}
