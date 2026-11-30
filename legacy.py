"""
Old manual member channels (named like "andi08832-des-01-vip" or "rasy7816-11-des"), kept from
before the bot tracked access. The name only marked when access ends.

  /member-lama list [kategori]    post a text list (and a .txt file) of those channels to the archive channel
  /member-lama arsip [kategori]   same list, then save each channel's transcript to the archive channel and
                                  delete the channel (after a confirm button; a channel is kept if its
                                  transcript cannot be saved)

Only channels whose name ends in a date (day + month, optional "-vip") and that are not tickets made by
this bot are picked up. Old manual members are not added to the automatic expiry system.
"""

import asyncio
import io
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import discord
from discord import app_commands

import archive
import purchase as P

WIB = ZoneInfo("Asia/Jakarta")
MONTHS = {
    "jan": 1, "januari": 1, "january": 1,
    "feb": 2, "februari": 2, "february": 2,
    "mar": 3, "maret": 3, "march": 3,
    "apr": 4, "april": 4,
    "mei": 5, "may": 5,
    "jun": 6, "juni": 6, "june": 6,
    "jul": 7, "juli": 7, "july": 7,
    "agu": 8, "agt": 8, "aug": 8, "agustus": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "okt": 10, "oct": 10, "oktober": 10, "october": 10,
    "nov": 11, "november": 11,
    "des": 12, "dec": 12, "desember": 12, "december": 12,
}
MON = "|".join(sorted(MONTHS, key=len, reverse=True))
NAME_RE = re.compile(
    rf"^(?P<user>.+?)-(?:(?P<d1>\d{{1,2}})-(?P<m1>{MON})|(?P<m2>{MON})-(?P<d2>\d{{1,2}}))(?P<vip>-vip)?$"
)
BOT_NAME_RE = re.compile(r"^(konsultasi|perpanjang|booking|bantuan|upgrade)-|^(blueprint|mentoring)-\d+bln-")
BOT_TOPIC_PREFIXES = ("💬", "🎫", "🌟", "🔄", "🧾", "💳", "Pembayaran", "Perpanjang")
MON_ID = ["", "Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def parse(ch: discord.TextChannel):
    m = NAME_RE.match(ch.name)
    if not m:
        return None
    day = int(m["d1"] or m["d2"])
    month = MONTHS[m["m1"] or m["m2"]]
    today = datetime.now(WIB).date()
    try:
        end = date(today.year, month, day)
    except ValueError:
        return None
    if (today - end).days > 60:  # "jan-15" written in November means next January
        end = date(today.year + 1, month, day)
    vip = bool(m["vip"])
    return {"user": m["user"], "end": end, "vip": vip}


def member_of(ch: discord.TextChannel):
    for target in ch.overwrites:
        if isinstance(target, discord.Member) and not target.bot:
            return target
    return None


def find_channels(guild: discord.Guild, category: discord.CategoryChannel | None):
    pool = category.text_channels if category else guild.text_channels
    rows = []
    for ch in pool:
        if BOT_NAME_RE.match(ch.name) or (ch.topic and ch.topic.startswith(BOT_TOPIC_PREFIXES)):
            continue  # rooms made by this bot
        info = parse(ch)
        if info:
            rows.append((ch, info))
    rows.sort(key=lambda r: (r[1]["end"], r[0].name))
    return rows


def _fmt(d: date) -> str:
    return f"{d.day:02d} {MON_ID[d.month]} {d.year}"


def build_list(guild: discord.Guild, rows) -> tuple[list[str], str]:
    """(discord message chunks, plain .txt content)"""
    bp_role = guild.get_role(P.role_id_for("blueprint") or 0)
    vip_role = guild.get_role(P.role_id_for("mentoring") or 0)
    today = datetime.now(WIB).date()
    lines, txt = [], ["Member manual lama NusaKlip (dari nama channel)", f"Dibuat: {_fmt(today)}", ""]
    month = None
    for ch, info in rows:
        end, vip = info["end"], info["vip"]
        if (end.year, end.month) != month:
            month = (end.year, end.month)
            lines.append(f"\n**{MON_ID[end.month]} {end.year}**")
            txt.append(f"\n{MON_ID[end.month]} {end.year}")
        mem = member_of(ch)
        product = "Mentoring (VIP)" if vip else "Blueprint"
        role = vip_role if vip else bp_role
        if mem is None:
            status = "udah keluar server"
        elif role and role in mem.roles:
            status = "role masih ada" + (" (lewat)" if end < today else "")
        else:
            status = "role udah dicabut"
        who = mem.mention if mem else f"`{info['user']}`"
        lines.append(f"• {_fmt(end)} · {who} · {product} · {status}")
        ident = f"{mem.name} ({mem.id})" if mem else f"{info['user']} (nggak ada di server)"
        txt.append(f"- {_fmt(end)} | {ident} | {product} | {status} | #{ch.name}")

    header = f"📋 **Member manual lama** ({len(rows)} orang, urut tanggal berakhir)"
    chunks, cur = [], header
    for line in lines:
        if len(cur) + len(line) + 1 > 1900:
            chunks.append(cur)
            cur = ""
        cur += ("\n" if cur else "") + line
    chunks.append(cur)
    return chunks, "\n".join(txt) + "\n"


def archive_channel(guild):
    ch = guild.get_channel(archive.ARCHIVE_CHANNEL_ID) if archive.ARCHIVE_CHANNEL_ID else None
    return ch if isinstance(ch, discord.TextChannel) else None


async def post_list(guild, rows, target: discord.TextChannel):
    chunks, txt = build_list(guild, rows)
    for i, chunk in enumerate(chunks):
        kwargs = {}
        if i == len(chunks) - 1:
            kwargs["file"] = discord.File(io.BytesIO(txt.encode("utf-8")), filename="member-manual-lama.txt")
        await target.send(chunk, allowed_mentions=discord.AllowedMentions.none(), **kwargs)


group = app_commands.Group(
    name="member-lama",
    description="Channel member manual lama (nama berisi tanggal berakhir)",
    guild_only=True,
    default_permissions=discord.Permissions(manage_guild=True),
)


@group.command(name="list", description="Kirim list member manual lama sebagai teks ke channel arsip")
@app_commands.describe(kategori="Kategori tempat channel-channel itu (kosongin buat cari di semua kategori)")
async def list_cmd(interaction: discord.Interaction, kategori: discord.CategoryChannel | None = None):
    target = archive_channel(interaction.guild)
    if not target:
        await interaction.response.send_message("Channel arsip belum diset (ARCHIVE_CHANNEL_ID).", ephemeral=True)
        return
    rows = find_channels(interaction.guild, kategori)
    if not rows:
        await interaction.response.send_message("Nggak ketemu channel member lama.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    await post_list(interaction.guild, rows, target)
    await interaction.followup.send(f"List {len(rows)} member udah dikirim ke {target.mention}.", ephemeral=True)


class ConfirmArchive(discord.ui.View):
    def __init__(self, author_id: int, rows):
        super().__init__(timeout=300)
        self.author_id = author_id
        self.rows = rows

    @discord.ui.button(label="Ya, arsipkan dan hapus", style=discord.ButtonStyle.danger, emoji="🗑️")
    async def go(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("Tombol ini buat yang jalanin command.", ephemeral=True)
            return
        self.stop()
        await interaction.response.edit_message(
            content=f"⏳ Lagi ngarsipin {len(self.rows)} channel. Ringkasannya nanti muncul di channel arsip.",
            view=None)
        interaction.client.loop.create_task(run_archive(interaction.guild, self.rows, interaction.user))

    @discord.ui.button(label="Batal", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        await interaction.response.edit_message(content="Dibatalin, nggak ada yang dihapus.", view=None)


async def run_archive(guild, rows, by):
    target = archive_channel(guild)
    await post_list(guild, rows, target)
    done, kept = 0, []
    for ch, info in rows:
        try:
            data, meta = await archive.build_archive(ch, guild.filesize_limit)
            mem = member_of(ch)
            await target.send(
                f"🗂️ **#{ch.name}** | {meta['count']} pesan | member {mem.mention if mem else info['user']} "
                f"| berakhir {_fmt(info['end'])} | diarsipkan oleh {by.mention}",
                file=discord.File(io.BytesIO(data), filename=f"{ch.name}.zip"),
                allowed_mentions=discord.AllowedMentions.none(),
            )
            await ch.delete(reason=f"Arsip member manual lama oleh {by}")
            done += 1
        except Exception as e:
            kept.append(ch)
            print(f"[member-lama] kept #{ch.name}: {type(e).__name__}: {e}", flush=True)
        await asyncio.sleep(1.5)
    msg = f"✅ Selesai: {done} channel member lama diarsipkan dan dihapus."
    if kept:
        msg += f"\n⚠️ {len(kept)} channel nggak dihapus karena transkripnya gagal disimpan: " + \
               ", ".join(c.mention for c in kept)
    await target.send(msg, allowed_mentions=discord.AllowedMentions.none())


@group.command(name="arsip", description="Kirim list, simpan transkrip, lalu hapus channel member manual lama")
@app_commands.describe(kategori="Kategori tempat channel-channel itu (kosongin buat cari di semua kategori)")
async def arsip_cmd(interaction: discord.Interaction, kategori: discord.CategoryChannel | None = None):
    if not archive_channel(interaction.guild):
        await interaction.response.send_message("Channel arsip belum diset (ARCHIVE_CHANNEL_ID).", ephemeral=True)
        return
    rows = find_channels(interaction.guild, kategori)
    if not rows:
        await interaction.response.send_message("Nggak ketemu channel member lama.", ephemeral=True)
        return
    cats = sorted({ch.category.name if ch.category else "(tanpa kategori)" for ch, _ in rows})
    sample = ", ".join(f"#{ch.name}" for ch, _ in rows[:8]) + (" ..." if len(rows) > 8 else "")
    await interaction.response.send_message(
        f"Ketemu **{len(rows)} channel** member lama di kategori: {', '.join(cats)}.\n"
        f"Contoh: {sample}\n\n"
        "Kalau lanjut: list-nya dikirim sebagai teks ke channel arsip, tiap channel disimpan transkripnya, "
        "lalu channel-nya **dihapus permanen**. Role member nggak diubah.",
        view=ConfirmArchive(interaction.user.id, rows), ephemeral=True)


def setup(bot) -> None:
    bot.tree.add_command(group)
