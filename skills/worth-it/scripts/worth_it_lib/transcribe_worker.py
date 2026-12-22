"""Runs inside a throwaway uv environment. Args: engine model audio out language."""
import json
import sys

engine, model, audio, out, lang = sys.argv[1:6]
lang = lang or None

if engine == "mlx-whisper":
    import mlx_whisper

    repo = {"turbo": "mlx-community/whisper-large-v3-turbo",
            "large-v3": "mlx-community/whisper-large-v3-mlx"}.get(model)
    if repo is None:
        repo = model if "/" in model else f"mlx-community/whisper-{model}-mlx"
    r = mlx_whisper.transcribe(audio, path_or_hf_repo=repo, language=lang,
                               condition_on_previous_text=False)
    segments = [{"t": s["start"], "text": s["text"].strip()} for s in r["segments"]]
    language = r.get("language")
else:
    from faster_whisper import WhisperModel

    found, about = WhisperModel(model, compute_type="int8").transcribe(
        audio, language=lang, vad_filter=True, condition_on_previous_text=False)
    segments = [{"t": s.start, "text": s.text.strip()} for s in found]
    language = about.language

with open(out, "w", encoding="utf-8") as f:
    json.dump({"language": language, "segments": [s for s in segments if s["text"]]}, f,
              ensure_ascii=False)
