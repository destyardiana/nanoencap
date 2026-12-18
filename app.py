import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="NanoEncap", page_icon="🧪", layout="wide")

# ---------------- DATA ----------------
# Nilai logP/sifat bersifat perkiraan literatur; verifikasi ulang sebelum dipakai di laporan.
# Skala sensitivitas: 0 = stabil, 3 = sangat sensitif.
SENYAWA = {
    "Kurkumin":        dict(logP=3.2, kelarutan="Sangat rendah dalam air; larut etanol, DMSO", panas=1, cahaya=3, oksigen=2, ph=2),
    "Beta-karoten":    dict(logP=7.0, kelarutan="Tidak larut air; larut minyak/pelarut organik", panas=2, cahaya=3, oksigen=3, ph=1),
    "Likopen":         dict(logP=7.0, kelarutan="Tidak larut air; larut minyak/pelarut organik", panas=2, cahaya=3, oksigen=3, ph=1),
    "Kuersetin":       dict(logP=1.8, kelarutan="Rendah dalam air; larut etanol", panas=1, cahaya=2, oksigen=2, ph=2),
    "Antosianin":      dict(logP=-1.0, kelarutan="Larut air, stabil pada pH asam", panas=3, cahaya=3, oksigen=2, ph=3),
    "Asam askorbat":   dict(logP=-1.9, kelarutan="Sangat larut air", panas=3, cahaya=2, oksigen=3, ph=2),
    "EGCG":            dict(logP=1.2, kelarutan="Larut air", panas=2, cahaya=2, oksigen=3, ph=3),
    "Minyak ikan (DHA/EPA)": dict(logP=6.5, kelarutan="Tidak larut air; fase minyak", panas=2, cahaya=2, oksigen=3, ph=1),
}

# Skor heuristik 1-5 (pedoman awal, bukan nilai eksperimen)
PENYALUT = {
    "Kitosan":       dict(hidrofilik=3, lipofilik=3, tahan_asam=2, pelepasan=4, proteksi_o2=3, tahan_panas=3,
                          catatan="Polikation, larut asam encer; mukoadhesif dan antimikroba."),
    "Alginat":       dict(hidrofilik=5, lipofilik=2, tahan_asam=4, pelepasan=4, proteksi_o2=3, tahan_panas=2,
                          catatan="Membentuk gel dengan Ca2+; stabil pada asam, mengembang pada pH netral."),
    "Gelatin":       dict(hidrofilik=3, lipofilik=4, tahan_asam=2, pelepasan=3, proteksi_o2=4, tahan_panas=2,
                          catatan="Protein amfifilik, pembentuk film dan emulsifier; baik untuk koaservasi."),
    "Maltodekstrin": dict(hidrofilik=4, lipofilik=2, tahan_asam=3, pelepasan=2, proteksi_o2=3, tahan_panas=5,
                          catatan="Karbohidrat murah, cocok untuk pengeringan; sering dikombinasi gum arab/protein."),
}

# polaritas: skor kecocokan 0-5 untuk hidrofilik/lipofilik/amfifilik
METODE = {
    "Spray drying":        dict(suhu="Tinggi", polaritas=dict(hidrofilik=5, lipofilik=4, amfifilik=4),
                                cocok=["Maltodekstrin", "Gelatin"], skala="Mudah di-scale-up industri",
                                catatan="Cepat dan ekonomis; kurang cocok untuk senyawa peka panas."),
    "Gelasi ionik":        dict(suhu="Rendah", polaritas=dict(hidrofilik=5, lipofilik=2, amfifilik=3),
                                cocok=["Alginat", "Kitosan"], skala="Skala lab hingga menengah",
                                catatan="Kondisi lunak; lipofilik perlu diemulsikan lebih dulu."),
    "Koaservasi kompleks": dict(suhu="Rendah", polaritas=dict(hidrofilik=2, lipofilik=5, amfifilik=4),
                                cocok=["Gelatin", "Alginat", "Kitosan"], skala="Menengah",
                                catatan="Efisiensi tinggi untuk minyak/lipofilik; sensitif pH dan rasio polimer."),
    "Freeze drying":       dict(suhu="Rendah", polaritas=dict(hidrofilik=5, lipofilik=3, amfifilik=4),
                                cocok=["Maltodekstrin", "Gelatin"], skala="Terbatas (biaya energi tinggi)",
                                catatan="Melindungi senyawa peka panas; biaya mahal."),
    "Emulsifikasi (nanoemulsi)": dict(suhu="Rendah", polaritas=dict(hidrofilik=1, lipofilik=5, amfifilik=4),
                                cocok=["Gelatin", "Kitosan", "Maltodekstrin"], skala="Lab hingga menengah",
                                catatan="Menghasilkan ukuran nano; perlu emulsifier dan homogenizer."),
}

def klasifikasi(logp: float) -> str:
    if logp >= 2:
        return "lipofilik"
    if logp <= 0:
        return "hidrofilik"
    return "amfifilik"

def skor_penyalut(pol, s, target_lepas, target_asam):
    out = {}
    for nama, p in PENYALUT.items():
        fit = (p["hidrofilik"] + p["lipofilik"]) / 2 if pol == "amfifilik" else p[pol]
        skor = 3 * fit + s["oksigen"] * p["proteksi_o2"] / 3 * 1.5
        skor += 2 * p["pelepasan"] if target_lepas else 0
        skor += 2 * p["tahan_asam"] if target_asam else 0
        maks = 3 * 5 + 3 * 1.5 * 5 / 3 + (10 if target_lepas else 0) + (10 if target_asam else 0)
        out[nama] = round(100 * skor / maks, 1)
    return dict(sorted(out.items(), key=lambda x: -x[1]))

def skor_metode(pol, s, top_penyalut):
    out = {}
    for nama, m in METODE.items():
        skor = 3 * m["polaritas"][pol]
        if m["suhu"] == "Tinggi":
            skor -= 4 * s["panas"]
        if top_penyalut in m["cocok"]:
            skor += 5
        out[nama] = skor
    mn, mx = min(out.values()), max(out.values())
    return dict(sorted({k: round(100 * (v - mn) / (mx - mn + 1e-9), 1) for k, v in out.items()}.items(),
                       key=lambda x: -x[1]))

# ---------------- UI ----------------
st.title("🧪 NanoEncap")
st.caption("Sistem pendukung pemilihan metode dan bahan enkapsulasi senyawa bioaktif untuk nanoteknologi pangan")

tab1, tab2, tab3, tab4 = st.tabs(["Analisis Senyawa", "Rekomendasi", "Perbandingan Penyalut", "Database Referensi"])

with st.sidebar:
    st.header("Input senyawa bioaktif")
    mode = st.radio("Sumber data", ["Pilih dari database", "Input manual"])
    if mode == "Pilih dari database":
        nama = st.selectbox("Senyawa", list(SENYAWA))
        s = dict(SENYAWA[nama])
    else:
        nama = st.text_input("Nama senyawa", "Senyawa X")
        s = dict(
            logP=st.number_input("Nilai logP", value=1.0, step=0.1),
            kelarutan=st.text_input("Kelarutan", "Isi sesuai literatur"),
            panas=st.slider("Sensitivitas panas", 0, 3, 1),
            cahaya=st.slider("Sensitivitas cahaya", 0, 3, 1),
            oksigen=st.slider("Sensitivitas oksigen", 0, 3, 1),
            ph=st.slider("Sensitivitas pH", 0, 3, 1),
        )
    st.header("Target aplikasi")
    target_lepas = st.checkbox("Perlu pelepasan terkendali", True)
    target_asam = st.checkbox("Perlu tahan kondisi asam (lambung)", False)

pol = klasifikasi(s["logP"])
skor_p = skor_penyalut(pol, s, target_lepas, target_asam)
top_p = next(iter(skor_p))
skor_m = skor_metode(pol, s, top_p)

with tab1:
    c1, c2, c3 = st.columns(3)
    c1.metric("Senyawa", nama)
    c2.metric("logP", s["logP"])
    c3.metric("Sifat", pol.capitalize())
    st.write(f"**Kelarutan:** {s['kelarutan']}")
    labels = ["Panas", "Cahaya", "Oksigen", "pH"]
    vals = [s["panas"], s["cahaya"], s["oksigen"], s["ph"]]
    fig = go.Figure(go.Bar(x=labels, y=vals, marker_color="#1D9E75"))
    fig.update_layout(title="Profil sensitivitas (0 = stabil, 3 = sangat sensitif)",
                      yaxis=dict(range=[0, 3]), height=350)
    st.plotly_chart(fig, use_container_width=True)
    st.info("Klasifikasi: logP ≥ 2 = lipofilik, logP ≤ 0 = hidrofilik, di antaranya amfifilik.")

with tab2:
    st.subheader("Peringkat bahan penyalut")
    st.dataframe(pd.DataFrame({"Penyalut": skor_p.keys(), "Skor kecocokan (0-100)": skor_p.values()}),
                 hide_index=True, use_container_width=True)
    st.subheader("Peringkat metode enkapsulasi")
    st.dataframe(pd.DataFrame({"Metode": skor_m.keys(), "Skor kecocokan (0-100)": skor_m.values()}),
                 hide_index=True, use_container_width=True)
    best = next(iter(skor_m))
    st.success(f"Rekomendasi utama: **{top_p}** dengan metode **{best}**.")
    st.write(f"Catatan penyalut: {PENYALUT[top_p]['catatan']}")
    st.write(f"Catatan metode: {METODE[best]['catatan']}")
    st.caption("Skor berbasis aturan heuristik sebagai pedoman awal; validasi dengan literatur dan eksperimen.")

with tab3:
    pilih = st.multiselect("Pilih penyalut", list(PENYALUT), default=list(PENYALUT))
    kriteria = ["hidrofilik", "lipofilik", "tahan_asam", "pelepasan", "proteksi_o2", "tahan_panas"]
    fig = go.Figure()
    for p in pilih:
        fig.add_trace(go.Scatterpolar(r=[PENYALUT[p][k] for k in kriteria] + [PENYALUT[p][kriteria[0]]],
                                      theta=kriteria + [kriteria[0]], name=p, fill="toself", opacity=0.5))
    fig.update_layout(polar=dict(radialaxis=dict(range=[0, 5])), height=500)
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(pd.DataFrame(PENYALUT).T[kriteria + ["catatan"]], use_container_width=True)

with tab4:
    try:
        df = pd.read_csv("references.csv")
    except FileNotFoundError:
        df = pd.DataFrame()
    cari = st.text_input("Cari (senyawa, penyalut, metode, jurnal)")
    if cari and not df.empty:
        df = df[df.apply(lambda r: cari.lower() in " ".join(map(str, r)).lower(), axis=1)]
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.caption("Edit references.csv di GitHub untuk menambah jurnal (Scopus/SINTA) yang sudah Anda verifikasi.")
