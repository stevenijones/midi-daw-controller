const { contextBridge } = require('electron')

// No privileged APIs needed for now. We expose a small version for future expansion.
contextBridge.exposeInMainWorld('electronAPI', {
  ping: () => 'pong'
})
