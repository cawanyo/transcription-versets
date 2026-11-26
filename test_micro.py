"""Vérifie que le micro capte du son : parlez pendant 6 secondes."""
import sys
import numpy as np
import sounddevice as sd

dev = int(sys.argv[1]) if len(sys.argv) > 1 else None
print("Parlez maintenant pendant 6 secondes…", flush=True)
a = sd.rec(16000 * 6, samplerate=16000, channels=1, dtype="float32", device=dev)
sd.wait()
peak = float(np.abs(a).max())
print(f"Niveau max : {peak:.4f}")
if peak == 0.0:
    print("SILENCE TOTAL -> macOS bloque le micro (autorisation Microphone refusée).")
elif peak < 0.01:
    print("Son très faible -> micro trop loin ou volume d'entrée trop bas.")
else:
    print("OK : le micro capte bien.")
