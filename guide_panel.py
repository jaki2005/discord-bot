"""
Free guide panel for #panduan-gratis-content-rewards.

The guide now lives on the website, so the bot posts one panel with a link button:

  /panduan pasang [channel]   posts the panel (older bot panels there are removed)

On startup the bot also posts the panel if the channel has none yet, and keeps its text current.
It cannot edit or delete posts written by a person, so an old hand-written post has to be removed by hand.
"""

import os
from pathlib import Path

import discord
from discord import app_commands

import purchase as P

LINK = os.getenv("GUIDE_LINK", "https://nusaklip.com/panduan-discord").strip()
CHANNEL_ID = os.getenv("GUIDE_CHANNEL_ID", "").strip() or "1505853241559093370"
TITLE = "📘 Panduan Gratis Content Rewards"
PREVIEW = Path(__file__).parent / "assets" / "panduan-preview.jpg"
PREVIEW_NAME = "panduan-preview.jpg"


def panel_embed() -> discord.Embed:
    e = discord.Embed(
        title=TITLE,
        description=(
            "Baru mulai clipping atau masih bingung cara kerjanya? Baca panduan ini dulu sebelum nanya. "
            "Pertanyaan yang paling sering muncul di server udah kita rangkum jadi satu panduan yang ngajarin "
            "kamu mulai dari nol, step by step, dalam 13 bab.\n\n"
            "**Yang dibahas:**\n"
            "🇺🇸 Cara mulai akun dan target audiens **Tier 1 (USA)** biar CPM lebih tinggi\n"
            "🔥 Warm-up akun yang benar, berapa video per hari, dan jam upload terbaik\n"
            "🏢 Agensi yang kami rekomendasiin dan cara milih campaign yang bagus\n"
            "⏱️ Aturan submit, ikut banyak campaign sekaligus, sampai views 0 sampai 1K yang ternyata normal\n\n"
            "🔒 **Panduan ini spesial khusus buat member Discord NusaKlip.** Nggak dibuka buat umum, "
            "jadi jangan disebar ke luar ya.\n\n"
            "👇 Klik tombol di bawah buat mulai baca."
        ),
        color=P.COLOR,
    )
    e.set_image(url=f"attachment://{PREVIEW_NAME}")
    return e


def preview_file() -> discord.File:
    return discord.File(PREVIEW, filename=PREVIEW_NAME)


def panel_view() -> discord.ui.View:
    v = discord.ui.View(timeout=None)
    v.add_item(discord.ui.Button(label="Buka Panduan", emoji="📘", url=LINK))
    return v


def _is_panel(msg: discord.Message, me_id: int) -> bool:
    return msg.author.id == me_id and bool(msg.embeds) and msg.embeds[0].title == TITLE


async def ensure_panel(bot) -> None:
    ch = bot.get_channel(int(CHANNEL_ID)) if CHANNEL_ID.isdigit() else None
    if not isinstance(ch, discord.TextChannel):
        return
    try:
        async for msg in ch.history(limit=50):
            if not _is_panel(msg, bot.user.id):
                continue
            has_button = any(getattr(c, "url", None) == LINK for row in msg.components for c in row.children)
            if (msg.embeds[0].description != panel_embed().description or not has_button
                    or not msg.attachments or msg.embeds[0].footer.text):
                await msg.edit(embed=panel_embed(), view=panel_view(), attachments=[preview_file()])
                print(f"[guide] updated panel in #{ch.name}", flush=True)
            return
        await ch.send(embed=panel_embed(), view=panel_view(), file=preview_file())
        print(f"[guide] posted panel in #{ch.name}", flush=True)
    except discord.HTTPException as e:
        print(f"[guide] could not post in #{ch.name}: {e}", flush=True)


group = app_commands.Group(
    name="panduan",
    description="Panel panduan gratis",
    guild_only=True,
    default_permissions=discord.Permissions(manage_guild=True),
)


@group.command(name="pasang", description="Pasang panel panduan gratis (panel bot yang lama dihapus)")
@app_commands.describe(channel="Kosongin buat channel ini")
async def pasang(interaction: discord.Interaction, channel: discord.TextChannel | None = None):
    target = channel or interaction.channel
    await interaction.response.defer(ephemeral=True)
    removed = 0
    try:
        async for msg in target.history(limit=50):
            if _is_panel(msg, interaction.client.user.id):
                await msg.delete()
                removed += 1
        await target.send(embed=panel_embed(), view=panel_view(), file=preview_file())
    except discord.Forbidden:
        await interaction.followup.send(f"Bot nggak bisa kirim atau hapus pesan di {target.mention}.", ephemeral=True)
        return
    extra = f" ({removed} panel lama dihapus)" if removed else ""
    await interaction.followup.send(f"Panel panduan udah dipasang di {target.mention}{extra}.", ephemeral=True)


def setup(bot) -> None:
    bot.tree.add_command(group)

    async def _once():
        if not getattr(bot, "_guide_checked", False):
            bot._guide_checked = True
            await ensure_panel(bot)

    bot.add_listener(_once, "on_ready")
