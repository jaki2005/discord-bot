"""FAQ shown as a dropdown inside every Konsultasi ticket. Edit here and push.
Question: max 100 chars. Answer: max about 1000 chars. Channel mentions use <#id>."""

import os

import discord

COLOR = 0xF5A623

PANDUAN_CH = "<#1505853241559093370>"
MEMBER_WIN_CH = "<#1560297872828801104>"
PERPANJANG_CH = "<#" + (os.getenv("RENEW_CHANNEL_ID", "").strip() or "1524784526855897199") + ">"
PROXY_CH = "<#1581239179835088977>"
UPGRADE_CH = "<#1580209832428961862>"
MENTORING_CH = "<#1560280519827136643>"
BLUEPRINT_CH = "<#1509072043516235796>"

FAQ: list[tuple[str, str]] = [
    ("Bedanya Blueprint sama Mentoring apa?",
     "**Full Clipping Blueprint:** belajar sendiri lewat video tutorial yang lengkap plus komunitas eksklusif. "
     "Kalau ada pertanyaan, bisa tanya lewat chat. Nggak ada sesi 1-on-1.\n\n"
     "**Mentoring Eksklusif:** semua isi Blueprint, ditambah dibimbing langsung sama coach lewat sesi 1-on-1 "
     "(private, via voice channel), dari nol sampai payout pertama.\n\n"
     "Belajar mandiri dengan budget terbatas: Blueprint. Mau dibimbing langsung dan lebih cepat: Mentoring."),
    ("Harga paketnya berapa?",
     "**Full Clipping Blueprint:** 1 Bulan Rp229.000, 3 Bulan Rp389.000.\n"
     "**Mentoring Eksklusif:** 1 Bulan Rp389.000, 3 Bulan Rp829.000.\n\n"
     "Isi Mentoring 1 Bulan dan 3 Bulan sama, bedanya cuma durasi. Buat yang mulai dari nol, 3 Bulan biasanya "
     "lebih pas karena waktunya cukup buat warm-up akun dan lihat progres."),
    ("Sistem 1-on-1 di Mentoring gimana?",
     "Sesinya private, cuma kamu dan coach (bukan grup), langsung ngobrol di voice channel. "
     "Nggak wajib on cam.\n\n"
     "Kamu bebas mau sesi kapan aja dan seberapa sering, setiap hari juga boleh. Rata-rata satu sesi sekitar 1 jam. "
     "Di sesi itu kamu bisa tanya apa aja yang masih bingung, misalnya cara edit, views yang stuck, atau pasang "
     "VPN dan proxy, plus laporan dan evaluasi progres."),
    ("Isi Full Clipping Blueprint apa aja?",
     "Seri video belajar clipping dari nol: roadmap lengkap, tutorial editing, setup dan warm-up akun yang benar, "
     "virality dan analytics, cara menjangkau audiens Tier 1, cara keluar dari 0 view jail, cara membangun theme page, "
     "dan penjelasan platform clipping.\n\n"
     "Ditambah komunitas eksklusif, review clip, webinar dan Live Q&A tiap bulan, update peluang campaign, "
     "paket aset (preset, SFX, overlay), dan giveaway."),
    ("Aku masih nol banget, cocok yang mana?",
     "Dua-duanya bisa buat pemula, nggak perlu pengalaman dan nggak perlu tampil muka.\n\n"
     "Kalau kamu butuh didampingi dari awal sampai payout pertama, **Mentoring** lebih cocok. "
     f"Kalau mau belajar sendiri dulu, mulai dari **Blueprint**, dan kamu bisa upgrade ke Mentoring kapan aja. "
     f"Panduan gratis juga ada di {PANDUAN_CH}."),
    ("Perlu laptop atau spek tertentu nggak?",
     "Nggak ada syarat spek khusus. Yang penting perangkatmu bisa dipakai buat ngedit. "
     "Tools dan aset editing yang dibutuhin dibahas di materi Blueprint.\n\n"
     "Kalau kamu cuma punya HP atau punya pertanyaan soal perangkat tertentu, tulis aja di ticket ini."),
    ("Gimana cara beli dan bayarnya?",
     f"1. Buka channel produknya ({BLUEPRINT_CH} atau {MENTORING_CH}) dan pilih paket\n"
     "2. Isi form singkat, nanti kebuka room pembayaran pribadi\n"
     "3. Bayar sesuai nominal lewat **QRIS**\n"
     "4. Kirim screenshot bukti bayar di room itu\n"
     "5. Tim verifikasi maksimal 1x24 jam, lalu akses kamu dibuka"),
    ("Udah bayar tapi akses belum kebuka?",
     "Pastiin screenshot bukti bayarnya udah dikirim di room pembayaran kamu. Verifikasi maksimal 1x24 jam "
     "(jam kerja admin Senin sampai Sabtu, 08.00 sampai 22.00 WIB).\n\n"
     "Kalau udah lewat dari itu, tulis di ticket ini dan klik **Panggil Admin**."),
    ("Gimana cara masuk ke WHOP?",
     "Buat akun WHOP dulu pakai **email yang sama** dengan email yang kamu isi di form pembelian. "
     "Pastiin emailnya aktif dan bisa nerima pesan. Setelah pembayaran diverifikasi, akses ke materinya dibuka "
     "ke akun WHOP itu.\n\nMasih belum bisa masuk? Tulis kendalanya di ticket ini."),
    ("Udah Blueprint, mau upgrade ke Mentoring?",
     f"Bisa. Klik tombol **Upgrade dari Blueprint** di {UPGRADE_CH} (channel ini cuma kelihatan buat member Blueprint aktif).\n\n"
     "**Pegang Blueprint 1 Bulan:** Mentoring 1 Bulan Rp289.000, 3 Bulan Rp629.000.\n"
     "**Pegang Blueprint 3 Bulan:** Mentoring 1 Bulan Rp239.000, 3 Bulan Rp529.000.\n\n"
     "Masa Mentoring dihitung mulai hari kamu upgrade, dan akses Blueprint kamu nggak hilang karena Mentoring "
     "udah termasuk semua materi Blueprint."),
    ("Perlu VPN atau proxy? Dapet dari mana?",
     "VPN atau proxy dipakai buat menargetkan audiens luar negeri (Tier 1), tapi itu **nggak menjamin views**. "
     "Views tetap ditentuin kualitas video, editing, dan konsistensi upload.\n\n"
     "Cara pasang dan pakainya dibahas di materi Blueprint dan bisa ditanyakan di sesi 1-on-1 Mentoring. "
     f"Mau pesan proxy lewat kami? Buka {PROXY_CH}."),
    ("Views stuck di 1K atau kena 0 view jail?",
     "Views stuck biasanya karena skip rate tinggi: 3 detik pertama kurang kuat, editing kurang, humor "
     "nggak nyambung sama budaya penonton luar, atau ada masalah di akunnya.\n\n"
     "0 view jail masih bisa dibenerin (cara keluarnya dibahas di Blueprint). Tapi kalau channel kamu bekas "
     "konten Indonesia, lebih baik tinggalin dan bikin baru. Mau dibedah kasusmu langsung? Itu bisa di sesi 1-on-1 Mentoring."),
    ("Berapa lama sampai dapet hasil?",
     "Tergantung eksekusi dan konsistensi kamu. Beberapa member dapet hasil pertama dalam hitungan hari sampai "
     f"minggu, tapi hasil tiap orang beda-beda dan nggak ada jaminan. Lihat hasil asli member di {MEMBER_WIN_CH}."),
    ("Akses habis, gimana perpanjangnya?",
     f"Perpanjang lewat {PERPANJANG_CH}. Masa aktif baru dihitung dari tanggal habis yang lama, jadi nggak hilang. "
     "Perpanjangan Blueprint Rp199.000 per bulan atau Rp300.000 per 3 bulan, Mentoring sesuai harga paketnya.\n\n"
     "Kalau akses udah habis dan nggak diperpanjang, role dicabut dan kamu jadi NusaKlip Alumni dengan akses ke room alumni."),
]


def faq_embed(i: int) -> discord.Embed:
    q, a = FAQ[i]
    e = discord.Embed(title=f"❓ {q}", description=a, color=COLOR)
    e.set_footer(text="Belum terjawab? Tulis pertanyaanmu di ticket ini, tim admin bakal bales.")
    return e
