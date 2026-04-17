let selectedKeyIndex = null;
let keyData = [];
let keycodeList = [];

async function init() {
    await checkStatus();
    await loadKeycodes();
    await loadKeys();
}

async function checkStatus() {
    try {
        const resp = await fetch('/api/device/status');
        const data = await resp.json();
        const el = document.getElementById('status');
        if (data.connected) {
            el.textContent = 'Connected';
            el.className = 'connected';
        } else {
            el.textContent = 'Disconnected';
            el.className = 'disconnected';
        }
    } catch (e) {
        document.getElementById('status').textContent = 'Error';
        document.getElementById('status').className = 'disconnected';
    }
}

async function reconnect() {
    try {
        const resp = await fetch('/api/device/reconnect', { method: 'POST' });
        if (resp.ok) {
            toast('Connected!', 'success');
            await checkStatus();
            await loadKeys();
        } else {
            const err = await resp.json();
            toast(err.detail || 'Failed to connect', 'error');
        }
    } catch (e) {
        toast('Connection error', 'error');
    }
}

async function loadKeycodes() {
    try {
        const resp = await fetch('/api/config/keycodes');
        const data = await resp.json();
        keycodeList = data.keyboard;
        const select = document.getElementById('key-select');
        select.innerHTML = '';
        for (const key of keycodeList) {
            const opt = document.createElement('option');
            opt.value = key;
            opt.textContent = key;
            select.appendChild(opt);
        }
    } catch (e) {
        console.error('Failed to load keycodes', e);
    }
}

async function loadKeys() {
    try {
        const resp = await fetch('/api/config/keys');
        const data = await resp.json();
        keyData = data.keys;
        updateKeyGrid();
    } catch (e) {
        console.error('Failed to load keys', e);
    }
}

function updateKeyGrid() {
    const keyElements = document.querySelectorAll('.key');
    keyElements.forEach((el, i) => {
        const kd = keyData[i];
        if (kd) {
            el.textContent = kd.name;
            el.title = `Key ${i}: ${kd.name} (${kd.type})`;
            if (kd.type === 'mouse') {
                el.style.borderColor = '#ff9800';
            }
        } else {
            el.textContent = `Key ${i}`;
        }
    });
}

function selectKey(index) {
    // Deselect previous
    document.querySelectorAll('.key').forEach(el => el.classList.remove('selected'));

    selectedKeyIndex = index;
    const el = document.querySelectorAll('.key')[index];
    if (el) el.classList.add('selected');

    const kd = keyData[index];
    document.getElementById('editor-title').textContent = `Key ${index}`;
    document.getElementById('editor-content').style.display = 'block';

    if (kd) {
        document.getElementById('action-type').value = kd.type;
        if (kd.type === 'key') {
            const select = document.getElementById('key-select');
            // Try to find the key name in the dropdown
            for (let i = 0; i < select.options.length; i++) {
                if (select.options[i].value === kd.name) {
                    select.selectedIndex = i;
                    break;
                }
            }
        }
    }
}

async function applyKey() {
    if (selectedKeyIndex === null) return;

    const keyName = document.getElementById('key-select').value;
    const pressDelay = parseInt(document.getElementById('press-delay').value) || 20;
    const releaseDelay = parseInt(document.getElementById('release-delay').value) || 20;
    const repeat = parseInt(document.getElementById('repeat-count').value) || 1;

    try {
        const resp = await fetch(`/api/config/key/${selectedKeyIndex}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                key_name: keyName,
                press_delay: pressDelay,
                release_delay: releaseDelay,
                repeat: repeat
            })
        });

        if (resp.ok) {
            toast(`Key ${selectedKeyIndex} set to ${keyName}`, 'success');
            await loadKeys();
        } else {
            const err = await resp.json();
            toast(err.detail || 'Failed', 'error');
        }
    } catch (e) {
        toast('Error: ' + e.message, 'error');
    }
}

async function applyAndUpload() {
    await applyKey();
    await uploadToDevice();
}

async function uploadToDevice() {
    try {
        const resp = await fetch('/api/device/upload', { method: 'POST' });
        if (resp.ok) {
            toast('Uploaded to device!', 'success');
        } else {
            const err = await resp.json();
            toast(err.detail || 'Upload failed', 'error');
        }
    } catch (e) {
        toast('Upload error: ' + e.message, 'error');
    }
}

async function downloadFromDevice() {
    try {
        const resp = await fetch('/api/device/download', { method: 'POST' });
        if (resp.ok) {
            toast('Downloaded from device!', 'success');
            await loadKeys();
        } else {
            const err = await resp.json();
            toast(err.detail || 'Download failed', 'error');
        }
    } catch (e) {
        toast('Download error: ' + e.message, 'error');
    }
}

function toast(message, type) {
    const el = document.getElementById('toast');
    el.textContent = message;
    el.className = type;
    setTimeout(() => { el.className = 'hidden'; }, 3000);
}

// Set up click handlers
document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.key').forEach((el, i) => {
        el.addEventListener('click', () => selectKey(i));
    });
    init();
});
