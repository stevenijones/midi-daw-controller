const { app, BrowserWindow, dialog } = require('electron')
const path = require('path')
const { spawn } = require('child_process')

let backendProc = null

function startBackend() {
  return new Promise((resolve, reject) => {
    // spawn python backend; prefer a venv python if present, otherwise fall back to 'python'
    const script = path.join(__dirname, 'backend', 'server.py')

    // Candidate python executables to try (most specific first)
    const candidates = []
    // Allow explicit override via env
    if (process.env.PYTHON_EXE) candidates.push(process.env.PYTHON_EXE)
    if (process.env.PYTHON) candidates.push(process.env.PYTHON)

    // Common venv locations relative to this app
    // 1) parent workspace .venv (e.g., ../.venv/Scripts/python.exe)
    candidates.push(path.join(__dirname, '..', '.venv', 'Scripts', 'python.exe'))
    // 2) local .venv inside this folder
    candidates.push(path.join(__dirname, '.venv', 'Scripts', 'python.exe'))
    // 3) fallback to plain 'python'
    candidates.push('python')

    // Pick the first candidate that exists (for absolute paths). If candidate is just 'python', use it.
    const fs = require('fs')
    let pythonCmd = 'python'
    let foundPython = false
    for (const c of candidates) {
      try {
        if (c === 'python') { pythonCmd = 'python'; foundPython = true; break }
        // if c is an absolute/relative path, check exists
        if (fs.existsSync(c)) { pythonCmd = c; foundPython = true; break }
      } catch (e) {
        console.warn(`Error checking python path ${c}:`, e)
      }
    }

    if (!foundPython) {
      const err = new Error('No Python interpreter found')
      console.error(err)
      reject(err)
      return
    }

    console.log(`Starting backend with python: ${pythonCmd}`)
    console.log(`Script path: ${script}`)
    console.log(`Working dir: ${__dirname}`)

    // Check if backend server.py exists
    if (!fs.existsSync(script)) {
      const err = new Error(`Backend script not found: ${script}`)
      console.error(err)
      reject(err)
      return
    }

    // Launch with -u for unbuffered output
    backendProc = spawn(pythonCmd, ['-u', script], { 
      cwd: __dirname,
      env: {
        ...process.env,
        PYTHONUNBUFFERED: '1'
      }
    })

    let started = false
    const timeout = setTimeout(() => {
      if (!started) {
        const err = new Error('Backend failed to start within 10 seconds')
        console.error(err)
        reject(err)
      }
    }, 10000)

    backendProc.stdout.on('data', (data) => {
      const msg = data.toString()
      console.log(`[backend] ${msg}`)
      // Look for Flask server running message
      if (msg.includes('Running on http://127.0.0.1:5000')) {
        started = true
        clearTimeout(timeout)
        // Wait a brief moment for the server to be ready
        setTimeout(() => resolve(), 500)
      }
    })

    backendProc.stderr.on('data', (data) => {
      const msg = data.toString()
      console.error(`[backend ERROR] ${msg}`)
      // Check for Flask startup in stderr too (Flask logs there)
      if (msg.includes('Running on http://127.0.0.1:5000')) {
        started = true
        clearTimeout(timeout)
        setTimeout(() => resolve(), 500)
      }
      // Common Python errors to check
      if (msg.includes('ModuleNotFoundError') || msg.includes('ImportError')) {
        console.error('Python module missing - did you install requirements.txt?')
      }
    })

    backendProc.on('error', (err) => {
      console.error('Failed to start backend:', err)
      reject(err)
    })

    backendProc.on('close', (code) => {
      console.log(`Backend exited with code ${code}`)
      if (!started) {
        reject(new Error(`Backend failed to start (exit code ${code})`))
      }
      backendProc = null
    })
  })
}

function stopBackend() {
  if (backendProc) {
    backendProc.kill()
    backendProc = null
  }
}

function createWindow () {
  const win = new BrowserWindow({
    width: 900,
    height: 600,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    }
  })

  win.loadFile(path.join('src', 'renderer', 'index.html'))
}

// Log any uncaught errors
process.on('uncaughtException', (err) => {
  console.error('Uncaught exception:', err)
  dialog.showErrorBox('Error', `Uncaught exception: ${err.message}`)
})

console.log('Starting application...')
console.log('App path:', app.getAppPath())
console.log('Working directory:', process.cwd())

app.whenReady().then(async () => {
  console.log('Electron app ready, starting backend...')
  try {
    await startBackend()
    console.log('Backend started successfully')
    createWindow()
  } catch (err) {
    console.error('Failed to start application:', err)
    dialog.showErrorBox(
      'Startup Error',
      `Failed to start backend server:\n${err.message}\n\nCheck the console for more details.`
    )
    app.quit()
  }

  app.on('activate', function () {
    if (BrowserWindow.getAllWindows().length === 0) createWindow()
  })
})

app.on('before-quit', () => {
  stopBackend()
})
