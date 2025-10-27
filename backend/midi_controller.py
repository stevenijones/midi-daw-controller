import mido
import time
import threading

# Re-using chords3.py logic but wrapped into a class and non-blocking playback
chord_map = {
    'I': [60, 64, 67],
    'ii': [62, 65, 69],
    'iii': [64, 67, 71],
    'IV': [65, 69, 72],
    'V': [67, 71, 74],
    'vi': [69, 72, 76],
    'vii°': [71, 74, 77]
}

progressions = {
    'Classic Pop': ['I', 'IV', 'V', 'vi', 'IV'],
    'Jazz Turnaround': ['ii', 'V', 'I', 'vi', 'IV'],
    'Sad Ballad': ['vi', 'IV', 'I', 'V', 'ii']
}

class MidiController:
    def __init__(self, port_name=None):
        self.port_name = port_name
        self.outport = None
        self.play_thread = None
        self.stop_event = threading.Event()
        self._lock = threading.Lock()
        self._active_port = None

    def list_output_ports(self):
        return mido.get_output_names()

    def get_active_port(self):
        """Get the name of the currently active MIDI port"""
        return self._active_port if self.outport else None

    def open_port(self, port_name=None):
        with self._lock:
            print(f"Opening MIDI port: {port_name if port_name else 'default'}")
            if port_name:
                self.port_name = port_name
            
            # Close existing port if any
            if self.outport:
                try:
                    print(f"Closing existing port: {self.outport}")
                    self.outport.close()
                except Exception as e:
                    print(f"Error closing port: {e}")
                self.outport = None
                self._active_port = None
            
            try:
                # Try to open specified port
                if self.port_name:
                    print(f"Attempting to open port: {self.port_name}")
                    self.outport = mido.open_output(self.port_name)
                    print(f"Successfully opened port: {self.port_name}")
                    self._active_port = self.port_name
                else:
                    # Open default (first) port
                    names = self.list_output_ports()
                    if not names:
                        raise RuntimeError('No MIDI output ports found')
                    self.port_name = names[0]
                    print(f"No port specified, using first available: {self.port_name}")
                    self.outport = mido.open_output(self.port_name)
                    self._active_port = self.port_name
                
                return self.port_name
                
            except Exception as e:
                print(f"Error opening MIDI port {self.port_name}: {e}")
                # Reset port name if opening failed
                self.port_name = None
                self.outport = None
                self._active_port = None
                raise RuntimeError(f"Failed to open MIDI port {port_name}: {e}")

    def _send_note_on(self, note, velocity=100):
        if self.outport:
            self.outport.send(mido.Message('note_on', note=note, velocity=velocity))

    def _send_note_off(self, note, velocity=100):
        if self.outport:
            self.outport.send(mido.Message('note_off', note=note, velocity=velocity))

    def play_chord(self, notes, duration=3):
        for note in notes:
            self._send_note_on(note)
        # sleep is interruptible using the stop_event wait
        finished = self.stop_event.wait(timeout=duration)
        for note in notes:
            self._send_note_off(note)
        return finished

    def _play_loop(self, prog, tempo=120, loops=1):
        # tempo in BPM -> seconds per beat = 60/tempo
        beat = 60.0 / tempo
        # choose durations: default 4 beats per chord (i.e., 4/4 bar)
        base_duration = beat * 4
        try:
            for _ in range(loops):
                for i, chord_name in enumerate(prog):
                    if self.stop_event.is_set():
                        return
                    # for last two chords play half duration as in chords3.py
                    duration = base_duration if i < len(prog) - 2 else base_duration / 2
                    notes = chord_map.get(chord_name, [])
                    self.play_chord(notes, duration=duration)
                    # tiny gap between chords
                    if self.stop_event.wait(timeout=0.1):
                        return
        except Exception as e:
            print('Playback error:', e)

    def start_progression(self, progression_name, tempo=120, loops=1, port_name=None):
        with self._lock:
            if self.play_thread and self.play_thread.is_alive():
                raise RuntimeError('Already playing')
            if port_name:
                self.open_port(port_name)
            elif not self.outport:
                self.open_port()
            prog = progressions.get(progression_name)
            if not prog:
                raise ValueError('Unknown progression')
            self.stop_event.clear()
            self.play_thread = threading.Thread(target=self._play_loop, args=(prog, tempo, loops), daemon=True)
            self.play_thread.start()
            return True

    def stop(self):
        self.stop_event.set()
        if self.play_thread:
            self.play_thread.join(timeout=1.0)
        # send note_off for safety
        try:
            # this is just a safety sweep across chord_map notes
            notes = set(n for notes in chord_map.values() for n in notes)
            for note in notes:
                try:
                    self._send_note_off(note)
                except Exception:
                    pass
        except Exception:
            pass
        return True

    def list_progressions(self):
        return list(progressions.keys())

    def get_progression(self, name):
        return progressions.get(name)
