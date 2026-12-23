"""
Pesan Proxy tickets.

  /proxy panel [channel]   posts the "Pesan Proxy" panel (button opens a form, then a private ticket)

Ticket (member + STAFF_ROLE_ID + bot, in PROXY_CATEGORY_ID):
  header embed with the form answers
  staff buttons: Kirim QRIS (asks for the amount, posts the QRIS image) and
                 Kirim Credential (paste IP:PORT:USERNAME:PASSWORD, one proxy per line; the bot DMs it to the member as
                 separate copy-ready blocks and, only if the DM fails, posts it in the ticket)
  Selesai, tutup ticket (member or staff): transcript goes to ARCHIVE_CHANNEL_ID, then the channel is deleted.
The ticket owner id lives in the channel topic ("... | <user id>").
"""

import os
import re

import discord
from discord import app_commands

import archive
import consult as C
import purchase as P

PROXY_CATEGORY_ID = C._id("PROXY_CATEGORY_ID")
PROXY_CHANNEL_ID = os.getenv("PROXY_CHANNEL_ID", "").strip() or "1581239179835088977"
TOPIC_PREFIX = "🌐 Pesan Proxy"
COLOR = 0x3498DB
MAX_PROXIES = 20  # per credential paste


def owner_of(ch) -> int | None:
    m = re.search(r"\|\s*(\d{15,22})\s*$", ch.topic or "")
    return int(m.group(1)) if m else None


def proxy_channels(guild: discord.Guild) -> list[discord.TextChannel]:
    return [c for c in guild.text_channels if c.topic and c.topic.startswith(TOPIC_PREFIX)]


# ---------------------------------------------------------------------------
# Credential formatting
# ---------------------------------------------------------------------------
def parse_credentials(text: str) -> tuple[list[tuple[str, str, str, str]], list[str]]:
    """IP:PORT:USERNAME:PASSWORD per line. The password may itself contain ':'."""
    ok, bad = [], []
    for raw in text.replace(",", "\n").splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split(":", 3)
        if len(parts) == 4 and parts[1].isdigit() and all(p.strip() for p in parts):
            ok.append(tuple(p.strip() for p in parts))
        else:
            bad.append(line)
    return ok[:MAX_PROXIES], bad


def credential_embed(i: int, total: int, ip: str, port: str, user: str, pw: str) -> discord.Embed:
    e = discord.Embed(title=f"🌐 Proxy {i}" if total > 1 else "🌐 Proxy kamu", color=COLOR)
    e.add_field(name="IP / Host", value=f"```{ip}```", inline=True)
    e.add_field(name="Port", value=f"```{port}```", inline=True)
    e.add_field(name="​", value="​", inline=True)
    e.add_field(name="Username", value=f"```{user}```", inline=True)
    e.add_field(name="Password", value=f"```{pw}```", inline=True)
    e.add_field(name="​", value="​", inline=True)
    e.add_field(name="Format lengkap (IP:PORT:USERNAME:PASSWORD)", value=f"```{ip}:{port}:{user}:{pw}```", inline=False)
    e.add_field(name="Format alternatif (USERNAME:PASSWORD@IP:PORT)", value=f"```{user}:{pw}@{ip}:{port}```", inline=False)
    return e


# ---------------------------------------------------------------------------
# Panel and order form
# ---------------------------------------------------------------------------
def panel_embed() -> discord.Embed:
    return discord.Embed(
        title="🌐 Pesan Proxy",
        description=(
            "Butuh proxy buat akun clipping kamu? Pesan lewat sini.\n\n"
            "**Cara pesan:**\n"
            "1. Klik tombol **Pesan Proxy** di bawah\n"
            "2. Isi form singkat (device yang kamu pakai dan berapa lama mau pakai proxy)\n"
            "3. Admin konfirmasi harga di ticket, lalu kamu bayar via **QRIS**\n"
            "4. Setelah pembayaran diverifikasi, admin kirim detail proxy-nya di ticket yang sama\n\n"
            "📚 **Tutorial cara pasang dan pakai proxy** ada di **Full Clipping Blueprint NusaKlip** di WHOP.\n\n"
            f"🕗 **Jam kerja admin:** {C.WORK_HOURS_TEXT}."
        ),
        color=COLOR,
    )


class OrderForm(discord.ui.Modal, title="Pesan Proxy"):
    device = discord.ui.Label(
        text="Kamu pakai device apa buat clipping?",
        component=discord.ui.Select(
            options=[
                discord.SelectOption(label="HP saja", value="HP saja", emoji="📱"),
                discord.SelectOption(label="HP dan laptop", value="HP dan laptop", emoji="💻"),
            ],
            min_values=1, max_values=1, placeholder="Pilih salah satu",
        ),
    )
    durasi = discord.ui.Label(
        text="Mau pakai proxy berapa lama?",
        component=discord.ui.Select(
            options=[discord.SelectOption(label=f"{n} Bulan", value=f"{n} Bulan", emoji="🗓️") for n in (1, 2, 3)],
            min_values=1, max_values=1, placeholder="Pilih durasi",
        ),
    )
    catatan = discord.ui.Label(
        text="Catatan (opsional)",
        component=discord.ui.TextInput(style=discord.TextStyle.paragraph, required=False, max_length=500,
                                       placeholder="Misalnya: buat TikTok, mau lokasi USA, dll"))

    async def on_submit(self, interaction: discord.Interaction):
        durasi = self.durasi.component.values[0]
        device = self.device.component.values[0]
        guild, member = interaction.guild, interaction.user
        for ch in proxy_channels(guild):
            if owner_of(ch) == member.id:
                await interaction.response.send_message(
                    f"Kamu masih punya ticket proxy yang kebuka: {ch.mention}", ephemeral=True)
                return
        await interaction.response.defer(ephemeral=True, thinking=True)
        category = guild.get_channel(PROXY_CATEGORY_ID) if PROXY_CATEGORY_ID else None
        if not isinstance(category, discord.CategoryChannel):
            category = interaction.channel.category
        staff_role = guild.get_role(C.STAFF_ROLE_ID) if C.STAFF_ROLE_ID else None
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            member: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True,
                                                read_message_history=True, embed_links=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True,
                                                  embed_links=True, read_message_history=True,
                                                  manage_channels=True, manage_messages=True),
        }
        if staff_role:
            overwrites[staff_role] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, attach_files=True, read_message_history=True)
        try:
            ch = await guild.create_text_channel(
                name=f"proxy-{C.slug(member.name)}", category=category, overwrites=overwrites,
                topic=f"{TOPIC_PREFIX} • {member.display_name} | {member.id}",
                reason=f"Ticket pesan proxy oleh {member}")
        except discord.HTTPException as e:
            await interaction.followup.send(f"Gagal bikin ticket ({type(e).__name__}). Tag tim NusaKlip ya.",
                                            ephemeral=True)
            return
        e = discord.Embed(
            title="🌐 Pesan Proxy",
            description=(f"Halo {member.mention}! Pesanan proxy kamu udah masuk. "
                         "Admin bakal konfirmasi harga di sini, lalu kamu bisa bayar via QRIS.\n\n"
                         f"🕗 **Jam kerja admin:** {C.WORK_HOURS_TEXT}."),
            color=COLOR)
        e.add_field(name="Device", value=device)
        e.add_field(name="Durasi", value=durasi)
        note = (self.catatan.component.value or "").strip()
        if note:
            e.add_field(name="Catatan", value=note[:500], inline=False)
        await ch.send(content=f"{member.mention} {C.staff_mention(guild)}", embed=e, view=TicketView(),
                      allowed_mentions=discord.AllowedMentions(users=True, roles=True))
        await interaction.followup.send(f"✅ Ticket kamu udah dibuka: {ch.mention}", ephemeral=True)


class PanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Pesan Proxy", emoji="🌐", style=discord.ButtonStyle.primary,
                       custom_id="nk:proxy:open")
    async def open(self, interaction: discord.Interaction, button: discord.ui.Button):
        for ch in proxy_channels(interaction.guild):
            if owner_of(ch) == interaction.user.id:
                await interaction.response.send_message(
                    f"Kamu masih punya ticket proxy yang kebuka: {ch.mention}", ephemeral=True)
                return
        await interaction.response.send_modal(OrderForm())


# ---------------------------------------------------------------------------
# Inside the ticket
# ---------------------------------------------------------------------------
class QrisForm(discord.ui.Modal, title="Kirim QRIS"):
    nominal = discord.ui.TextInput(label="Total yang harus dibayar (Rp)", placeholder="Contoh: 85000",
                                   max_length=12)

    async def on_submit(self, interaction: discord.Interaction):
        digits = re.sub(r"[^\d]", "", self.nominal.value)
        if not digits or int(digits) <= 0:
            await interaction.response.send_message("Nominalnya harus angka ya.", ephemeral=True)
            return
        owner = owner_of(interaction.channel)
        e = discord.Embed(
            title="💳 Pembayaran Proxy",
            description=(f"Total: **{P.rupiah(int(digits))}**\n\n"
                         "Scan QRIS di bawah (GoPay, OVO, DANA, ShopeePay, atau mobile banking), "
                         "pastikan nominalnya **sama persis**, lalu kirim **screenshot bukti bayarnya** di sini. "
                         "Admin bakal verifikasi dan kirim detail proxy-nya."),
            color=COLOR)
        kwargs = {}
        if P.QRIS_FILE.exists():
            kwargs["file"] = discord.File(P.QRIS_FILE, filename="qris.png")
            e.set_image(url="attachment://qris.png")
        elif P.QRIS_IMAGE_URL:
            e.set_image(url=P.QRIS_IMAGE_URL)
        await interaction.response.send_message(content=f"<@{owner}>" if owner else None, embed=e,
                                                allowed_mentions=discord.AllowedMentions(users=True), **kwargs)


class CredentialForm(discord.ui.Modal, title="Kirim Credential Proxy"):
    data = discord.ui.TextInput(label="IP:PORT:USERNAME:PASSWORD (satu per baris)",
                                style=discord.TextStyle.paragraph, max_length=2000,
                                placeholder="23.182.129.209:49896:username:password")

    async def on_submit(self, interaction: discord.Interaction):
        ok, bad = parse_credentials(self.data.value)
        if not ok:
            await interaction.response.send_message(
                "Nggak ada baris yang formatnya bener. Formatnya `IP:PORT:USERNAME:PASSWORD`.", ephemeral=True)
            return
        owner = owner_of(interaction.channel)
        embeds = [credential_embed(i, len(ok), *c) for i, c in enumerate(ok, 1)]
        intro = ("Proxy kamu udah siap. Salin dari kotak di bawah (ketuk lama di HP, atau klik ikon salin di laptop). "
                 "**Jangan dibagikan ke siapa pun** ya.\n"
                 "📚 Tutorial cara pasang dan pakai proxy ada di **Full Clipping Blueprint NusaKlip** di WHOP.")
        await interaction.response.defer(ephemeral=True)

        # 1) DM the member, so the details survive the ticket being closed right after payment
        dm_ok = False
        member = interaction.guild.get_member(owner) if owner else None
        if member is not None:
            try:
                dm = await member.create_dm()
                await dm.send(content="🌐 **Detail proxy NusaKlip kamu**\n" + intro, embeds=embeds[:10])
                for chunk in range(10, len(embeds), 10):
                    await dm.send(embeds=embeds[chunk:chunk + 10])
                dm_ok = True
            except (discord.Forbidden, discord.HTTPException):
                dm_ok = False

        # 2) In the ticket: only a notice when the DM worked (keeps credentials out of the saved transcript),
        #    the full details when it did not, so the member can still copy them.
        mention = f"<@{owner}> " if owner else ""
        allowed = discord.AllowedMentions(users=True)
        if dm_ok:
            await interaction.channel.send(
                f"{mention}✅ Detail proxy kamu udah dikirim ke **DM**. Cek DM dari NusaKlip AI ya. "
                "Kalau belum masuk, cek folder pesan tersembunyi atau tulis di sini.", allowed_mentions=allowed)
        else:
            await interaction.channel.send(
                f"{mention}{intro}\n⚠️ DM kamu ketutup, jadi detailnya dikirim di sini. "
                "**Salin sekarang** sebelum ticket ditutup.", embeds=embeds[:10], allowed_mentions=allowed)
            for chunk in range(10, len(embeds), 10):
                await interaction.channel.send(embeds=embeds[chunk:chunk + 10])
        note = ("✅ Credential dikirim ke DM member. Ticket aman buat ditutup."
                if dm_ok else
                "⚠️ DM member ketutup, jadi credential diposting di ticket. **Tunggu member nyalin dulu** sebelum nutup ticket.")
        if bad:
            note += (f"\n{len(bad)} baris dilewati karena formatnya nggak sesuai:\n"
                     + "\n".join(f"• `{b[:60]}`" for b in bad[:10]))
        await interaction.followup.send(note, ephemeral=True)


class TicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Kirim QRIS", emoji="💳", style=discord.ButtonStyle.success, custom_id="nk:proxy:qris")
    async def qris(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not C.is_staff(interaction.user):
            await interaction.response.send_message("Tombol ini cuma buat staff.", ephemeral=True)
            return
        await interaction.response.send_modal(QrisForm())

    @discord.ui.button(label="Kirim Credential", emoji="🔑", style=discord.ButtonStyle.primary,
                       custom_id="nk:proxy:cred")
    async def cred(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not C.is_staff(interaction.user):
            await interaction.response.send_message("Tombol ini cuma buat staff.", ephemeral=True)
            return
        await interaction.response.send_modal(CredentialForm())

    @discord.ui.button(label="Selesai, tutup ticket", emoji="✅", style=discord.ButtonStyle.secondary,
                       custom_id="nk:proxy:close")
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not (C.is_staff(interaction.user) or owner_of(interaction.channel) == interaction.user.id):
            await interaction.response.send_message("Kamu nggak bisa nutup ticket ini.", ephemeral=True)
            return
        await interaction.response.send_message("Oke, ticket ditutup. Transkripnya disimpan. 🙏")
        if not await C.close_ticket(interaction.channel, f"ditutup oleh {interaction.user}"):
            await interaction.followup.send("Transkrip gagal disimpan, jadi ticket nggak dihapus.", ephemeral=True)


async def ensure_panel(bot) -> None:
    """Post the panel in the proxy channel if it has none; keep its text current."""
    ch = bot.get_channel(int(PROXY_CHANNEL_ID)) if PROXY_CHANNEL_ID.isdigit() else None
    if not isinstance(ch, discord.TextChannel):
        return
    fresh = panel_embed()
    try:
        async for msg in ch.history(limit=50):
            if msg.author.id == bot.user.id and msg.embeds and msg.embeds[0].title == fresh.title:
                if msg.embeds[0].description != fresh.description:
                    await msg.edit(embed=fresh, view=PanelView())
                return
        await ch.send(embed=fresh, view=PanelView())
        print(f"[proxy] posted panel in #{ch.name}", flush=True)
    except discord.HTTPException as e:
        print(f"[proxy] could not post panel in #{ch.name}: {e}", flush=True)


group = app_commands.Group(name="proxy", description="Ticket Pesan Proxy", guild_only=True,
                           default_permissions=discord.Permissions(manage_guild=True))


@group.command(name="panel", description="Pasang panel Pesan Proxy")
@app_commands.describe(channel="Kosongin buat channel ini")
async def panel(interaction: discord.Interaction, channel: discord.TextChannel | None = None):
    target = channel or interaction.channel
    try:
        await target.send(embed=panel_embed(), view=PanelView())
    except discord.Forbidden:
        await interaction.response.send_message(f"Bot nggak bisa kirim pesan di {target.mention}.", ephemeral=True)
        return
    await interaction.response.send_message(f"Panel Pesan Proxy udah dipasang di {target.mention}.", ephemeral=True)


def setup(bot) -> None:
    bot.tree.add_command(group)
    original_hook = bot.setup_hook

    async def setup_hook():
        await original_hook()
        bot.add_view(PanelView())
        bot.add_view(TicketView())

    bot.setup_hook = setup_hook

    async def _once():
        if not getattr(bot, "_proxy_checked", False):
            bot._proxy_checked = True
            await ensure_panel(bot)

    bot.add_listener(_once, "on_ready")
