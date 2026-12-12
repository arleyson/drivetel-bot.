
import os
import re
import asyncio
import requests
from html import escape
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TMDB_API_KEY = os.getenv("TMDB_API_KEY")

BASE_URL = "https://api.themoviedb.org/3"
IMAGE_URL = "https://image.tmdb.org/t/p/w500"


def tmdb_get(endpoint, params=None):
    params = params or {}
    params["api_key"] = TMDB_API_KEY
    params["language"] = "pt-BR"

    response = requests.get(
        f"{BASE_URL}/{endpoint}",
        params=params,
        timeout=20
    )
    response.raise_for_status()
    return response.json()


def buscar_filme(nome):
    resultado = tmdb_get(
        "search/movie",
        {"query": nome, "include_adult": "false"}
    )

    filmes = resultado.get("results", [])
    if not filmes:
        return None

    filme = filmes[0]
    filme_id = filme["id"]

    detalhes = tmdb_get(
        f"movie/{filme_id}",
        {"append_to_response": "credits,release_dates"}
    )

    return detalhes


def obter_classificacao(filme):
    releases = filme.get("release_dates", {}).get("results", [])

    for pais in releases:
        if pais.get("iso_3166_1") == "BR":
            for item in pais.get("release_dates", []):
                classificacao = item.get("certification")
                if classificacao:
                    return classificacao

    return "Não informada"


def montar_resposta(filme):
    titulo = filme.get("title", "Não informado")
    ano = filme.get("release_date", "")[:4] or "?"
    original = filme.get("original_title", "Não informado")

    duracao = filme.get("runtime")
    duracao = f"{duracao} minutos" if duracao else "Não informada"

    nota = filme.get("vote_average", 0)
    nota = f"{nota:.1f}/10" if nota else "Sem avaliações"

    lancamento = filme.get("release_date", "Não informado")
    if not lancamento:
        lancamento = "Não informado"

    generos = ", ".join(
        genero["name"] for genero in filme.get("genres", [])
    ) or "Não informado"

    equipe = filme.get("credits", {})
    diretores = [
        pessoa["name"]
        for pessoa in equipe.get("crew", [])
        if pessoa.get("job") == "Director"
    ]
    direcao = ", ".join(diretores) or "Não informada"

    elenco = ", ".join(
        pessoa["name"]
        for pessoa in equipe.get("cast", [])[:6]
    ) or "Não informado"

    classificacao = obter_classificacao(filme)
    sinopse = filme.get("overview") or "Sinopse não disponível."

    return (
        f"🎬 <b>{escape(titulo)} ({ano})</b>\n\n"
        f"🎞️ <b>Título original:</b> {escape(original)}\n\n"
        f"⏱️ <b>Duração:</b> {duracao}\n\n"
        f"🔞 <b>Classificação:</b> {escape(classificacao)}\n\n"
        f"⭐ <b>Nota TMDB:</b> {nota}\n\n"
        f"📅 <b>Lançamento:</b> {escape(lancamento)}\n\n"
        f"🎭 <b>Gênero:</b> {escape(generos)}\n\n"
        f"🎬 <b>Direção:</b> {escape(direcao)}\n\n"
        f"👥 <b>Elenco:</b> {escape(elenco)}\n\n"
        f"📖 <b>Sinopse:</b> {escape(sinopse)}\n\n"
        f"🌐 <b>Fonte:</b> TMDB"
    )


async def inicio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎬 Olá! Sou o DriveTel.\n\n"
        "Envie o nome de um filme para receber "
        "o pôster e todas as informações!"
    )


async def receber_filme(update: Update, context: ContextTypes.DEFAULT_TYPE):
    nome = update.message.text.strip()

    if not nome:
        return

    if not TMDB_API_KEY:
        await update.message.reply_text(
            "O serviço de filmes ainda não está configurado."
        )
        return

    await update.message.reply_text("🔎 Pesquisando no TMDB...")

    try:
        filme = await asyncio.to_thread(buscar_filme, nome)

        if not filme:
            await update.message.reply_text(
                "Não encontrei esse filme. Tente outro título."
            )
            return

        resposta = montar_resposta(filme)
        poster = filme.get("poster_path")

        if poster:
            await update.message.reply_photo(
                photo=IMAGE_URL + poster
            )

        await update.message.reply_text(
            resposta,
            parse_mode="HTML"
        )

    except Exception:
        await update.message.reply_text(
            "Não consegui consultar o TMDB agora. "
            "Tente novamente em alguns instantes."
        )


def main():
    if not TELEGRAM_TOKEN or not TMDB_API_KEY:
        raise RuntimeError("Configure TELEGRAM_TOKEN e TMDB_API_KEY.")

    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", inicio))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, receber_filme)
    )

    print("DriveTel iniciado!")
    app.run_polling()


if __name__ == "__main__":
    main()
