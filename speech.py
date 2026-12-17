def listen_once(seconds=5, model_name="base"):
    try:
        import sounddevice as sd
        from faster_whisper import WhisperModel
        import numpy as np
    except ImportError as error:
        raise RuntimeError(
            "Voice input needs the packages in requirements.txt."
        ) from error

    sample_rate = 16000
    try:
        recording = sd.rec(
            int(seconds * sample_rate),
            samplerate=sample_rate,
            channels=1,
            dtype="float32",
        )
        sd.wait()
    except sd.PortAudioError as error:
        raise RuntimeError("Could not access a microphone on this PC.") from error
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(np.squeeze(recording), language=None)
    transcript = " ".join(segment.text.strip() for segment in segments).strip()
    if not transcript:
        raise RuntimeError("No speech was recognized. Try again in a quieter place.")
    return transcript
