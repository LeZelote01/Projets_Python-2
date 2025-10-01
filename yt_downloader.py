from pytube import YouTube
import re

def is_valid_youtube_url(url: str) -> bool:
    # Vérifie si l'URL ressemble à une URL YouTube valide
    pattern = r'(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+'
    return re.match(pattern, url) is not None

def yt_downloader(url: str, output_dir: str = "."):
    if not is_valid_youtube_url(url):
        print("[Erreur] : L'URL fournie n'est pas une URL YouTube valide.")
        return

    try:
        yt = YouTube(url=url)

        print(f"Titre : {yt.title}")
        print(f"Durée : {yt.length // 60} min {yt.length % 60} sec")
        print("Téléchargement en cours...")

        stream = yt.streams.get_highest_resolution()
        stream.download(output_path=output_dir)

        print("Téléchargement terminé !")

    except Exception as e:
        print(f"[Erreur] : {e}")

if __name__ == "__main__":
    url = input("Veuillez entrer l'URL de la vidéo à télécharger svp : \t")
    output_dir = input("Veuillez entrer le chemin du dossier de sortie (laisser vide pour le dossier actuel) : \t").strip()
    if not output_dir:
        output_dir = "."

    yt_downloader(url, output_dir)