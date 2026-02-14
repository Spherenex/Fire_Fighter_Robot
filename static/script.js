let currentMode = "M";
let sprayActive = false;
let popupShown = false;

// =======================
// GOOGLE MAP
// =======================
let map, marker;

function initMap() {
  try {
    const start = { lat: 12.9716, lng: 77.5946 };

    map = new google.maps.Map(document.getElementById("map"), {
      center: start,
      zoom: 15,
      mapTypeControl: false,
      streetViewControl: false,
      fullscreenControl: false,
      zoomControl: true,
      styles: [
        {
          featureType: "poi",
          elementType: "labels",
          stylers: [{ visibility: "on" }]
        }
      ]
    });

    // Create custom red marker
    marker = new google.maps.Marker({
      position: start,
      map,
      title: "Fire Fighter Robot Location",
      icon: {
        path: google.maps.SymbolPath.CIRCLE,
        scale: 8,
        fillColor: '#ea4335',
        fillOpacity: 1,
        strokeColor: 'white',
        strokeWeight: 2
      }
    });

    // Update the "View larger map" link
    updateViewLargerMapLink(start.lat, start.lng);
    console.log('Google Maps initialized successfully');
  } catch (error) {
    console.error('Error initializing Google Maps:', error);
    // Fallback when maps fail
    const mapElement = document.getElementById('map');
    if (mapElement) {
      mapElement.innerHTML = '<div style="display: flex; align-items: center; justify-content: center; height: 350px; background: #f0f0f0; color: #666; border-radius: 8px;">Map unavailable - GPS coordinates will be shown above</div>';
    }
  }
}

function updateMapLocation(lat, lng) {
  try {
    // Update GPS display
    const latEl = document.getElementById('gps-lat');
    const lngEl = document.getElementById('gps-lng');
    
    if (latEl) latEl.textContent = lat;
    if (lngEl) lngEl.textContent = lng;
    
    // Update map if available
    if (map && marker && typeof google !== 'undefined') {
      const newPosition = { lat: parseFloat(lat), lng: parseFloat(lng) };
      map.setCenter(newPosition);
      marker.setPosition(newPosition);
      updateViewLargerMapLink(lat, lng);
    }
  } catch (error) {
    console.error('Error updating map location:', error);
  }
}

function updateViewLargerMapLink(lat, lng) {
  try {
    const viewMapLink = document.getElementById('view-larger-map');
    if (viewMapLink) {
      viewMapLink.href = `https://www.google.com/maps?q=${lat},${lng}`;
    }
  } catch (error) {
    console.error('Error updating map link:', error);
  }
}

// =======================
// HELPERS
// =======================
async function apiGet(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url} failed`);
  return r.json();
}

function setConnection(ok) {
  const pill = document.getElementById("connection-status");
  const fb = document.getElementById("firebase-status");

  if (ok) {
    pill.innerHTML = '<i class="fas fa-circle"></i><span>Connected</span>';
    pill.style.borderColor = "rgba(34,197,94,.35)";
    pill.style.color = "#e5e7eb";
    fb.textContent = "Connected";
  } else {
    pill.innerHTML = '<i class="fas fa-circle"></i><span>Disconnected</span>';
    pill.style.borderColor = "rgba(239,68,68,.35)";
    pill.style.color = "#e5e7eb";
    fb.textContent = "Disconnected";
  }
}

function updateFireUI(fire) {
  const fireStatus = document.getElementById("fire-status");
  const fireAlert = document.getElementById("fire-alert");

  if (fire) {
    fireStatus.textContent = "FIRE DETECTED";
    fireStatus.className = "badge danger";
    fireAlert.classList.add("active");

    if (!popupShown) {
      showFirePopup();
      popupShown = true;
    }
  } else {
    fireStatus.textContent = "No Fire";
    fireStatus.className = "badge ok";
    fireAlert.classList.remove("active");
    popupShown = false;
  }
}

function updateSprayUI(spray) {
  const sprayStatus = document.getElementById("spray-status");
  const sprayBtn = document.getElementById("spray-btn");

  if (spray) {
    sprayStatus.textContent = "Spray ON";
    sprayStatus.className = "badge warn";
    sprayBtn.classList.add("active");
    sprayBtn.innerHTML = '<i class="fas fa-spray-can"></i> Deactivate Spray';
  } else {
    sprayStatus.textContent = "Spray Off";
    sprayStatus.className = "badge";
    sprayBtn.classList.remove("active");
    sprayBtn.innerHTML = '<i class="fas fa-spray-can"></i> Activate Spray';
  }
}

function updateModeUI(mode) {
  const manualBtn = document.getElementById("manual-btn");
  const autoBtn = document.getElementById("auto-btn");
  const modeText = document.getElementById("current-mode");

  if (mode === "M") {
    modeText.textContent = "Manual";
    manualBtn.classList.add("active");
    autoBtn.classList.remove("active");
  } else {
    modeText.textContent = "Auto";
    manualBtn.classList.remove("active");
    autoBtn.classList.add("active");
  }
}

function updateDirectionUI(d) {
  const map = { F: "FORWARD", B: "BACKWARD", L: "LEFT", R: "RIGHT", S: "STOP" };
  document.getElementById("direction-indicator").textContent = map[d] || d;
}

function updateObstacleUI(val) {
  document.getElementById("obstacle-status").textContent =
    val === undefined || val === null ? "--" : String(val);
}

function updateMapGPS(gps) {
  if (!gps || typeof gps.lat !== "number" || typeof gps.lng !== "number") return;

  document.getElementById("gps-lat").textContent = gps.lat.toFixed(6);
  document.getElementById("gps-lng").textContent = gps.lng.toFixed(6);

  if (map && marker) {
    const pos = { lat: gps.lat, lng: gps.lng };
    marker.setPosition(pos);
    map.setCenter(pos);
  }
}

function addLog(message) {
  const t = new Date().toLocaleTimeString("en-GB");
  const logContainer = document.getElementById("log-container");
  
  if (logContainer) {
    const logItem = document.createElement("div");
    logItem.className = "log-item";
    logItem.innerHTML = `<span class="t">${t}</span><span class="m">${message}</span>`;
    
    logContainer.insertBefore(logItem, logContainer.firstChild);
    
    // Keep only last 50 entries
    const items = logContainer.querySelectorAll('.log-item');
    if (items.length > 50) {
      logContainer.removeChild(items[items.length - 1]);
    }
  }
}

// =======================\n// CONTROL FUNCTIONS\n// =======================

async function toggleSpray() {
  try {
    const newState = sprayActive ? "off" : "on";
    const response = await apiGet(`/spray/${newState}`);
    if (response.success) {
      sprayActive = response.spray === 1;
      updateSprayUI(sprayActive);
      addLog(`Spray system ${newState.toUpperCase()}`);
    } else {
      console.error('Spray toggle failed:', response.error);
      addLog('Spray toggle failed');
    }
  } catch (e) {
    console.error('Spray control error:', e);
    addLog('Spray control error');
  }
}

async function setMode(mode) {
  try {
    const response = await apiGet(`/mode/${mode}`);
    if (response.success) {
      currentMode = response.mode;
      updateModeUI(currentMode);
      const modeName = mode === "A" ? "Automatic" : "Manual";
      addLog(`Mode switched to ${modeName}`);
    } else {
      console.error('Mode switch failed:', response.error);
      addLog('Mode switch failed');
    }
  } catch (e) {
    console.error('Mode control error:', e);
    addLog('Mode control error');
  }
}

async function move(direction) {
  if (currentMode === "A") {
    addLog("Manual control disabled in auto mode");
    return;
  }
  
  try {
    const response = await apiGet(`/move/${direction}`);
    if (response.success) {
      addLog(`Movement: ${direction.toUpperCase()}`);
    } else {
      console.error('Movement failed:', response.error);
      addLog(`Movement failed: ${direction}`);
    }
  } catch (e) {
    console.error('Movement control error:', e);
    addLog(`Movement error: ${direction}`);
  }
}

// =======================
// POPUP
// =======================
function showFirePopup() {
  document.getElementById("popup-overlay").classList.add("active");
  playAlertSound();
}

function closePopup() {
  document.getElementById("popup-overlay").classList.remove("active");
}

function activateEmergency() {
  // Activate spray and close popup
  if (!sprayActive) {
    toggleSpray();
  }
  closePopup();
}

function playAlertSound() {
  try {
    const audioContext = new (window.AudioContext || window.webkitAudioContext)();
    const osc = audioContext.createOscillator();
    const gain = audioContext.createGain();

    osc.connect(gain);
    gain.connect(audioContext.destination);

    osc.frequency.value = 850;
    osc.type = "sine";

    gain.gain.setValueAtTime(0.25, audioContext.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.5);

    osc.start(audioContext.currentTime);
    osc.stop(audioContext.currentTime + 0.5);
  } catch {}
}

// =======================
// DATA FETCHING
// =======================
async function fetchData() {
  try {
    const data = await apiGet("/data");
    
    setConnection(true);
    updateFireUI(data.fire || false);
    updateSprayUI(data.spray || false);
    updateObstacleUI(data.obstacle || false);
    updateModeUI(data.mode || "M");
    updateDirectionUI(data.direction);
    
    // Update GPS if available
    if (data.lat && data.lng) {
      updateMapLocation(data.lat, data.lng);
    }
    
    // Update global state
    sprayActive = data.spray || false;
    currentMode = data.mode || "M";
    
  } catch (e) {
    console.error("Data fetch failed:", e);
    setConnection(false);
  }
}

function updateLogs() {
  fetch("/api/logs")
    .then((r) => r.json())
    .then((logs) => {
      const el = document.getElementById("log-container");
      if (!Array.isArray(logs)) return;

      el.innerHTML = logs
        .map(
          (x) => `
        <div class="log-item">
          <span class="t">${x.time}</span>
          <span class="m">${x.direction}</span>
        </div>
      `
        )
        .join("");
    })
    .catch(() => {});
}

// =======================
// INITIALIZATION
// =======================
document.addEventListener("DOMContentLoaded", () => {
  console.log('DOM Content Loaded - initializing...');
  
  // Start data polling
  fetchData();
  setInterval(fetchData, 2000);
  
  // Button event listeners with debugging
  const autoBtn = document.getElementById("auto-btn");
  const manualBtn = document.getElementById("manual-btn");
  const sprayBtn = document.getElementById("spray-btn");
  
  console.log('Buttons found:', { autoBtn, manualBtn, sprayBtn });
  
  if (autoBtn) autoBtn.addEventListener("click", () => {
    console.log('Auto button clicked');
    setMode("A");
  });
  
  if (manualBtn) manualBtn.addEventListener("click", () => {
    console.log('Manual button clicked'); 
    setMode("M");
  });
  
  if (sprayBtn) sprayBtn.addEventListener("click", () => {
    console.log('Spray button clicked');
    toggleSpray();
  });
  
  // Movement buttons
  const forwardBtn = document.getElementById("forward-btn");
  const backwardBtn = document.getElementById("backward-btn");
  const leftBtn = document.getElementById("left-btn");
  const rightBtn = document.getElementById("right-btn");
  const stopBtn = document.getElementById("stop-btn");
  
  if (forwardBtn) forwardBtn.addEventListener("click", () => move("forward"));
  if (backwardBtn) backwardBtn.addEventListener("click", () => move("backward"));
  if (leftBtn) leftBtn.addEventListener("click", () => move("left"));
  if (rightBtn) rightBtn.addEventListener("click", () => move("right"));
  if (stopBtn) stopBtn.addEventListener("click", () => move("stop"));
  
  addLog("Fire detection system initialized");
  console.log('Initialization complete');
});

// =======================
// KEYBOARD CONTROLS
// =======================
document.addEventListener("keydown", (e) => {
  if (currentMode === "A") return;
  
  switch (e.key.toLowerCase()) {
    case "w": case "arrowup": move("forward"); break;
    case "s": case "arrowdown": move("backward"); break;
    case "a": case "arrowleft": move("left"); break;
    case "d": case "arrowright": move("right"); break;
    case " ": 
      e.preventDefault(); 
      move("stop"); 
      break;
  }
});
