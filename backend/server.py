from flask import Flask, jsonify, request
from flask_cors import CORS
import threading
import os
import sys
import logging

# Setup basic logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Ensure the app directory is on path so imports work
sys.path.append(os.path.dirname(__file__))

try:
    from midi_controller import MidiController
    logger.info("MIDI controller imported successfully")
except Exception as e:
    logger.error(f"Failed to import MIDI controller: {e}")
    raise

app = Flask(__name__)
# Configure CORS explicitly
CORS(app, resources={
    r"/*": {
        "origins": ["http://localhost:*", "file://*"],
        "methods": ["GET", "POST", "OPTIONS"],
        "allow_headers": ["Content-Type"]
    }
})

try:
    mc = MidiController()
    logger.info("MIDI controller initialized")
except Exception as e:
    logger.error(f"Failed to initialize MIDI controller: {e}")
    raise

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy', 'python_path': sys.executable})

@app.route('/ports', methods=['GET'])
def list_ports():
    try:
        return jsonify({'ports': mc.list_output_ports()})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/port_status', methods=['GET'])
def get_port_status():
    try:
        is_connected = mc.get_active_port() is not None
        return jsonify({
            'connected': is_connected,
            'port': mc.get_active_port() if is_connected else None
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/open_port', methods=['POST'])
def open_port():
    data = request.get_json() or {}
    port = data.get('port')
    try:
        name = mc.open_port(port)
        return jsonify({'port': name})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/progressions', methods=['GET'])
def progressions():
    try:
        return jsonify({'progressions': mc.list_progressions()})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/play', methods=['POST'])
def play():
    data = request.get_json() or {}
    name = data.get('progression')  # Changed from 'name' to match frontend
    tempo = data.get('tempo', 120)
    loops = data.get('loops', 1)
    
    logger.info(f"Play request received - progression: {name}, tempo: {tempo}, loops: {loops}")
    
    try:
        # Validate progression
        if not name or name not in mc.list_progressions():
            logger.error(f"Invalid progression name: {name}")
            return jsonify({'error': f'Invalid progression: {name}'}), 400
        
        # Validate port connection
        if not mc.get_active_port():
            logger.error("No MIDI port connected")
            return jsonify({'error': 'No MIDI port connected. Please connect a port first.'}), 400
            
        # Start playback
        mc.start_progression(name, tempo=int(tempo), loops=int(loops))
        logger.info(f"Started playing progression: {name}")
        return jsonify({'status': 'playing', 'name': name})
    except Exception as e:
        logger.error(f"Error during playback: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@app.route('/stop', methods=['POST'])
def stop():
    try:
        mc.stop()
        return jsonify({'status': 'stopped'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    # Allow setting of port via env var for convenience
    port = int(os.environ.get('MIDI_BACKEND_PORT', 5000))
    host = os.environ.get('MIDI_BACKEND_HOST', '127.0.0.1')
    
    logger.info(f"Starting MIDI backend on http://{host}:{port}")
    logger.info(f"Using Python: {sys.executable}")
    logger.info(f"Available MIDI ports: {mc.list_output_ports()}")
    
    # Run Flask development server with better error handling
    try:
        app.run(
            host=host,
            port=port,
            debug=False,  # Disable debug mode when running under Electron
            use_reloader=False  # Disable reloader when running under Electron
        )
    except Exception as e:
        logger.error(f"Failed to start Flask server: {e}")
        raise
