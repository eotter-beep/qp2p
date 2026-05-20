const { app, BrowserWindow, ipcMain, dialog } = require('electron');
const path = require('path');
const { spawn } = require('child_process');

function createWindow() {
  const win = new BrowserWindow({
    width: 1240,
    height: 820,
    backgroundColor: '#0b1020',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  win.loadFile(path.join(__dirname, 'renderer', 'index.html'));
}

app.whenReady().then(() => {
  createWindow();
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

ipcMain.handle('pick-iso', async () => {
  const r = await dialog.showOpenDialog({
    properties: ['openFile'],
    filters: [{ name: 'ISO Images', extensions: ['iso'] }, { name: 'All Files', extensions: ['*'] }],
  });
  return r.canceled || r.filePaths.length === 0 ? '' : r.filePaths[0];
});

ipcMain.handle('list-peers', async () => runPython(['p2p_vm_booster.py', 'peers', '--limit', '10']));
ipcMain.handle('list-vms', async () => runPython(['p2p_vm_booster.py', 'list', '--json']));
ipcMain.handle('create-vm', async (_evt, payload) => {
  const args = ['p2p_vm_booster.py', 'create', '--name', payload.name, '--iso', payload.iso];
  if (payload.legacy) args.push('--legacy');
  return runPython(args);
});
ipcMain.handle('boot-vm', async (_evt, payload) => runPython(['p2p_vm_booster.py', 'boot', '--vm-id', payload.vm_id]));

function runPython(args) {
  return new Promise((resolve) => {
    const proc = spawn('python3', args, { cwd: process.cwd() });
    let stdout = '';
    let stderr = '';
    proc.stdout.on('data', (d) => (stdout += d.toString()));
    proc.stderr.on('data', (d) => (stderr += d.toString()));
    proc.on('close', (code) => resolve({ code, stdout, stderr }));
  });
}
