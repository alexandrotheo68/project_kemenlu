import json
import os
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import requests
import streamlit as st
from dotenv import load_dotenv

DIR = Path(__file__).parent / "data" / "processed"
YEARS = [str(y) for y in range(2020, 2026)]
NEGARA = {"China": "China", "Japan": "Jepang", "India": "India",
          "United States": "Amerika Serikat", "South Korea": "Korea Selatan"}
load_dotenv(Path(__file__).parent / ".env")
st.set_page_config(page_title="Potensi Ekspor Indonesia", page_icon="🌏", layout="wide")


px.defaults.color_discrete_sequence = ["#4F8EF7", "#2DD4BF", "#F59E0B", "#A78BFA", "#F472B6"]
st.markdown("""<style>
.block-container {padding-top: 3.5rem; max-width: 1250px;}
.hero {background: linear-gradient(120deg, #14365D, #1D5FA8 60%, #0F8B8D); border-radius: 16px;
       padding: 22px 28px; margin-bottom: 18px;}
.hero h1 {color: #fff; margin: 0; padding: 0; font-size: 2rem;}
.hero p {color: #DCEBFA; margin: 6px 0 0;}
section[data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.2);}
[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stMetric"] {border-radius: 14px;}
[data-testid="stMetricValue"] {font-size: 1.7rem;}
[data-baseweb="tag"] {background-color: #1D5FA8 !important;}
.stButton button, .stDownloadButton button {border-radius: 10px; font-weight: 600;}
.stButton button:hover, .stDownloadButton button:hover {border-color: #4F8EF7; color: #4F8EF7;}
[data-testid="stDataFrame"], [data-testid="stExpander"], [data-testid="stChatMessage"] {border-radius: 12px;}
</style>""", unsafe_allow_html=True)


@st.cache_data
def baca(nama):
    df = pd.read_csv(DIR / nama, dtype={"hs_code": str})
    if "hs_code" in df:
        df["hs_code"] = df.hs_code.str.zfill(4)
    if "partner" in df:
        df["negara"] = df.partner.map(NEGARA)
    return df


trade = baca("trade_clean.csv")
wide = baca("export_wide.csv")
skor = baca("skor_prioritas.csv")
final = baca("rekomendasi_final.csv")
rekom = baca("rekomendasi.csv")

AI = "💬 Tanya AI"
MENU = {"📊 Ringkasan": "Kondisi perdagangan dan prioritas saat ini",
        "📈 Tren ekspor": "Perkembangan tiap produk di tiap negara",
        "🎯 Potensi ekspor": "Ranking peluang, bobot bisa diubah",
        "🧩 Pengelompokan": "Hasil K-Means: pola ekspor yang mirip",
        "⭐ Rekomendasi": "Lima prioritas beserta alasannya",
        "🔍 Cek produk": "Rapor satu produk di satu negara",
        "🧪 Simulasi": "Uji seberapa kuat rekomendasinya",
        "✅ Kualitas data": "Pencocokan dengan dataset pembanding",
        "🌐 Pasar dunia": "Pangsa pasar dan pasar alternatif",
        AI: "Tanya jawab soal hasil analisis"}
ss = st.session_state
ss.setdefault("halaman", "📊 Ringkasan")
ss.setdefault("menu", "📊 Ringkasan")


def dari_menu():
    ss.halaman = ss.menu


def ke_ai():
    ss.halaman, ss.menu = AI, None


with st.sidebar:
    st.markdown("## 🌏 Potensi Ekspor")
    st.selectbox("Halaman", [m for m in MENU if m != AI], key="menu", on_change=dari_menu,
                 placeholder="Pilih halaman")
    st.button(AI, on_click=ke_ai, width="stretch",
              type="primary" if ss.halaman == AI else "secondary")
    st.divider()
    with st.expander("🌍 Filter negara"):
        pilih = st.multiselect("Negara", list(NEGARA.values()), default=list(NEGARA.values()),
                               label_visibility="collapsed")
    with st.expander("ℹ️ Tentang data"):
        st.caption(f"UN Comtrade, 2020–2025  \n{len(trade):,} baris transaksi  \n"
                   f"{len(skor)} kombinasi diranking  \nDiambil {str(trade.retrieved_at.max())[:10]}")
    st.download_button("⬇️ Unduh rekomendasi", final.to_csv(index=False), "rekomendasi_final.csv",
                       width="stretch")
halaman = ss.halaman
ss.info = ""  # isi halaman yang sedang dilihat, untuk AI
st.markdown(f'<div class="hero"><h1>{halaman}</h1><p>{MENU[halaman]}</p></div>', unsafe_allow_html=True)
if not pilih:
    st.info("Pilih minimal satu negara di panel kiri.")
    st.stop()
t = trade[trade.negara.isin(pilih)]

if halaman == "📊 Ringkasan":
    total = t.groupby(["year", "trade_flow"]).trade_value.sum().unstack() / 1e9
    akhir, lalu = total.loc[2025], total.loc[2024]
    k1, k2, k3 = (c.container(border=True) for c in st.columns(3))
    k1.metric("Ekspor 2025", f"US$ {akhir.Export:,.1f} miliar", f"{akhir.Export / lalu.Export - 1:+.1%}")
    k2.metric("Impor 2025", f"US$ {akhir.Import:,.1f} miliar", f"{akhir.Import / lalu.Import - 1:+.1%}",
              delta_color="inverse")
    k3.metric("Neraca 2025", f"US$ {akhir.Export - akhir.Import:,.1f} miliar")
    st.plotly_chart(px.bar(total, barmode="group", labels={"value": "Miliar US$", "year": "Tahun"}))
    st.subheader("Negara mana yang surplus dan defisit di 2025?")
    n = t[t.year == 2025].groupby(["negara", "trade_flow"]).trade_value.sum().unstack() / 1e9
    n["neraca"] = n.Export - n.Import
    st.dataframe(n.sort_values("neraca", ascending=False).round(2))

if halaman == "📈 Tren ekspor":
    ex = t[t.trade_flow == "Export"]
    nama = ex.sort_values("year").drop_duplicates("hs_code", keep="last").set_index("hs_code").produk
    urut = ex.groupby("hs_code").trade_value.sum().sort_values(ascending=False).index
    kode = st.selectbox("Produk", urut, format_func=lambda k: f"{k}  {nama[k][:80]}")
    d = ex[ex.hs_code == kode].groupby(["year", "negara"]).trade_value.sum().reset_index()
    d["juta"] = d.trade_value / 1e6
    st.plotly_chart(px.line(d, x="year", y="juta", color="negara", markers=True,
                            labels={"year": "Tahun", "juta": "Juta US$", "negara": "Negara"}))

if halaman == "🎯 Potensi ekspor":
    st.write("Geser bobot untuk melihat apakah urutan prioritas berubah. Patokannya 25 semua.")
    kolom = st.columns(4)
    bobot = {k: c.slider(k.capitalize(), 0, 100, 25, 5) for k, c in
             zip(["nilai", "pertumbuhan", "konsistensi", "kelengkapan"], kolom)}
    if sum(bobot.values()) == 0:
        st.info("Naikkan minimal satu bobot.")
    else:
        s = pd.DataFrame({k: skor[k].rank(pct=True) * 100
                          for k in ["nilai", "pertumbuhan", "konsistensi"]})
        s["kelengkapan"] = skor.kelengkapan * 100
        h = skor.assign(skor=sum(s[k] * w for k, w in bobot.items()) / sum(bobot.values()))
        h = h[h.negara.isin(pilih)].sort_values("skor", ascending=False).head(15)
        st.dataframe(pd.DataFrame({
            "Negara": h.negara, "HS": h.hs_code, "Produk": h.produk,
            "Skor": h.skor.round(1), "Nilai (juta US$)": (h.nilai / 1e6).round(1),
            "Pertumbuhan/tahun (%)": (h.pertumbuhan * 100).round(1),
            "Konsistensi (%)": (h.konsistensi * 100).round(0),
            "Catatan kebijakan": h.catatan_kebijakan.fillna("")}), hide_index=True)

if halaman == "🧩 Pengelompokan":
    profil = baca("profil_cluster.csv").set_index("cluster")
    label, sisa = {}, profil.copy()
    for judul, kol, fungsi in [("Tumbuh sangat cepat, fluktuatif", "volatilitas", "idxmax"),
                               ("Besar dan stabil", "log_nilai", "idxmax"),
                               ("Kecil dan stagnan", "pertumbuhan", "idxmin")]:
        c = getattr(sisa[kol], fungsi)()
        label[c], sisa = judul, sisa.drop(c)
    label.update({c: "Tumbuh konsisten" for c in sisa.index})
    g = skor[skor.negara.isin(pilih)].assign(kelompok=skor.cluster.map(label),
                                             juta=skor.nilai / 1e6, tumbuh=skor.pertumbuhan * 100)
    st.plotly_chart(px.scatter(g, x="juta", y="tumbuh", color="kelompok", log_x=True,
                               hover_data=["negara", "hs_code", "produk"],
                               labels={"juta": "Rata-rata ekspor (juta US$)",
                                       "tumbuh": "Pertumbuhan per tahun (%)"}))
    st.dataframe(g.kelompok.value_counts())
    ev = baca("evaluasi_kmeans.csv")
    st.write("Metode: K-Means, 4 kelompok. Silhouette sekitar 0,3, jadi batas antar kelompok lemah.")
    st.dataframe(ev.round(3), hide_index=True)

if halaman == "⭐ Rekomendasi":
    for r in final[final.negara.isin(pilih)].itertuples():
        st.subheader(f"{r.prioritas}. {r.negara}: {r.produk[:90]} (HS {r.hs_code})")
        uji = rekom[(rekom.partner == r.partner) & (rekom.hs_code == r.hs_code)]
        tahan = (f" Bertahan di top 10 pada {uji.bertahan.iloc[0]} dari {uji.dari.iloc[0]} uji."
                 if len(uji) else "")
        st.write(f"Rata-rata ekspor 2023–2025 US$ {r.nilai / 1e6:,.1f} juta, tumbuh "
                 f"{r.pertumbuhan:.1%} per tahun, naik pada {r.konsistensi:.0%} perubahan tahunan. "
                 f"Skor {r.skor_rata:.1f}.{tahan}")
    st.warning("HS 8541 ke Amerika Serikat berskor tertinggi tetapi tidak direkomendasikan: "
               "mayoritas sel surya, yang kena bea antidumping dan countervailing AS. "
               "Hambatan dagang untuk rekomendasi di atas belum dicek.")
    st.subheader("Seberapa stabil hasilnya?")
    st.dataframe(baca("uji_skenario.csv").rename(columns={"Unnamed: 0": "Skenario"}), hide_index=True)

if halaman == "📊 Ringkasan":
    st.subheader("Produk apa yang paling besar nilainya?")
    a, b = st.columns(2)
    flow = a.radio("Arus", ["Export", "Import"], horizontal=True)
    tahun = b.selectbox("Tahun", list(range(2025, 2019, -1)))
    x = t[(t.trade_flow == flow) & (t.year == tahun)]
    top = x.groupby("hs_code").trade_value.sum().nlargest(10) / 1e9
    label = x.drop_duplicates("hs_code").set_index("hs_code").produk
    fig = px.bar(x=top.values, y=[f"{k} {label[k][:45]}" for k in top.index], orientation="h",
                 labels={"x": "Miliar US$", "y": ""})
    st.plotly_chart(fig.update_yaxes(autorange="reversed"))

if halaman == "🎯 Potensi ekspor":
    st.download_button("Unduh semua skor (CSV)", skor.to_csv(index=False), "skor_prioritas.csv")

if halaman == "🔍 Cek produk":
    a, b = st.columns(2)
    negara = a.selectbox("Negara tujuan", pilih)
    pilihan = skor[skor.negara == negara].sort_values("peringkat")
    nama_hs = pilihan.set_index("hs_code").produk
    hs = b.selectbox("Produk yang diranking", pilihan.hs_code,
                     format_func=lambda k: f"{k}  {nama_hs[k][:70]}")
    r = pilihan[pilihan.hs_code == hs].iloc[0]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Peringkat", f"{r.peringkat} dari {len(skor)}")
    m2.metric("Skor", f"{r.skor_rata:.1f}")
    m3.metric("Pertumbuhan per tahun", f"{r.pertumbuhan:.1%}")
    m4.metric("Konsistensi", f"{r.konsistensi:.0%}")
    if isinstance(r.catatan_kebijakan, str) and r.catatan_kebijakan:
        st.warning(r.catatan_kebijakan)
    ss.info = f"Produk yang sedang dibuka: HS {hs} ke {negara}."
    d = trade[(trade.negara == negara) & (trade.hs_code == hs)]
    d = d.assign(juta=d.trade_value / 1e6).sort_values("year")
    st.plotly_chart(px.line(d, x="year", y="juta", color="trade_flow", markers=True,
                            labels={"year": "Tahun", "juta": "Juta US$", "trade_flow": "Arus"}))


def hitung(tabel, years, bobot):
    v = tabel.set_index(["partner", "hs_code"])[years]
    ada = v.notna()
    awal, akhir = v.bfill(axis=1).iloc[:, 0], v.ffill(axis=1).iloc[:, -1]
    t0 = ada.idxmax(axis=1).astype(int)
    t1 = ada.iloc[:, ::-1].idxmax(axis=1).astype(int)
    naik = pd.DataFrame({y: (v[y] > v[x]).where(ada[y] & ada[x])
                         for x, y in zip(years, years[1:])}).astype(float)
    i = pd.DataFrame({"nilai": v[years[-3:]].mean(axis=1),
                      "pertumbuhan": (akhir / awal) ** (1 / (t1 - t0)) - 1,
                      "konsistensi": naik.mean(axis=1), "kelengkapan": ada.mean(axis=1)})
    i = i[i.nilai >= 10_000_000].dropna()
    nilai = pd.DataFrame({k: i[k].rank(pct=True) * 100
                          for k in ["nilai", "pertumbuhan", "konsistensi"]})
    nilai["kelengkapan"] = i.kelengkapan * 100
    total = sum(nilai[k] * w for k, w in bobot.items()) / sum(bobot.values())
    return total.sort_values(ascending=False, kind="stable")


if halaman == "🧪 Simulasi":
    st.write("Apa yang terjadi pada rekomendasi kalau datanya berubah? "
             "Patokannya bobot rata, semua negara.")
    rata = dict.fromkeys(["nilai", "pertumbuhan", "konsistensi", "kelengkapan"], 1)
    dasar = hitung(wide, YEARS, rata)
    mode = st.radio("Skenario", ["Data 2025 tidak ada", "Satu nilai ekspor berubah",
                                 "Satu indikator dibuang"], horizontal=True)
    if mode == "Data 2025 tidak ada":
        baru = hitung(wide, YEARS[:-1], rata)
    elif mode == "Satu indikator dibuang":
        buang = st.selectbox("Indikator", list(rata))
        baru = hitung(wide, YEARS, {k: 1 for k in rata if k != buang})
    else:
        opsi = list(dasar.index[:30])
        target = st.selectbox("Kombinasi (30 teratas)", opsi, index=5,
                              format_func=lambda k: f"{NEGARA[k[0]]}, HS {k[1]}")
        persen = st.slider("Perubahan nilai 2025 (%)", -90, 200, 100, 10)
        ubah = wide.copy()
        ubah.loc[(ubah.partner == target[0]) & (ubah.hs_code == target[1]), "2025"] *= 1 + persen / 100
        baru = hitung(ubah, YEARS, rata)
        posisi = baru.index.get_loc(target) + 1 if target in baru.index else "tidak diranking"
        st.write(f"Peringkat: {dasar.index.get_loc(target) + 1} menjadi {posisi}.")
    sama = len(set(dasar.index[:10]) & set(baru.index[:10]))
    st.metric("Top 10 yang tetap sama", f"{sama} dari 10")
    ss.info = (f"Simulasi: {mode}. Top 10 yang tetap sama: {sama} dari 10. Top 10 sesudah: "
               + "; ".join(f"{NEGARA[p]} HS {h}" for p, h in baru.head(10).index))
    kiri, kanan = st.columns(2)
    for kolom, judul, s10 in [(kiri, "Sebelum", dasar), (kanan, "Sesudah", baru)]:
        kolom.write(judul)
        kolom.dataframe(pd.DataFrame(
            [(i + 1, NEGARA[p], h, round(v, 1)) for i, ((p, h), v) in enumerate(s10.head(10).items())],
            columns=["#", "Negara", "HS", "Skor"]), hide_index=True)

if halaman == "✅ Kualitas data":
    st.write("Seberapa cocok data API dengan dataset pembanding dari Kemlu (2021–2024)?")
    if (DIR / "perbandingan_kemlu.csv").exists():
        c = baca("perbandingan_kemlu.csv")
        c = c[c.negara.isin(pilih)]
        porsi = (c.status.value_counts(normalize=True) * 100).round(2)
        st.dataframe(porsi.rename("persen"))
        beda = c[c.status == "beda >1%"].assign(
            selisih=lambda d: (d.trade_value - d.nilai_kemlu).abs())
        st.write("20 selisih terbesar (US$)")
        st.dataframe(beda.nlargest(20, "selisih")[
            ["negara", "trade_flow", "hs_code", "year", "trade_value", "nilai_kemlu"]], hide_index=True)
    else:
        st.info("Jalankan 02_eda_etl.ipynb dulu supaya perbandingan_kemlu.csv terbentuk.")

if halaman == "🌐 Pasar dunia":
    if not (DIR / "pasar_dunia.csv").exists():
        st.info("Jalankan 04_pasar_dunia.ipynb dulu.")
    else:
        pasar = baca("pasar_dunia.csv")
        st.caption("Dataset pembanding dari Kemlu, data 2024, semua negara. Pelengkap, tidak mengubah ranking.")

        st.subheader("Seberapa besar pangsa kita di pasar rekomendasi?")
        nama_file = {"United States": "United States of America", "South Korea": "Korea Republic of"}
        baris = []
        for r in final.itertuples():
            m = pasar[(pasar.negara == nama_file.get(r.partner, r.partner)) & (pasar.hs_code == r.hs_code)]
            if len(m):
                m = m.iloc[0]
                baris.append({"Negara": NEGARA[r.partner], "HS": r.hs_code,
                              "Impor negara itu (juta US$)": round(m.impor_2024 / 1e6, 1),
                              "Dari Indonesia (juta US$)": round(m.ekspor_indo / 1e6, 1),
                              "Pangsa (%)": round(m.pangsa * 100, 1)})
        st.dataframe(pd.DataFrame(baris), hide_index=True)

        st.subheader("Negara mana yang bisa jadi pasar alternatif?")
        nama_hs = pasar.drop_duplicates("hs_code").set_index("hs_code").produk
        kode_list = sorted(nama_hs.index)
        a, b = st.columns(2)
        hs = a.selectbox("Produk", kode_list, index=kode_list.index("8541") if "8541" in kode_list else 0,
                         format_func=lambda k: f"{k}  {str(nama_hs[k])[:70]}", key="hs_dunia")
        maks = b.slider("Pangsa Indonesia paling tinggi (%)", 1, 100, 5)
        d = pasar[(pasar.hs_code == hs) & (pasar.pangsa * 100 <= maks)].nlargest(15, "impor_2024")
        st.dataframe(pd.DataFrame({
            "Negara": d.negara, "Impor 2024 (juta US$)": (d.impor_2024 / 1e6).round(1),
            "Dari Indonesia (juta US$)": (d.ekspor_indo / 1e6).round(1),
            "Pangsa (%)": (d.pangsa * 100).round(2),
            "Pertumbuhan impor per tahun (%)": (d.pertumbuhan_impor * 100).round(1)}), hide_index=True)
        st.write("Impor besar belum berarti mudah dimasuki. Tarif, aturan, dan jarak belum dihitung.")

if halaman == "📊 Ringkasan":
    a, b = st.columns([2, 3])
    with a:
        st.subheader("Ke mana ekspor 2025 pergi?")
        d = t[(t.year == 2025) & (t.trade_flow == "Export")].groupby("negara").trade_value.sum()
        st.plotly_chart(px.pie(values=d.values, names=d.index, hole=0.55))
    with b:
        st.subheader("Prioritas saat ini")
        for r in final[final.negara.isin(pilih)].itertuples():
            with st.container(border=True):
                st.markdown(f"**{r.prioritas}. {r.negara}, HS {r.hs_code}**  \n{r.produk[:95]}")
                st.caption(f"Skor {r.skor_rata:.1f} · US$ {r.nilai / 1e6:,.0f} juta · "
                           f"tumbuh {r.pertumbuhan:.1%} per tahun")


def rapi(df):
    """Format angka dulu, supaya AI tidak perlu mengubah satuan sendiri."""
    d = df.copy()
    for k, f in {"skor_rata": lambda v: f"{v:.1f}", "nilai": lambda v: f"US$ {v / 1e6:,.1f} juta",
                 "pertumbuhan": lambda v: f"{v:.1%} per tahun", "konsistensi": lambda v: f"{v:.0%}",
                 "kelengkapan": lambda v: f"{v:.0%}"}.items():
        if k in d:
            d[k] = d[k].map(f)
    return d.to_csv(index=False)


KATA = {"baterai": ["8507"], "aki": ["8507"], "batu bara": ["2701"], "batubara": ["2701"],
        "nikel": ["7501", "7502"], "sawit": ["1511"], "minyak": ["1511", "1516"], "baja": ["7219", "7218"],
        "besi": ["7202"], "ferro": ["7202"], "semikonduktor": ["8541"], "panel surya": ["8541"],
        "aluminium": ["7601"], "kakao": ["1804"], "cokelat": ["1804"], "perhiasan": ["7113"],
        "tembaga": ["7403"], "karet": ["4001"], "sepatu": ["6403", "6404"], "kopi": ["0901"],
        "udang": ["0306"], "mobil": ["8703"], "mesin listrik": ["8543"]}


def kode_ditanya(tanya):
    teks = tanya.lower()
    kode = [k for k in re.findall(r"\b\d{4}\b", teks) if k not in YEARS]
    for kata, daftar in KATA.items():
        if re.search(rf"\b{kata}\b", teks):
            kode += daftar
    return list(dict.fromkeys(kode))


KELOMPOK = {}


def nama_kelompok():
    p_ = baca("profil_cluster.csv").set_index("cluster")
    label, sisa = {}, p_.copy()
    for judul, kol, fungsi in [("Tumbuh sangat cepat, naik turun", "volatilitas", "idxmax"),
                               ("Besar dan stabil", "log_nilai", "idxmax"),
                               ("Kecil dan jalan di tempat", "pertumbuhan", "idxmin")]:
        c = getattr(sisa[kol], fungsi)()
        label[c], sisa = judul, sisa.drop(c)
    label.update({c: "Tumbuh konsisten" for c in sisa.index})
    return label


def juta(v):
    return "-" if pd.isna(v) else f"US$ {v / 1e6:,.1f} juta"


def tabel_skor(d):
    label = nama_kelompok()
    return pd.DataFrame({
        "Peringkat": d.peringkat, "Negara": d.partner.map(NEGARA), "HS": d.hs_code,
        "Produk": d.produk.str[:60], "Skor": d.skor_rata.map("{:.1f}".format),
        "Rata-rata ekspor 2023-2025": d.nilai.map(juta),
        "Pertumbuhan per tahun": d.pertumbuhan.map("{:.1%}".format),
        "Tahun yang naik": d.konsistensi.map("{:.0%}".format),
        "Data lengkap": d.kelengkapan.map("{:.0%}".format),
        "Kelompok": d.cluster.map(label), "Catatan": d.catatan_kebijakan.fillna("-")})


def total_dagang():
    t_ = trade.groupby(["negara", "year", "trade_flow"]).trade_value.sum().unstack().div(1e9)
    t_["Neraca"] = t_.Export - t_.Import
    return t_.round(2).reset_index().rename(columns={
        "negara": "Negara", "year": "Tahun", "Export": "Ekspor (miliar US$)",
        "Import": "Impor (miliar US$)", "Neraca": "Neraca (miliar US$)"})


def nilai_produk(kode):
    d = trade[trade.hs_code.isin(kode)]
    if d.empty:
        return None
    t_ = d.pivot_table(index=["hs_code", "negara", "trade_flow"], columns="year",
                       values="trade_value", aggfunc="sum").div(1e6).round(1).reset_index()
    t_["trade_flow"] = t_.trade_flow.map({"Export": "Ekspor", "Import": "Impor"})
    t_.columns = ["HS", "Negara", "Arus"] + [f"{y} (juta US$)" for y in t_.columns[3:]]
    return t_


def produk_teratas():
    d = trade[trade.year == 2025]
    nama = d.drop_duplicates("hs_code").set_index("hs_code").produk
    g_ = d.groupby(["negara", "trade_flow", "hs_code"]).trade_value.sum()
    baris = [{"Negara": n_, "Arus": "Ekspor" if f_ == "Export" else "Impor", "HS": k,
              "Produk": str(nama[k])[:50], "Nilai 2025": juta(v)}
             for (n_, f_), x in g_.groupby(level=[0, 1])
             for k, v in x.droplevel([0, 1]).nlargest(5).items()]
    return pd.DataFrame(baris)


PENGETAHUAN = """
Studi kasus: technical test Kemlu, mencari negara dan komoditas potensial ekspor Indonesia.
Akuisisi: API UN Comtrade, reporter Indonesia, 5 partner, 2020-2025, ekspor dan impor, semua HS 4 digit,
60 panggilan. Disimpan di MySQL dengan unique key sehingga bisa dijalankan ulang tanpa duplikasi.
Gagal dicoba ulang dan dicatat di tabel log. Data mentah disimpan sebagai JSON.
ETL: cek duplikat, nilai kosong dan negatif; kode 9999 dibuang; tahun tanpa data dibiarkan kosong;
komoditas harus punya minimal 5 dari 6 tahun di kelima negara (430 komoditas).
Skor: nilai ekspor rata-rata 2023-2025, pertumbuhan per tahun, konsistensi naik, kelengkapan data,
bobot sama 25%. Pembanding bobot 35/30/25/10 menghasilkan top 10 yang sama.
Hanya rata-rata minimal US$10 juta yang diranking (566 kombinasi).
K-Means 4 kelompok dengan fitur nilai (log), pertumbuhan, konsistensi, volatilitas; silhouette sekitar 0,3
sehingga pemisahan kelompok lemah. K-Means dipakai untuk membedakan strategi, bukan untuk meramal.
Uji: tanpa data 2025 top 5 tetap tetapi top 10 hanya 5 yang sama; membuang indikator nilai paling
mengubah hasil; satu nilai naik 100% bisa menggeser peringkat.
Verifikasi: 88,5% baris cocok (selisih <=1%) dengan dataset pembanding dari Kemlu 2021-2024.
Kebijakan: HS 8541 ke AS hampir seluruhnya sel surya di 2025 dan kena bea antidumping serta
countervailing AS (order 9 November 2026), jadi tidak direkomendasikan.
Keterbatasan: 2020 tahun pandemi; nilai nominal ikut harga; hanya 6 titik tahunan; tarif dan aturan
negara tujuan belum dicek untuk produk lain; data tidak memuat penyebab naik turun.
"""


def proyeksi(kode):
    """Perkiraan 2026 sederhana, beserta seberapa sering metodenya meleset."""
    v = wide.set_index(["partner", "hs_code"])[YEARS]

    def tren(tabel):
        x = np.arange(tabel.shape[1])
        y = tabel.T.interpolate(limit_direction="both").to_numpy()
        a, b = np.polyfit(x, y, 1)
        return pd.Series(np.maximum(a * len(x) + b, 0), index=tabel.index)

    uji = v.loc[pd.MultiIndex.from_frame(skor[["partner", "hs_code"]])].dropna()
    salah_tren = (tren(uji[YEARS[:-1]]) / uji["2025"] - 1).abs().median()
    salah_tetap = (uji["2024"] / uji["2025"] - 1).abs().median()
    d = v[v.index.get_level_values("hs_code").isin(kode)
          | v.index.isin(list(zip(final.partner, final.hs_code)))].dropna(subset=["2025"])
    hasil = pd.DataFrame({
        "Negara": [NEGARA[p] for p, _ in d.index], "HS": [h for _, h in d.index],
        "Nyata 2025": d["2025"].map(juta).values,
        "Perkiraan 2026 kalau tetap": d["2025"].map(juta).values,
        "Perkiraan 2026 ikut tren": tren(d).map(juta).values})
    catatan = (f"Uji menebak 2025, median meleset: ikut tren {salah_tren:.0%}, "
               f"anggap tetap {salah_tetap:.0%}.")
    return catatan, hasil


def uji_rapi():
    u = baca("uji_skenario.csv")
    return pd.DataFrame({
        "Skenario": u.iloc[:, 0], "Top 5 tetap": u["top5 sama"].map(lambda v: f"{v:.0f} dari 5"),
        "Top 10 tetap": u["top10 sama"].map(lambda v: f"{v:.0f} dari 10"),
        "Kemiripan urutan (0-1)": u.spearman.round(2)})


def pangsa_rekomendasi():
    if not (DIR / "pasar_dunia.csv").exists():
        return None
    pasar = baca("pasar_dunia.csv")
    nama_file = {"United States": "United States of America", "South Korea": "Korea Republic of"}
    baris = []
    for r in final.itertuples():
        m = pasar[(pasar.negara == nama_file.get(r.partner, r.partner)) & (pasar.hs_code == r.hs_code)]
        if len(m):
            m = m.iloc[0]
            baris.append({"Negara": NEGARA[r.partner], "HS": r.hs_code, "Impor negara itu 2024": juta(m.impor_2024),
                          "Dari Indonesia 2024": juta(m.ekspor_indo), "Pangsa kita": f"{m.pangsa:.1%}"})
    return pd.DataFrame(baris)


def konteks(tanya):
    """Semua angka yang boleh dipakai AI. Dihitung dari file hasil, bukan oleh AI."""
    kode = kode_ditanya(tanya)
    urut = skor.sort_values("peringkat")
    catatan, perkiraan = proyeksi(kode)
    bagian = {
        "Rekomendasi prioritas": tabel_skor(final).assign(Prioritas=final.prioritas.values),
        "Produk yang ditanyakan": tabel_skor(urut[urut.hs_code.isin(kode)].head(20)),
        "Nilai per tahun produk yang ditanyakan": nilai_produk(kode),
        "25 peringkat teratas": tabel_skor(urut.head(25)),
        "Perdagangan per negara": total_dagang(),
        "5 produk terbesar 2025": produk_teratas(),
        "Pangsa pasar di rekomendasi": pangsa_rekomendasi(),
        "Uji kekuatan hasil": uji_rapi(),
        "Perkiraan 2026": perkiraan,
        "Catatan perkiraan": catatan,
        "Pengetahuan proyek": PENGETAHUAN.strip(),
    }
    bagian = {k: v for k, v in bagian.items() if v is not None and len(v)}
    st.session_state.bagian = bagian
    return "\n\n".join(f"### {k}\n{v if isinstance(v, str) else v.to_csv(index=False)}"
                         for k, v in bagian.items())


def tampil_data():
    bagian = st.session_state.get("bagian")
    if not bagian:
        return
    with st.expander("📋 Data yang diberikan ke AI"):
        judul = st.selectbox("Pilih bagian", list(bagian), key="bagian_data")
        isi = bagian[judul]
        if isinstance(isi, str):
            st.markdown(isi.replace("$", "\\$"))
        else:
            st.dataframe(isi, hide_index=True, width="stretch")


ATURAN = """Kamu analis ekspor yang menjawab pertanyaan atasan. Bahasa Indonesia sehari-hari,
langsung ke jawaban di kalimat pertama, maksimal 6 kalimat kecuali diminta rinci.
Selalu beri jawaban yang berguna, dengan aturan:
1. Fakta dan angka HANYA dari DATA, tulis apa adanya.
2. Prediksi: pakai bagian Proyeksi 2026. Awali dengan "Perkiraan:", sebutkan kedua angka sebagai rentang
   dan seberapa sering metodenya meleset. Jangan membuat angka prediksi sendiri.
3. Strategi, penyebab, atau hal di luar DATA: boleh pakai pengetahuan umum, tanpa angka baru,
   dan awali dengan "Pendapat (di luar data, perlu dicek):".
4. Kalau pertanyaannya minta angka yang tidak ada, katakan singkat lalu beri informasi terdekat.
Bagian "Halaman yang dibuka" berisi grafik dan tabel di layar pengguna.
Jangan pakai istilah teknis seperti CAGR atau percentile."""


def cadangan(tanya):
    """Jawaban tanpa AI, langsung dari data, dipakai kalau Gemini gagal."""
    kode = kode_ditanya(tanya)
    d = skor[skor.hs_code.isin(kode)].sort_values("peringkat").head(5)
    judul = "Data produk yang kamu tanyakan:"
    if d.empty:
        d, judul = final, "Lima prioritas saat ini:"
    baris = [f"- **{NEGARA[r.partner]}, HS {r.hs_code}** ({r.produk[:60]}): rata-rata US$ {r.nilai / 1e6:,.0f} juta, "
             f"tumbuh {r.pertumbuhan:.1%} per tahun, skor {r.skor_rata:.1f}." for r in d.itertuples()]
    return ("*AI sedang tidak bisa dihubungi, jadi ini ringkasan langsung dari data.*\n\n"
            + judul + "\n" + "\n".join(baris))


def tanya_ai(riwayat, data):
    kunci = os.getenv("GEMINI_API_KEY")
    if not kunci:
        try:  # di Streamlit Cloud key disimpan di menu Secrets
            kunci = st.secrets["GEMINI_API_KEY"]
        except (KeyError, FileNotFoundError):
            pass
    if not kunci:
        yield cadangan(riwayat[-1]["content"])
        return
    isi = [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
           for m in riwayat[-8:]]
    badan = {"system_instruction": {"parts": [{"text": f"{ATURAN}\n\nDATA:\n{data}"}]}, "contents": isi}
    utama = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    model = [utama, "gemini-3.8-flash", utama]
    pesan = ""
    for nama in model:
        keluar = False
        try:
            with requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{nama}:streamGenerateContent?alt=sse",
                    headers={"x-goog-api-key": kunci}, json=badan, timeout=45, stream=True) as r:
                if r.ok:
                    r.encoding = "utf-8"
                    for baris in r.iter_lines(decode_unicode=True):
                        if not baris.startswith("data:"):
                            continue
                        for c in json.loads(baris[5:]).get("candidates", [])[:1]:
                            for b in c.get("content", {}).get("parts", []):
                                if b.get("text"):
                                    keluar = True
                                    yield b["text"]
                    if keluar:
                        return
                pesan = f"HTTP {r.status_code}"
        except requests.Timeout:
            pesan = "Server Gemini terlalu lama merespons, coba kirim lagi."
        except (requests.RequestException, ValueError) as e:
            pesan = type(e).__name__
        if keluar:
            yield "\n\n*(Jawaban terputus, coba kirim lagi.)*"
            return
    print("Gemini gagal:", pesan)
    yield cadangan(riwayat[-1]["content"])


if halaman == "💬 Tanya AI":
    st.caption("AI menjelaskan angka hasil analisis. Jawabannya bisa salah, cek ke tab data.")
    st.session_state.setdefault("chat", [])
    contoh = ["Kenapa baterai ke Korea direkomendasikan?", "Kenapa HS 8541 ke AS tidak diprioritaskan?",
              "Kira-kira 2026 baterai ke Korea berapa?"]
    klik = None
    for kolom, q in zip(st.columns(3), contoh):
        if kolom.button(q, width="stretch"):
            klik = q
    for m in st.session_state.chat:
        st.chat_message(m["role"]).markdown(m["content"])
    q = st.chat_input("Tanya soal hasil analisis, sebut kode HS kalau perlu") or klik
    if q:
        st.chat_message("user").markdown(q)
        st.session_state.chat.append({"role": "user", "content": q})
        data = konteks(q)
        with st.chat_message("assistant"), st.spinner("Menjawab..."):
            jawab = st.write_stream(tanya_ai(st.session_state.chat, data))
        st.session_state.chat.append({"role": "assistant", "content": jawab})
    tampil_data()


@st.fragment
def chat_melayang(nama_halaman):
    """Chat kecil di pojok. Riwayatnya sama dengan halaman Tanya AI."""
    with st.container(key="apung"):
        with st.popover("💬 Tanya AI"):
            st.caption(f"Sedang di: {nama_halaman}. Jawaban AI bisa salah.")
            ukuran = st.radio("Ukuran kotak", ["Kecil", "Sedang", "Besar", "Lebar penuh"], index=1,
                              horizontal=True, key="ukuran_chat")
            lebar, tinggi = {"Kecil": ("360px", 220), "Sedang": ("460px", 330),
                             "Besar": ("680px", 480), "Lebar penuh": ("94vw", 520)}[ukuran]
            st.markdown(f"""<style>[data-testid="stPopoverBody"] {{width: min({lebar}, 94vw) !important;
                max-width: 94vw !important; max-height: 85vh !important;}}</style>""",
                        unsafe_allow_html=True)
            kotak = st.container(height=tinggi)
            q = st.chat_input("Tanya soal halaman ini", key="tanya_apung")
            for m in ss.get("chat", [])[-6:]:
                kotak.chat_message(m["role"]).markdown(m["content"])
            if q:
                ss.setdefault("chat", []).append({"role": "user", "content": q})
                kotak.chat_message("user").markdown(q)
                data = konteks(f"{q} {ss.info}") + f"\n\n### Halaman yang dibuka\n{nama_halaman}. {ss.info}"
                with kotak.chat_message("assistant"), st.spinner("Menjawab..."):
                    jawab = st.write_stream(tanya_ai(ss.chat, data))
                ss.chat.append({"role": "assistant", "content": jawab})


def isi_halaman():
    """Teks pengganti grafik dan tabel yang sedang tampil, karena AI tidak bisa melihat layar."""
    g = globals()
    if halaman.endswith("Ringkasan"):
        return (f"Kartu di atas: ekspor 2025 US$ {akhir.Export:.1f} miliar ({akhir.Export / lalu.Export - 1:+.1%}), "
                f"impor US$ {akhir.Import:.1f} miliar ({akhir.Import / lalu.Import - 1:+.1%}), "
                f"neraca US$ {akhir.Export - akhir.Import:.1f} miliar.\n"
                f"Grafik batang 1: ekspor vs impor per tahun (miliar US$)\n{total.round(1).to_csv()}"
                f"Tabel neraca 2025 per negara (miliar US$)\n{n.round(2).to_csv()}"
                f"Grafik 10 produk terbesar, {flow} {tahun} (miliar US$)\n"
                + "".join(f"HS {k} {str(label[k])[:80]}: {v:.2f}\n" for k, v in top.items()) +
                f""
                f"Diagram lingkaran tujuan ekspor 2025 (juta US$)\n{(d / 1e6).round(1).to_csv()}")
    if halaman.endswith("Tren ekspor"):
        return f"Grafik garis ekspor HS {kode} per negara (juta US$)\n{d[['year', 'negara', 'juta']].round(1).to_csv(index=False)}"
    if halaman.endswith("Potensi ekspor") and "h" in g:
        return f"Bobot: {bobot}. Tabel 15 teratas:\n" + "\n".join(
            f"{i}. {r.negara}, HS {r.hs_code}, skor {r.skor:.1f}" for i, r in enumerate(h.itertuples(), 1))
    if halaman.endswith("Pengelompokan"):
        return (f"Grafik sebar: sumbu datar rata-rata ekspor, sumbu tegak pertumbuhan, warna = kelompok.\n"
                f"Jumlah per kelompok:\n{g['g'].kelompok.value_counts().to_csv()}"
                f"Evaluasi K-Means:\n{ev.round(3).to_csv(index=False)}")
    if halaman.endswith("Cek produk"):
        return (f"Produk dibuka: HS {hs} ke {negara}, peringkat {r.peringkat} dari {len(skor)}, skor {r.skor_rata:.1f}.\n"
                f"Grafik garis ekspor dan impor (juta US$)\n{d[['year', 'trade_flow', 'juta']].round(1).to_csv(index=False)}")
    if halaman.endswith("Simulasi"):
        return (f"Skenario: {mode}. Top 10 yang tetap sama: {sama} dari 10.\nTop 10 sebelum: "
                + "; ".join(f"{NEGARA[a]} HS {b}" for a, b in dasar.head(10).index)
                + "\nTop 10 sesudah: " + "; ".join(f"{NEGARA[a]} HS {b}" for a, b in baru.head(10).index))
    if halaman.endswith("Kualitas data") and "porsi" in g:
        return f"Persentase kecocokan API dengan dataset Kemlu:\n{porsi.to_csv()}"
    if halaman.endswith("Pasar dunia") and "maks" in g:
        return (f"Pangsa di pasar rekomendasi:\n{pd.DataFrame(baris).to_csv(index=False)}"
                f"Pasar alternatif HS {hs}, pangsa maksimal {maks}% (nilai US$, pangsa pecahan):\n"
                f"{d[['negara', 'impor_2024', 'ekspor_indo', 'pangsa']].to_csv(index=False)}")
    return "Halaman ini berisi daftar rekomendasi dan hasil uji konsistensi."


if halaman != AI:
    st.markdown("""<style>
    .st-key-apung {position: fixed; right: 24px; bottom: 24px; width: auto !important; z-index: 1000;}
    .st-key-apung button {background: #1D5FA8; color: #fff; border: 0; border-radius: 999px;
                          padding: 10px 20px; box-shadow: 0 6px 18px rgba(0,0,0,.35);}
    [data-testid="stPopoverBody"] {width: min(430px, 92vw);}
    .block-container {padding-bottom: 6rem;}
    </style>""", unsafe_allow_html=True)
    ss.info = isi_halaman()
    chat_melayang(halaman)
