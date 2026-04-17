/* ============================================
   KPX6B Configurator — Application Logic v2
   ============================================ */

let state = {
    connected: false,
    configLoaded: false,
    selectedIndex: null,
    selectedType: null,
    keys: [],
    keycodes: [],
    mediaKeys: [],
    mouseButtons: [],
    currentLayer: 0,
};

// ── Init ──
document.addEventListener('DOMContentLoaded', () => {
    setupKeyClicks();
    setupEncoderClicks();
    setupLayerTabs();
    setupContextMenuDismiss();
    setupPaletteButtons();
    setupExecMode();
    checkStatus();
    loadKeycodes();
});

function setupKeyClicks() {
    document.querySelectorAll('.hw-key').forEach(el => {
        el.addEventListener('click', () => selectControl(parseInt(el.dataset.index), 'key'));
    });
}

function setupEncoderClicks() {
    document.querySelectorAll('.hw-encoder').forEach(el => {
        el.addEventListener('click', () => selectControl(parseInt(el.dataset.encoder), 'encoder'));
    });
}

function setupLayerTabs() {
    document.querySelectorAll('.layer-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.layer-tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            state.currentLayer = parseInt(tab.dataset.layer);
            toast(`Layer ${state.currentLayer} selected`, 'info');
        });
    });
}

function setupContextMenuDismiss() {
    document.addEventListener('click', () => {
        document.querySelectorAll('.context-menu').forEach(m => m.classList.add('hidden'));
    });
}

function setupPaletteButtons() {
    document.querySelectorAll('.palette-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            if (state.selectedIndex === null) {
                toast('Select a key first', 'error');
                return;
            }
            handlePaletteAction(btn.dataset.action);
        });
    });
}

function setupExecMode() {
    document.querySelectorAll('input[name="exec-mode"]').forEach(radio => {
        radio.addEventListener('change', async () => {
            if (state.selectedIndex === null) return;
            const isLoop = radio.value === 'loop';
            try {
                await api('PUT', `/api/config/key/${state.selectedIndex}/exec`, { loop: isLoop });
                await loadKeys();
                updateInstructionList();
                toast(isLoop ? 'Set to LOOP' : 'Set to SINGLE', 'success');
            } catch (e) {
                toast(e.message, 'error');
            }
        });
    });
}

// ── API ──
async function api(method, path, body = null) {
    const opts = { method, headers: {} };
    if (body) {
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body);
    }
    const resp = await fetch(path, opts);
    if (!resp.ok) {
        const err = await resp.json().catch(() => ({ detail: resp.statusText }));
        throw new Error(err.detail || 'Request failed');
    }
    return resp.json();
}

async function checkStatus() {
    try {
        const data = await api('GET', '/api/device/status');
        state.connected = data.connected;
        state.configLoaded = data.config_loaded;
        updateConnectionUI();
        if (data.config_loaded) await loadKeys();
    } catch {
        state.connected = false;
        updateConnectionUI();
    }
}

async function reconnectDevice() {
    toast('Connecting & reading config...', 'info');
    try {
        await api('POST', '/api/device/reconnect');
        state.connected = true;
        state.configLoaded = true;
        updateConnectionUI();
        await loadKeys();
        toast('Connected! Config loaded.', 'success');
    } catch (e) {
        state.connected = false;
        updateConnectionUI();
        toast(e.message, 'error');
    }
}

async function downloadFromDevice() {
    toast('Reading config from device...', 'info');
    try {
        await api('POST', '/api/device/download');
        state.configLoaded = true;
        await loadKeys();
        toast('Config read from device', 'success');
    } catch (e) { toast(e.message, 'error'); }
}

async function uploadToDevice() {
    toast('Flashing to device...', 'info');
    try {
        await api('POST', '/api/device/upload');
        toast('Flashed to device!', 'success');
    } catch (e) { toast(e.message, 'error'); }
}

async function loadKeycodes() {
    try {
        const data = await api('GET', '/api/config/keycodes');
        state.keycodes = data.keyboard;
        state.mediaKeys = data.media || [];
        state.mouseButtons = data.mouse || ['left', 'middle', 'right'];
        populateKeySelect();
    } catch {}
}

async function loadKeys() {
    try {
        const data = await api('GET', '/api/config/keys');
        state.keys = data.keys;
        updateKeyGrid();
    } catch {}
}

// ── UI Updates ──
function updateConnectionUI() {
    const el = document.getElementById('connection-status');
    const info = document.getElementById('device-info');
    if (state.connected) {
        el.className = 'status-indicator connected';
        el.querySelector('.status-text').textContent = 'CONNECTED';
        info.textContent = state.configLoaded ? `Config: ${state.keys.length} keys` : 'Connected';
    } else {
        el.className = 'status-indicator disconnected';
        el.querySelector('.status-text').textContent = 'DISCONNECTED';
        info.textContent = 'No device — click Connect';
    }
}

function updateKeyGrid() {
    const keys = document.querySelectorAll('.hw-key');
    keys.forEach((el, i) => {
        const kd = state.keys[i];
        const label = el.querySelector('.key-label');
        if (kd) {
            // Shorten long names
            let displayName = kd.name;
            if (displayName.length > 8) displayName = displayName.slice(0, 7) + '…';
            label.textContent = displayName;
            el.title = `Key ${i}: ${kd.opcode_name || kd.type}: ${kd.name}`;
            // Color coding by type
            const colors = { key: '', mouse: '#ff9800', combo: '#60a5fa', layer: '#34d399' };
            el.style.borderColor = colors[kd.type] || '';
            el.style.borderStyle = kd.loop ? 'dashed' : '';
        } else {
            label.textContent = '—';
            el.style.borderColor = '';
            el.style.borderStyle = '';
        }
    });
}

function populateKeySelect() {
    const select = document.getElementById('assign-key');
    select.innerHTML = '';

    const groups = {
        'Letters': 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split(''),
        'Numbers': '0123456789'.split(''),
        'Common': ['ENTER','ESC','SPACE','TAB','BACKSPACE','DELETE'],
        'Arrows': ['UP','DOWN','LEFT','RIGHT'],
        'F-Keys': Array.from({length:24}, (_, i) => `F${i+1}`),
        'Media': state.mediaKeys,
    };

    for (const [label, keys] of Object.entries(groups)) {
        const filtered = keys.filter(k => state.keycodes.includes(k) || state.mediaKeys.includes(k));
        if (!filtered.length) continue;
        const grp = document.createElement('optgroup');
        grp.label = label;
        filtered.forEach(k => {
            const opt = document.createElement('option');
            opt.value = k; opt.textContent = k;
            grp.appendChild(opt);
        });
        select.appendChild(grp);
    }

    // Everything else
    const used = new Set(Object.values(groups).flat());
    const rest = state.keycodes.filter(k => !used.has(k));
    if (rest.length) {
        const grp = document.createElement('optgroup');
        grp.label = 'Other';
        rest.forEach(k => { const o = document.createElement('option'); o.value = k; o.textContent = k; grp.appendChild(o); });
        select.appendChild(grp);
    }
}

// ── Selection ──
function selectControl(index, type) {
    document.querySelectorAll('.hw-key, .hw-encoder').forEach(el => el.classList.remove('selected'));
    state.selectedIndex = index;
    state.selectedType = type;

    const selector = type === 'key' ? `.hw-key[data-index="${index}"]` : `.hw-encoder[data-encoder="${index}"]`;
    const el = document.querySelector(selector);
    if (el) el.classList.add('selected');

    document.getElementById('editor-empty').classList.add('hidden');
    document.getElementById('editor-content').classList.remove('hidden');

    const title = type === 'key' ? `Key ${index}` : `Encoder ${index}`;
    document.getElementById('editor-target').textContent = title;

    // Show/hide event tabs for encoders
    const eventSel = document.getElementById('event-selector');
    if (type === 'encoder') {
        eventSel.classList.remove('hidden');
        // Show only relevant tabs
        document.querySelectorAll('.event-tab').forEach(t => {
            if (type === 'encoder') {
                t.style.display = '';
            }
        });
    } else {
        eventSel.classList.add('hidden');
    }

    updateInstructionList();
    updateExecModeUI();
    syncKeyDropdown();
}

function syncKeyDropdown() {
    const kd = state.keys[state.selectedIndex];
    if (kd && kd.type === 'key') {
        const select = document.getElementById('assign-key');
        for (let i = 0; i < select.options.length; i++) {
            if (select.options[i].value === kd.name) {
                select.selectedIndex = i;
                break;
            }
        }
    }
}

function updateExecModeUI() {
    const kd = state.keys[state.selectedIndex];
    if (kd) {
        const radios = document.querySelectorAll('input[name="exec-mode"]');
        radios.forEach(r => r.checked = (r.value === 'loop') === kd.loop);
    }
}

function updateInstructionList() {
    const list = document.getElementById('instruction-list');
    const count = document.getElementById('instr-count');
    const kd = state.keys[state.selectedIndex];

    if (!kd) {
        list.innerHTML = '<div class="instruction-empty">No instructions. Use Quick Assign or the palette below.</div>';
        count.textContent = '0';
        return;
    }

    const icons = { key: '⌨', mouse: '🖱', combo: '⇧', layer: '▦' };
    const opName = kd.opcode_name || (kd.type === 'key' ? 'Key Click' : kd.type);

    let details = kd.name;
    if (kd.type === 'combo') {
        details = kd.name;  // Already formatted as Ctrl+C etc.
    }

    list.innerHTML = `
        <div class="instruction-item">
            <span class="instr-icon">${icons[kd.type] || '?'}</span>
            <span class="instr-text">${opName}: <strong>${details}</strong></span>
            ${kd.loop ? '<span style="color:var(--warning);font-size:10px;font-family:var(--font-mono);">LOOP</span>' : ''}
            <button class="instr-delete" onclick="clearKey(${state.selectedIndex})" title="Clear">✕</button>
        </div>
    `;
    count.textContent = '1';
}

// ── Actions ──
async function quickAssignKey() {
    if (state.selectedIndex === null) { toast('Select a key first', 'error'); return; }
    const keyName = document.getElementById('assign-key').value;
    if (!keyName) return;

    try {
        await api('PUT', `/api/config/key/${state.selectedIndex}`, {
            key_name: keyName, press_delay: 20, release_delay: 20, repeat: 1,
        });
        await loadKeys();
        updateInstructionList();
        updateExecModeUI();
        toast(`Key ${state.selectedIndex} → ${keyName}`, 'success');
    } catch (e) { toast(e.message, 'error'); }
}

async function applyAndUpload() {
    await quickAssignKey();
    await uploadToDevice();
}

async function clearKey(index) {
    try {
        await api('PUT', `/api/config/key/${index}`, {
            key_name: 'SPACE', press_delay: 20, release_delay: 20, repeat: 1,
        });
        await loadKeys();
        updateInstructionList();
        toast(`Key ${index} cleared`, 'info');
    } catch (e) { toast(e.message, 'error'); }
}

async function setMouseClick(index, button) {
    try {
        await api('PUT', `/api/config/key/${index}/mouse`, {
            button: button, press_delay: 20, release_delay: 20, repeat: 1,
        });
        await loadKeys();
        updateInstructionList();
        toast(`Key ${index} → Mouse ${button}`, 'success');
    } catch (e) { toast(e.message, 'error'); }
}

async function setComboKey(index, ctrl, shift, alt, keyName) {
    try {
        await api('PUT', `/api/config/key/${index}/combo`, {
            ctrl, shift, alt, key_name: keyName, delay: 20,
        });
        await loadKeys();
        updateInstructionList();
        toast(`Key ${index} → Combo set`, 'success');
    } catch (e) { toast(e.message, 'error'); }
}

// ── Palette Actions ──
function handlePaletteAction(action) {
    const idx = state.selectedIndex;
    switch (action) {
        case 'keyclick':
            openKeyboardPicker(idx);
            break;
        case 'combo':
            openComboDialog(idx);
            break;
        case 'mouse':
            openMouseDialog(idx);
            break;
        case 'delay':
        case 'media':
        case 'layer':
        case 'midi':
        case 'text':
        case 'mousemove':
        case 'rgb':
            toast(`${action} — requires encoder/bytecode support (coming soon)`, 'info');
            break;
    }
}

// ── Context Menus ──
function showKeyMenu(e, index) {
    e.preventDefault();
    e.stopPropagation();
    selectControl(index, 'key');

    const menu = document.getElementById('context-menu');
    document.getElementById('ctx-title').textContent = `KEY ${index}`;
    positionMenu(menu, e.clientX, e.clientY);
    menu.classList.remove('hidden');

    menu.querySelectorAll('.ctx-item').forEach(item => {
        item.onclick = () => {
            menu.classList.add('hidden');
            handleKeyContextAction(index, item.dataset.action);
        };
    });
}

function showEncoderMenu(e, index) {
    e.preventDefault();
    e.stopPropagation();
    selectControl(index, 'encoder');

    const menu = document.getElementById('encoder-context-menu');
    document.getElementById('enc-ctx-title').textContent = `ENCODER ${index}`;
    positionMenu(menu, e.clientX, e.clientY);
    menu.classList.remove('hidden');

    menu.querySelectorAll('.ctx-item').forEach(item => {
        item.onclick = () => {
            menu.classList.add('hidden');
            handleEncoderContextAction(index, item.dataset.action);
        };
    });
}

function positionMenu(menu, x, y) {
    menu.style.left = Math.min(x, window.innerWidth - 220) + 'px';
    menu.style.top = Math.min(y, window.innerHeight - 250) + 'px';
}

function handleKeyContextAction(index, action) {
    switch (action) {
        case 'clear': clearKey(index); break;
        case 'single': openKeyboardPicker(index); break;
        case 'combo': openComboDialog(index); break;
        case 'layerswitch': openLayerSwitchDialog(index); break;
        case 'stop': toast('Stop key — sets key to Exit Loop (coming soon)', 'info'); break;
    }
}

function handleEncoderContextAction(index, action) {
    toast(`Encoder ${index}: ${action} — encoder configuration requires pointer table mapping (coming soon)`, 'info');
}

// ── Keyboard Picker Modal ──
function openKeyboardPicker(keyIndex) {
    const modal = document.getElementById('keyboard-modal');
    const layout = document.getElementById('keyboard-layout');

    const rows = [
        ['ESC','','F1','F2','F3','F4','','F5','F6','F7','F8','','F9','F10','F11','F12'],
        ['GRAVE','1','2','3','4','5','6','7','8','9','0','MINUS','EQUAL','BACKSPACE:wide'],
        ['TAB:wide','Q','W','E','R','T','Y','U','I','O','P','LEFT_BRACKET','RIGHT_BRACKET','BACKSLASH'],
        ['CAPS_LOCK:wider','A','S','D','F','G','H','J','K','L','SEMICOLON','QUOTE','ENTER:wider'],
        ['SHIFT:widest','Z','X','C','V','B','N','M','COMMA','PERIOD','SLASH','SHIFT:widest'],
        ['SPACE:widest'],
    ];

    const displayNames = {
        'GRAVE':'`','MINUS':'-','EQUAL':'=','LEFT_BRACKET':'[','RIGHT_BRACKET':']',
        'BACKSLASH':'\\','SEMICOLON':';','QUOTE':"'",'COMMA':',','PERIOD':'.','SLASH':'/',
        'BACKSPACE':'⌫','TAB':'Tab','CAPS_LOCK':'Caps','ENTER':'↵','SHIFT':'Shift',
        'SPACE':'Space','ESC':'Esc',
    };

    layout.innerHTML = '';
    rows.forEach(row => {
        const rowDiv = document.createElement('div');
        rowDiv.className = 'kb-row';
        row.forEach(k => {
            if (!k) { const s = document.createElement('div'); s.style.width = '8px'; rowDiv.appendChild(s); return; }
            const [keyName, size] = k.split(':');
            const btn = document.createElement('button');
            btn.className = 'kb-key' + (size ? ` ${size}` : '');
            btn.textContent = displayNames[keyName] || keyName;
            btn.onclick = async () => {
                try {
                    await api('PUT', `/api/config/key/${keyIndex}`, { key_name: keyName, press_delay: 20, release_delay: 20, repeat: 1 });
                    await loadKeys();
                    updateInstructionList();
                    closeModal('keyboard-modal');
                    toast(`Key ${keyIndex} → ${keyName}`, 'success');
                } catch (e) { toast(e.message, 'error'); }
            };
            rowDiv.appendChild(btn);
        });
        layout.appendChild(rowDiv);
    });
    modal.classList.remove('hidden');
}

// ── Combo Key Dialog ──
function openComboDialog(keyIndex) {
    // Create a temporary modal for combo key configuration
    let modal = document.getElementById('combo-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'combo-modal';
        modal.className = 'modal hidden';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="closeModal('combo-modal')"></div>
            <div class="modal-content">
                <div class="modal-header">
                    <h3>Combo Key</h3>
                    <button class="modal-close" onclick="closeModal('combo-modal')">✕</button>
                </div>
                <div class="modal-body">
                    <div style="display:flex;flex-direction:column;gap:12px;">
                        <div style="display:flex;gap:16px;align-items:center;">
                            <label class="radio-label"><input type="checkbox" id="combo-ctrl"> Ctrl</label>
                            <label class="radio-label"><input type="checkbox" id="combo-shift"> Shift</label>
                            <label class="radio-label"><input type="checkbox" id="combo-alt"> Alt</label>
                        </div>
                        <div style="display:flex;align-items:center;gap:8px;">
                            <span style="color:var(--text-muted);font-size:13px;">+</span>
                            <select id="combo-key" class="input-field" style="flex:1;"></select>
                        </div>
                        <button class="btn btn-full btn-primary" id="combo-apply">Apply Combo</button>
                    </div>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    // Populate key selector
    const sel = document.getElementById('combo-key');
    sel.innerHTML = '';
    state.keycodes.forEach(k => {
        const o = document.createElement('option'); o.value = k; o.textContent = k; sel.appendChild(o);
    });

    // Pre-fill from current assignment
    const kd = state.keys[keyIndex];
    if (kd && kd.type === 'combo') {
        document.getElementById('combo-ctrl').checked = kd.ctrl;
        document.getElementById('combo-shift').checked = kd.shift;
        document.getElementById('combo-alt').checked = kd.alt;
        sel.value = name_from_code(kd.key1);
    } else {
        document.getElementById('combo-ctrl').checked = true;
        document.getElementById('combo-shift').checked = false;
        document.getElementById('combo-alt').checked = false;
        sel.value = 'C';
    }

    document.getElementById('combo-apply').onclick = async () => {
        const ctrl = document.getElementById('combo-ctrl').checked;
        const shift = document.getElementById('combo-shift').checked;
        const alt = document.getElementById('combo-alt').checked;
        const keyName = document.getElementById('combo-key').value;
        await setComboKey(keyIndex, ctrl, shift, alt, keyName);
        closeModal('combo-modal');
    };

    modal.classList.remove('hidden');
}

function name_from_code(code) {
    // Try to find in keycodes
    for (const k of state.keycodes) {
        if (k === code) return k;
    }
    return 'C';
}

// ── Mouse Click Dialog ──
function openMouseDialog(keyIndex) {
    let modal = document.getElementById('mouse-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'mouse-modal';
        modal.className = 'modal hidden';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="closeModal('mouse-modal')"></div>
            <div class="modal-content">
                <div class="modal-header">
                    <h3>Mouse Click</h3>
                    <button class="modal-close" onclick="closeModal('mouse-modal')">✕</button>
                </div>
                <div class="modal-body">
                    <div style="display:flex;flex-direction:column;gap:12px;">
                        <div style="display:flex;gap:8px;">
                            <button class="btn btn-outline" style="flex:1;" onclick="setMouseAndClose(${keyIndex},'left')">🖱 Left Click</button>
                            <button class="btn btn-outline" style="flex:1;" onclick="setMouseAndClose(${keyIndex},'middle')">🖱 Middle Click</button>
                            <button class="btn btn-outline" style="flex:1;" onclick="setMouseAndClose(${keyIndex},'right')">🖱 Right Click</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    } else {
        // Update button handlers for new index
        modal.querySelector('.modal-body').innerHTML = `
            <div style="display:flex;flex-direction:column;gap:12px;">
                <div style="display:flex;gap:8px;">
                    <button class="btn btn-outline" style="flex:1;" onclick="setMouseAndClose(${keyIndex},'left')">🖱 Left Click</button>
                    <button class="btn btn-outline" style="flex:1;" onclick="setMouseAndClose(${keyIndex},'middle')">🖱 Middle Click</button>
                    <button class="btn btn-outline" style="flex:1;" onclick="setMouseAndClose(${keyIndex},'right')">🖱 Right Click</button>
                </div>
            </div>
        `;
    }
    modal.classList.remove('hidden');
}

async function setMouseAndClose(index, button) {
    await setMouseClick(index, button);
    closeModal('mouse-modal');
}

// ── Layer Switch Dialog ──
function openLayerSwitchDialog(keyIndex) {
    let modal = document.getElementById('layer-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'layer-modal';
        modal.className = 'modal hidden';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="closeModal('layer-modal')"></div>
            <div class="modal-content">
                <div class="modal-header">
                    <h3>Layer Switch</h3>
                    <button class="modal-close" onclick="closeModal('layer-modal')">✕</button>
                </div>
                <div class="modal-body">
                    <p style="color:var(--text-secondary);font-size:12px;margin-bottom:12px;">Layer switch requires bytecode insertion (coming soon). Use the Windows app for now.</p>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }
    modal.classList.remove('hidden');
}

// ── RGB Modal ──
function openRGBModal() {
    const modal = document.getElementById('rgb-modal');
    const grid = modal.querySelector('.rgb-grid');

    grid.innerHTML = '';
    for (let i = 0; i < 12; i++) {
        const swatch = document.createElement('div');
        swatch.className = 'rgb-swatch';
        swatch.textContent = `K${i}`;
        const hue = (i * 30) % 360;
        swatch.style.background = `hsl(${hue}, 70%, 40%)`;
        swatch.onclick = () => {
            grid.querySelectorAll('.rgb-swatch').forEach(s => s.classList.remove('selected'));
            swatch.classList.add('selected');
        };
        grid.appendChild(swatch);
    }

    // Setup RGB layer tabs
    modal.querySelectorAll('.rgb-tab').forEach(tab => {
        tab.onclick = () => {
            modal.querySelectorAll('.rgb-tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            toast(`RGB Layer ${tab.dataset.layer} — RGB write requires backend support (coming soon)`, 'info');
        };
    });

    modal.classList.remove('hidden');
}

// ── Modals ──
function closeModal(id) {
    const modal = document.getElementById(id);
    if (modal) modal.classList.add('hidden');
}

// ── Toast ──
function toast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => { el.classList.add('fadeout'); setTimeout(() => el.remove(), 300); }, 3000);
}
