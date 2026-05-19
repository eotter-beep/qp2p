const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('qp2p', {
  pickIso: () => ipcRenderer.invoke('pick-iso'),
  listPeers: () => ipcRenderer.invoke('list-peers'),
  listVms: () => ipcRenderer.invoke('list-vms'),
  createVm: (payload) => ipcRenderer.invoke('create-vm', payload),
  bootVm: (payload) => ipcRenderer.invoke('boot-vm', payload),
});
