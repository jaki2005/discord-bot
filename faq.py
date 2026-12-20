"""
/konsultasi pertanyaan: staff export of what members asked in konsultasi tickets (archived and open) as an
anonymous .txt, to decide what belongs in the FAQ. The FAQ itself lives in faq_data.py and shows as a dropdown
inside every ticket (consult.TicketView).
"""

import io
import re
import zipfile

import discord

import archive
import consult as C

# ---------------------------------------------------------------------------
# Export of what members asked
# ---------------------------------------------------------------------------
LINE_RE = re.compile(r"^\[\d{4}-\d\d-\d\d \d\d:\d\d WIB\] .+? \((\d+)\)( \[BOT\])?:(.*)$")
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
