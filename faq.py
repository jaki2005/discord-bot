"""
/konsultasi pertanyaan: staff export of what members asked in konsultasi tickets (archived and open) as an
anonymous .txt, to decide what belongs in the FAQ. The FAQ itself lives in faq_data.py and shows as a dropdown
inside every ticket (consult.TicketView).
"""

import io
import re
import zipfile
from collections import Counter
from datetime import datetime, timedelta, timezone

import discord
from discord import app_commands

import archive
import consult as C
import faq_data

# ---------------------------------------------------------------------------
# Export of what members asked
# ---------------------------------------------------------------------------
LINE_RE = re.compile(r"^\[\d{4}-\d\d-\d\d \d\d:\d\d WIB\] .+? \((\d+)\)( \[BOT\])?:(.*)$")
LOG_RE = re.compile(r"^📖 \*\*(.+?)\*\* \| <@!?(\d+)>")
OWNER_RE = re.compile(r"^Pembuka\s*:.*\((\d+)\)\s*$")


def parse_transcript(text: str) -> list[tuple[str, str]]:
    """Return [(speaker, text)], speaker is 'member', 'admin' or 'bot'. Names and ids are dropped."""
    owner = None
    msgs: list[list] = []
    for line in text.splitlines():
        m = OWNER_RE.match(line)
        if m and owner is None:
            owner = m.group(1)
            continue
        m = LINE_RE.match(line)
        if m:
            uid, is_bot, body = m.group(1), bool(m.group(2)), m.group(3).strip()
            who = "bot" if is_bot else ("member" if uid == owner else "admin")
            msgs.append([who, body])
        elif msgs and not line.lstrip().startswith(("(embed)", "(lampiran")):
            msgs[-1][1] += "\n" + line
    out = []
    for who, body in msgs:
        body = body.strip()
        if body and not body.startswith(("🔔", "⏳ Cek dulu")):
            out.append((who, body))
    return out


def render_ticket(n: int, msgs: list[tuple[str, str]]) -> str | None:
    labels = {"member": "MEMBER", "admin": "ADMIN", "bot": "BOT/AI"}
    if not any(w == "member" and len(b) >= 8 for w, b in msgs):
        return None
    lines = [f"--- Ticket {n} ---"]
    for who, body in msgs:
        lines.append(f"{labels[who]}: {body[:600]}")
    return "\n".join(lines)


@C.konsultasi.command(name="pertanyaan", description="Ekspor pertanyaan member di ticket konsultasi (buat bikin FAQ)")
async def konsultasi_pertanyaan(interaction: discord.Interaction):
    if not C.is_staff(interaction.user):
        await interaction.response.send_message("Command ini cuma buat staff.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True, thinking=True)
    guild = interaction.guild
    tickets: list[str] = []
    seen_archive = 0
    arch = guild.get_channel(archive.ARCHIVE_CHANNEL_ID) if archive.ARCHIVE_CHANNEL_ID else None
    if isinstance(arch, discord.TextChannel):
        async for msg in arch.history(limit=None, oldest_first=True):
            if not msg.content.startswith("💬 **#konsultasi") or not msg.attachments:
                continue
            att = msg.attachments[0]
            try:
                zf = zipfile.ZipFile(io.BytesIO(await att.read()))
                text = zf.read("transcript.txt").decode("utf-8", "replace")
            except Exception:
                continue
            seen_archive += 1
            block = render_ticket(len(tickets) + 1, parse_transcript(text))
            if block:
                tickets.append(block)
    open_count = 0
    for ch in C.ticket_channels(guild):
        owner = await C.ticket_owner(ch)
        msgs = []
        async for m in ch.history(limit=None, oldest_first=True):
            if m.author.bot and not m.content:
                continue
            who = "bot" if m.author.bot else ("member" if m.author.id == owner else "admin")
            if m.content.strip() and not m.content.startswith(("🔔", "⏳ Cek dulu")):
                msgs.append((who, m.content.strip()))
        block = render_ticket(len(tickets) + 1, msgs)
        if block:
            tickets.append(block)
            open_count += 1
    if not tickets:
        await interaction.followup.send(
            "Belum ada pertanyaan yang bisa diekspor. Pastiin ARCHIVE_CHANNEL_ID udah diset dan ada ticket "
            "konsultasi yang pernah ditutup.", ephemeral=True)
        return
    data = ("Pertanyaan member di ticket Konsultasi Akses (nama dan ID dihapus)\n"
            f"Ticket: {len(tickets)} ({seen_archive} dari arsip, {open_count} yang masih kebuka)\n"
            + "=" * 50 + "\n\n" + "\n\n".join(tickets) + "\n")
    await interaction.followup.send(
        f"📖 {len(tickets)} ticket diekspor. Kirim file ini ke gue buat disusun jadi FAQ.",
        file=discord.File(io.BytesIO(data.encode("utf-8")), filename="pertanyaan-konsultasi.txt"), ephemeral=True)


@C.konsultasi.command(name="faq-statistik", description="Lihat pertanyaan FAQ yang paling sering dipilih member")
@app_commands.describe(hari="Berapa hari ke belakang (default 30)")
async def konsultasi_faq_stat(interaction: discord.Interaction, hari: app_commands.Range[int, 1, 365] = 30):
    if not C.is_staff(interaction.user):
        await interaction.response.send_message("Command ini cuma buat staff.", ephemeral=True)
        return
    cid = C.FAQ_LOG_CHANNEL_ID or archive.ARCHIVE_CHANNEL_ID
    ch = interaction.guild.get_channel(cid) if cid else None
    if ch is None:
        await interaction.response.send_message(
            "Channel log FAQ belum diset. Isi `FAQ_LOG_CHANNEL_ID` di Railway (atau `ARCHIVE_CHANNEL_ID`).",
            ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True, thinking=True)
    since = datetime.now(timezone.utc) - timedelta(days=hari)
    me = interaction.client.user.id
    counts: Counter = Counter()
    people: dict[str, set] = {}
    staff_clicks = 0
    async for m in ch.history(limit=20000, after=since):
        if m.author.id != me or not m.content.startswith(C.FAQ_LOG_PREFIX):
            continue
        mt = LOG_RE.match(m.content)
        if not mt:
            continue
        if "🛠 staff" in m.content:
            staff_clicks += 1
            continue
        q, uid = mt.group(1), mt.group(2)
        counts[q] += 1
        people.setdefault(q, set()).add(uid)
    total = sum(counts.values())
    unique = len(set().union(*people.values())) if people else 0
    if not total:
        await interaction.followup.send(
            f"Belum ada member yang milih FAQ dalam {hari} hari terakhir (log: {ch.mention}).", ephemeral=True)
        return
    top = counts.most_common()
    width = max(c for _, c in top)
    lines = []
    for n, (q, c) in enumerate(top, 1):
        bar = "█" * max(1, round(c / width * 10))
        lines.append(f"`{n:>2}.` **{q}**\n      {bar} {c}x • {len(people[q])} member")
    unused = [q for q, _ in faq_data.FAQ if q not in counts]
    desc = "\n".join(lines)[:3800]
    e = discord.Embed(title=f"📊 FAQ paling sering dipilih ({hari} hari)", description=desc, color=C.COLOR)
    e.add_field(name="Ringkasan", value=f"{total} pilihan dari {unique} member"
                + (f" (klik staff nggak dihitung: {staff_clicks})" if staff_clicks else ""), inline=False)
    if unused:
        e.add_field(name="Belum pernah dipilih", value="\n".join(f"• {q}" for q in unused)[:1000], inline=False)
    e.set_footer(text=f"Sumber: log di #{ch.name}")
    await interaction.followup.send(embed=e, ephemeral=True)
