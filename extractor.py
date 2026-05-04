"""
insta_extractor
Fluxo: Link do post → yt-dlp → Whisper → Claude → dados estruturados
"""

import os
import json
import tempfile
import yt_dlp
import whisper
import anthropic
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────
# 1. DOWNLOAD DO VÍDEO
# ─────────────────────────────────────────

def download_video(url: str, output_dir: str) -> dict:
    ydl_opts = {
        "outtmpl": os.path.join(output_dir, "%(id)s.%(ext)s"),
        "format": "bestaudio/best",
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "96",
        }],
        "quiet": True,
        "no_warnings": True,
        "writeinfojson": True,
    }

    username = os.getenv("INSTAGRAM_USERNAME")
    password = os.getenv("INSTAGRAM_PASSWORD")
    if username and password:
        ydl_opts["username"] = username
        ydl_opts["password"] = password
        print("🔐 Usando autenticação do Instagram")
    else:
        print("🔓 Tentando sem autenticação...")

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)

    video_id = info.get("id", "video")
    audio_path = os.path.join(output_dir, f"{video_id}.mp3")
    caption = info.get("description", "") or info.get("title", "")
    thumbnail = info.get("thumbnail", "")
    uploader = info.get("uploader", "")

    print(f"✅ Áudio baixado: {audio_path}")
    print(f"📝 Caption: {caption[:100]}..." if len(caption) > 100 else f"📝 Caption: {caption}")

    return {
        "audio_path": audio_path,
        "caption": caption,
        "thumbnail": thumbnail,
        "uploader": uploader,
    }


# ─────────────────────────────────────────
# 2. TRANSCRIÇÃO COM WHISPER LOCAL
# ─────────────────────────────────────────

def transcribe_audio(audio_path: str, model_size: str = "base") -> str:
    print(f"🎙️  Transcrevendo com Whisper ({model_size})...")
    model = whisper.load_model(model_size)
    result = model.transcribe(audio_path, fp16=False)
    transcript = result["text"].strip()
    print(f"✅ Transcrição concluída ({len(transcript)} caracteres)")
    return transcript


# ─────────────────────────────────────────
# 3. EXTRAÇÃO DE DADOS COM CLAUDE
# ─────────────────────────────────────────

SYSTEM_PROMPT = """Você é um assistente especializado em extrair informações de viagem
de transcrições e legendas de posts do Instagram.

Retorne SEMPRE um JSON válido com esta estrutura exata:
{
  "destino": "Nome da cidade/local principal",
  "pais": "País",
  "regiao": "Estado/região (se mencionado)",
  "melhor_epoca": "Meses ou estação recomendada",
  "duracao_dias": número ou null,
  "custo_estimado": {
    "moeda": "BRL ou USD ou EUR",
    "minimo": número ou null,
    "maximo": número ou null,
    "descricao": "contexto do custo mencionado"
  },
  "destaques": ["lista", "de", "atrações", "ou", "dicas"],
  "tipo_viagem": "praia | montanha | cidade | natureza | aventura | cultural | outro",
  "confianca": "alta | media | baixa",
  "observacoes": "qualquer info relevante não capturada acima"
}

Se uma informação não estiver disponível, use null.
Retorne APENAS o JSON, sem texto adicional."""

def extract_travel_data(caption: str, transcript: str) -> dict:
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    content = f"""Analise o conteúdo abaixo e extraia as informações de viagem:

--- LEGENDA DO POST ---
{caption or "(sem legenda)"}

--- TRANSCRIÇÃO DO VÍDEO ---
{transcript or "(sem transcrição)"}
"""

    print("🤖 Enviando para o Claude...")
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": content}],
    )

    raw = message.content[0].text.strip()

    try:
        data = json.loads(raw)
        print("✅ Dados extraídos com sucesso!")
        return data
    except json.JSONDecodeError:
        print("⚠️  Resposta fora do formato esperado")
        return {"raw_response": raw}


# ─────────────────────────────────────────
# 4. FLUXO PRINCIPAL
# ─────────────────────────────────────────

def process_instagram_post(url: str, whisper_model: str = "base") -> dict:
    print(f"\n{'='*50}")
    print(f"🔗 Processando: {url}")
    print(f"{'='*50}\n")

    with tempfile.TemporaryDirectory() as tmp_dir:
        media = download_video(url, tmp_dir)

        transcript = ""
        if os.path.exists(media["audio_path"]):
            transcript = transcribe_audio(media["audio_path"], whisper_model)
        else:
            print("⚠️  Áudio não encontrado, usando apenas a caption")

        travel_data = extract_travel_data(media["caption"], transcript)

    result = {
        "url": url,
        "uploader": media["uploader"],
        "thumbnail": media["thumbnail"],
        "caption": media["caption"],
        "transcript": transcript,
        "travel_data": travel_data,
    }

    return result


# ─────────────────────────────────────────
# 5. ENTRY POINT
# ─────────────────────────────────────────

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Uso: python extractor.py <url_do_post>")
        print("Ex:  python extractor.py https://www.instagram.com/reel/ABC123/")
        sys.exit(1)

    url = sys.argv[1]
    result = process_instagram_post(url)

    print(f"\n{'='*50}")
    print("📦 RESULTADO FINAL")
    print(f"{'='*50}")
    print(json.dumps(result["travel_data"], ensure_ascii=False, indent=2))

    output_file = "resultado.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\n💾 Resultado completo salvo em: {output_file}")
