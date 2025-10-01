#!/usr/bin/env python3
"""
yt_download.py
Télécharge une vidéo YouTube à la meilleure résolution disponible.
- Utilise pytube pour récupérer les flux.
- Si nécessaire, télécharge vidéo-only + audio-only et merge avec ffmpeg.
"""

import re
import sys
import shutil
import subprocess
import tempfile
from pathlib import Path
from pytube import YouTube
from pytube.exceptions import RegexMatchError, VideoUnavailable

def sanitize_filename(name: str) -> str:
    # Retire les caractères invalides pour les fichiers
    return re.sub(r'[\\/*?:"<>|]', "", name).strip()

def has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None

def get_extension(stream) -> str:
    # Récupère l'extension à partir du mime_type
    mt = getattr(stream, "mime_type", "video/mp4")
    ext = mt.split("/")[-1]
    return ext

def on_progress(stream, chunk, bytes_remaining):
    total = getattr(stream, "filesize", None) or getattr(stream, "filesize_approx", None)
    if total:
        downloaded = total - bytes_remaining
        percent = downloaded / total * 100
        mb_down = downloaded / 1024 / 1024
        mb_total = total / 1024 / 1024
        print(f"\rTéléchargement: {percent:5.1f}% — {mb_down:.2f}MB / {mb_total:.2f}MB", end="")
    else:
        print("\rTéléchargement en cours...", end="")

def download_best(url: str, output_dir: str = ".") -> str:
    try:
        yt = YouTube(url, on_progress_callback=on_progress)
    except RegexMatchError:
        raise RuntimeError("pytube n'a pas réussi à parser la page — mets à jour pytube (pip install --upgrade pytube).")
    except Exception as e:
        raise RuntimeError(f"Impossible de créer l'objet YouTube: {e}")

    title = sanitize_filename(yt.title) or "video"
    print(f"Titre : {yt.title}")
    print(f"Durée : {yt.length // 60} min {yt.length % 60} sec")

    out_path = Path(output_dir).expanduser().resolve()
    out_path.mkdir(parents=True, exist_ok=True)

    # 1) Essayer un flux progressif mp4 (vidéo+audio intégré)
    prog = yt.streams.filter(progressive=True, file_extension="mp4").order_by("resolution").desc().first()
    if prog:
        print(f"Téléchargement du flux progressif {prog.resolution} ...")
        filename = f"{title}.mp4"
        out_file = prog.download(output_path=str(out_path), filename=filename)
        print("\n✅ Téléchargement terminé :", out_file)
        return out_file

    # 2) Sinon : récupérer le meilleur flux vidéo (adaptive) et le meilleur flux audio, puis merger
    print("Aucun flux progressif mp4 trouvé — utilisation des flux adaptatifs (video-only + audio-only).")
    video = yt.streams.filter(adaptive=True, only_video=True, file_extension="mp4").order_by("resolution").desc().first()
    audio = yt.streams.filter(adaptive=True, only_audio=True, file_extension="mp4").order_by("abr").desc().first()

    if not video or not audio:
        # essayer sans forcer file_extension mp4 (parfois webm est l'unique option)
        video = yt.streams.filter(adaptive=True, only_video=True).order_by("resolution").desc().first()
        audio = yt.streams.filter(adaptive=True, only_audio=True).order_by("abr").desc().first()

    if not video or not audio:
        raise RuntimeError("Impossible de trouver des flux audio/vidéo adaptatifs valides.")

    print(f"Vidéo choisie : {getattr(video,'resolution', 'N/A')} ({video.itag})")
    print(f"Audio choisie  : {getattr(audio,'abr', 'N/A')} ({audio.itag})")

    tmpdir = Path(tempfile.mkdtemp(prefix="yt_"))
    try:
        video_ext = get_extension(video)
        audio_ext = get_extension(audio)
        video_file = tmpdir / f"video.{video_ext}"
        audio_file = tmpdir / f"audio.{audio_ext}"

        print("Téléchargement du flux vidéo...")
        video.download(output_path=str(tmpdir), filename=video_file.name)
        print("\nTéléchargement du flux audio...")
        audio.download(output_path=str(tmpdir), filename=audio_file.name)
        print()

        final_file = out_path / f"{title}.mp4"

        if not has_ffmpeg():
            raise EnvironmentError("ffmpeg introuvable — installe ffmpeg et assure-toi qu'il est dans le PATH.")

        # Merge avec ffmpeg (copy to avoid ré-encodage)
        print("Merge audio + vidéo avec ffmpeg...")
        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_file),
            "-i", str(audio_file),
            "-c", "copy",
            str(final_file)
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc.returncode != 0:
            # si -c copy échoue (incompatibilité), retenter en encodant audio
            print("Le merge direct a échoué, tentative de merge avec ré-encodage de l'audio...")
            cmd2 = [
                "ffmpeg", "-y",
                "-i", str(video_file),
                "-i", str(audio_file),
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                str(final_file)
            ]
            proc2 = subprocess.run(cmd2, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if proc2.returncode != 0:
                raise RuntimeError(f"ffmpeg a échoué:\n{proc.stderr.decode()}\n{proc2.stderr.decode()}")
        print("✅ Merge terminé :", final_file)
        return str(final_file)
    finally:
        try:
            shutil.rmtree(tmpdir)
        except Exception:
            pass

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Télécharger la vidéo YouTube à la meilleure qualité disponible.")
    parser.add_argument("url", help="URL de la vidéo YouTube")
    parser.add_argument("-o", "--output", default=".", help="Dossier de sortie (par défaut: dossier courant)")
    args = parser.parse_args()

    try:
        result = download_best(args.url, args.output)
        print("Fichier obtenu :", result)
    except VideoUnavailable:
        print("La vidéo est indisponible (VideoUnavailable).")
        sys.exit(2)
    except Exception as e:
        print("Erreur :", e)
        sys.exit(1)