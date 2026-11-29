"""
Content Rewards sign-up panel for #daftar-content-rewards.

  /content-rewards pasang [channel]   posts the panel (and removes the bot's older sign-up posts there)

On startup the bot also upgrades its old plain "Daftar clipping di Content Rewards" post in
CONTENT_REWARDS_CHANNEL_ID into this panel, so nothing has to be re-posted by hand.
"""

import os

import discord
from discord import app_commands

import purchase as P

LINK = os.getenv("CONTENT_REWARDS_LINK", "https://contentrewards.com/r/nusa").strip()
CHANNEL_ID = os.getenv("CONTENT_REWARDS_CHANNEL_ID", "").strip()
TITLE = "💸 Buat Akun Content Rewards Kamu"
OLD_TITLES = ("Daftar clipping di Content Rewards",)


def panel_embed() -> discord.Embed:
    e = discord.Embed(
        title=TITLE,
        description=(
            "**Content Rewards** adalah platform tempat kamu dibayar per views dari klip yang kamu upload.\n\n"
            "**Cara daftar:**\n"
            "1. Klik tombol **Buat Akun Saya** di bawah\n"
            "2. Klik **\"Click Here to Start Earning\"**\n"
            "3. Daftar pakai **Google** atau **Email**\n\n"
            "✅ Beres! Pakai akun itu buat join campaign dan mulai clipping.\n\n"
            "👇 Buat akun kamu sekarang lewat tombol di bawah!"
        ),
        color=P.COLOR,
    )
    e.set_footer(text="NusaKlip • Daftar gratis")
    return e


def panel_view() -> discord.ui.View:
    v = discord.ui.View(timeout=None)
    v.add_item(discord.ui.Button(label="Buat Akun Saya", emoji="💸", url=LINK))
    return v


def _is_signup_post(msg: discord.Message, me_id: int) -> bool:
    if msg.author.id != me_id or not msg.embeds:
        return False
    title = msg.embeds[0].title or ""
    return title == TITLE or any(title.startswith(t) for t in OLD_TITLES)


async def upgrade_old_post(bot) -> None:
    ch = bot.get_channel(int(CHANNEL_ID)) if CHANNEL_ID.isdigit() else None
    if not isinstance(ch, discord.TextChannel):
        return
    try:
        async for msg in ch.history(limit=50):
            if not _is_signup_post(msg, bot.user.id):
                continue
            e = msg.embeds[0]
            has_button = any(getattr(c, "url", None) == LINK for row in msg.components for c in row.children)
            if e.title != TITLE or e.description != panel_embed().description or not has_button:
                await msg.edit(content=None, embed=panel_embed(), view=panel_view())
                print(f"[content-rewards] updated sign-up post in #{ch.name}", flush=True)
            return  # only the newest one
    except discord.HTTPException as e:
        print(f"[content-rewards] could not update #{ch.name}: {e}", flush=True)


group = app_commands.Group(
    name="content-rewards",
    description="Panel daftar Content Rewards",
    guild_only=True,
    default_permissions=discord.Permissions(manage_guild=True),
)


@group.command(name="pasang", description="Pasang panel daftar Content Rewards (yang lama dihapus)")
@app_commands.describe(channel="Kosongin buat channel ini")
async def pasang(interaction: discord.Interaction, channel: discord.TextChannel | None = None):
    target = channel or interaction.channel
    await interaction.response.defer(ephemeral=True)
    removed = 0
    try:
        async for msg in target.history(limit=50):
            if _is_signup_post(msg, interaction.client.user.id):
                await msg.delete()
                removed += 1
        await target.send(embed=panel_embed(), view=panel_view())
    except discord.Forbidden:
        await interaction.followup.send(f"Bot nggak bisa kirim atau hapus pesan di {target.mention}.", ephemeral=True)
        return
    extra = f" ({removed} panel lama dihapus)" if removed else ""
    await interaction.followup.send(f"Panel Content Rewards udah dipasang di {target.mention}{extra}.", ephemeral=True)


def setup(bot) -> None:
    bot.tree.add_command(group)

    async def _once():
        if not getattr(bot, "_cr_upgraded", False):
            bot._cr_upgraded = True
            await upgrade_old_post(bot)

    bot.add_listener(_once, "on_ready")
