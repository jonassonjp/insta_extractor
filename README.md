# insta_extractor

Extrai dados de viagem de posts/reels do Instagram automaticamente.

## Fluxo

```
Link do post → yt-dlp (baixa áudio) → Whisper (transcrição) → Claude (extração) → JSON
```

## Setup

```bash
# Ativar o ambiente virtual
source insta_extractor/bin/activate

# Rodar
python extractor.py https://www.instagram.com/reel/SEU_LINK/
```

## Modelos do Whisper

| Modelo | Velocidade | Qualidade |
|--------|-----------|-----------|
| tiny   | mais rápido | baixa   |
| base   | rápido      | boa     |
| small  | médio       | melhor  |
| medium | lento       | ótima   |

## Resultado

Gera um `resultado.json` com: destino, país, melhor época, duração, custo estimado e destaques.
