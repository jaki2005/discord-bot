"""
FAQ for Konsultasi Akses.

  Panel button "FAQ"             member picks a question from a dropdown and gets the answer (only they see it)
  /konsultasi pertanyaan         staff: exports what members asked in konsultasi tickets (archived and open)
                                 as an anonymous .txt, to turn the most common questions into FAQ entries

The FAQ itself is the FAQ list below: edit it (question max 100 chars, answer max 1000) and push.
"""

import io
import re
import zipfile

import discord

import archive
import consult as C

COLOR = C.COLOR

# (question, answer). Keep the question under 100 characters, the answer under 1000.
FAQ: list[tuple[str, str]] = [
    ("Bedanya Blueprint sama Mentoring apa?",
     "**Blueprint:** belajar lewat video lengkap plus komunitas eksklusif.\n"
     "**Mentoring Eksklusif:** semua isi Blueprint, ditambah dibimbing langsung sama mentor secara personal "
     "sampai hasil pertama kelihatan.\n\n"
     "Belajar mandiri dengan materi terstruktur: Blueprint. Mau dibimbing personal dan hasil lebih cepat: Mentoring."),
    ("Harga Blueprint dan Mentoring berapa?",
     "**Full Clipping Blueprint:** 1 Bulan Rp229.000, 3 Bulan Rp389.000.\n"
     "**Mentoring Eksklusif:** 1 Bulan Rp389.000, 3 Bulan Rp829.000.\n\n"
     "Member Blueprint aktif yang mau naik ke Mentoring dapat harga upgrade khusus di channel upgrade."),
    ("Gimana cara beli dan bayarnya?",
     "1. Buka tiket di kategori **BUKA AKSES** lewat channel produknya\n"
     "2. Pilih paket dan isi form singkat\n"
     "3. Bayar sesuai nominal lewat **QRIS** di room pembayaran kamu\n"
     "4. Kirim screenshot bukti bayarnya di room itu\n"
     "5. Tim verifikasi maksimal 1x24 jam, lalu akses kamu dibuka"),
    ("Udah bayar tapi akses belum kebuka?",
     "Pastiin screenshot bukti bayarnya udah dikirim di room pembayaran kamu. Verifikasi butuh maksimal "
     "1x24 jam. Kalau udah lewat dari itu, buka ticket **Konsultasi** dan jelasin masalahnya."),
    ("Perlu pengalaman dulu nggak?",
     "Nggak perlu. Materinya nuntun dari setup akun, editing, posting, sampai growth dari nol."),
    ("Harus tampil muka nggak?",
     "Nggak perlu. Clipping itu faceless, klip dan pertumbuhan akunnya yang jadi produk utama."),
    ("Seberapa cepat bisa dapet hasil?",
     "Tergantung eksekusi dan konsistensi kamu. Beberapa member dapet hasil pertama dalam hitungan hari sampai "
     "minggu, tapi hasil tiap orang beda-beda dan nggak ada jaminan. Lihat hasil asli member di channel member win."),
    ("Komunitas Discord-nya gratis?",
     "Iya, gabung Discord NusaKlip gratis. Program berbayar (Blueprint dan Mentoring) baru kalau kamu udah siap."),
]


def faq_embed(i: int | None = None) -> discord.Embed:
    if i is None:
        return discord.Embed(
            title="📖 FAQ Konsultasi",
            description="Pilih pertanyaan di bawah buat lihat jawabannya. "
                        "Kalau belum ketemu, klik **Konsultasi** buat tanya langsung ke tim.",
            color=COLOR)
    q, a = FAQ[i]
    e = discord.Embed(title=f"❓ {q}", description=a, color=COLOR)
    e.set_footer(text="Belum terjawab? Klik tombol Konsultasi di panel buat tanya tim.")
    return e


class FaqSelect(discord.ui.Select):
    def __init__(self):
        super().__init__(
            placeholder="Pilih pertanyaan",
            options=[discord.SelectOption(label=q[:100], value=str(i)) for i, (q, _) in enumerate(FAQ)][:25])

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.edit_message(embed=faq_embed(int(self.values[0])), view=self.view)


class FaqView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=600)
        self.add_item(FaqSelect())


async def send_faq(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(embed=faq_embed(), view=FaqView(), ephemeral=True)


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
