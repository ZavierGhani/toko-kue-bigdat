"""Gaya tampilan dashboard: warna, huruf, kartu, dan keadaan hover.

Dipisah dari app.py supaya logika data dan tampilan tidak bercampur.
"""

GAYA = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600;9..144,700&family=Inter:wght@400;500;600;700&display=swap');

:root{
  --latar:#17100E; --kartu:#221A18; --kartu-naik:#2A201D; --garis:#3A2D29;
  --teks:#F7EEE7; --redup:#B29A92; --aksen:#EA5C84; --emas:#CC8A22;
  --jeda:cubic-bezier(.22,.61,.36,1);
}

/* ---------- dasar ---------- */
html, body, button, input, textarea,
[class*="st-"]:not([data-testid="stIconMaterial"]):not([class*="material-icons"]){
  font-family:'Inter',system-ui,sans-serif; -webkit-font-smoothing:antialiased;
}
[data-testid="stIconMaterial"]{font-family:'Material Symbols Rounded'!important}
.stApp{
  background:
    radial-gradient(900px 520px at 12% -6%, rgba(142,45,74,.42), transparent 68%),
    radial-gradient(820px 520px at 96% 104%, rgba(107,74,30,.40), transparent 68%),
    var(--latar);
  background-attachment:fixed; color:var(--teks);
}
[data-testid="stHeader"]{background:transparent}
.block-container{padding-top:2.2rem; padding-bottom:3rem; max-width:1500px}
h1,h2,h3{font-family:'Fraunces','Lora',Georgia,serif!important; letter-spacing:-.01em; color:var(--teks)}
h2{font-weight:600!important}
/* Jarak bawaan antar judul terlalu longgar untuk halaman sepadat ini. */
h2{margin:1.1rem 0 .35rem!important; font-size:1.55rem!important}
h3{margin:.9rem 0 .3rem!important; font-size:1.18rem!important}
h4{margin:1rem 0 .2rem!important; font-size:1rem!important; color:var(--redup)!important;
   font-family:'Inter',sans-serif!important; letter-spacing:.1em; text-transform:uppercase; font-weight:600!important}
[data-testid="stCaptionContainer"] p{color:var(--redup)!important; font-size:.82rem}
.sorot{
  display:inline-block; background:#2A201D; border:1px solid var(--garis); border-left:3px solid var(--aksen);
  border-radius:10px; padding:8px 14px; margin:.2rem 0 .8rem; font-size:.92rem; color:var(--teks)!important;
}
.sorot b{color:var(--aksen)}
p, span, label, li, div{color:var(--teks)}

/* ---------- sidebar ---------- */
[data-testid="stSidebar"]{
  background:linear-gradient(180deg,#1E1513,#191210); border-right:1px solid var(--garis);
}
[data-testid="stSidebar"] h2{font-size:1.35rem!important}
[data-testid="stSidebar"] [data-baseweb="select"]>div,
[data-testid="stSidebar"] [data-baseweb="input"],
[data-testid="stSidebar"] [data-testid="stDateInput"] div[data-baseweb="input"]{
  background:#241B19!important; border:1px solid var(--garis)!important; border-radius:11px!important;
  transition:border-color .18s var(--jeda), box-shadow .18s var(--jeda);
}
[data-testid="stSidebar"] [data-baseweb="select"]>div:hover,
[data-testid="stSidebar"] [data-baseweb="input"]:hover{
  border-color:#5A3F3B!important; box-shadow:0 0 0 3px rgba(234,92,132,.10);
}

/* Pil pada pilihan ganda memakai warna utama tema dan jadi terlalu ramai ketika banyak dipilih.
   Kelas emosi di bawah terikat pada streamlit 1.40.2 yang dikunci di requirements; kalau versinya
   berganti, aturan ini berhenti berlaku tanpa merusak apa pun. */
[data-testid="stMultiSelect"] span[class*="eo2qvtu3"],
[data-testid="stMultiSelect"] [data-baseweb="tag"]{
  background:#33231F!important; border:1px solid #4C3631!important; border-radius:9px!important;
  color:#F0DCD6!important; transition:border-color .16s var(--jeda), background .16s var(--jeda);
}
[data-testid="stMultiSelect"] span[class*="eo2qvtu3"]:hover,
[data-testid="stMultiSelect"] [data-baseweb="tag"]:hover{
  background:#3E2A26!important; border-color:var(--aksen)!important;
}
[data-testid="stMultiSelect"] span[class*="eo2qvtu3"] span{color:#F0DCD6!important}


/* ---------- ringkasan filter ---------- */
.judul-filter{font-family:'Fraunces',Georgia,serif; font-size:1.35rem; margin:6px 0 4px}
.ringkas{margin:10px 0 8px; padding:11px 13px; border-radius:12px; font-size:.82rem; line-height:1.55;
  background:linear-gradient(135deg,rgba(234,92,132,.12),rgba(142,115,220,.08));
  border:1px solid #4C3631; color:var(--redup)}
.ringkas b{color:#F7EEE7; font-size:.98rem}
.ringkas span{font-size:.76rem; opacity:.85}
[data-testid="stSidebar"] .stButton>button{border-radius:11px; transition:all .18s var(--jeda)}
[data-testid="stSidebar"] .stButton>button:disabled{opacity:.4}

/* ---------- merek di sidebar ---------- */
.merek{display:flex; align-items:center; gap:12px; padding:4px 0 18px; margin-bottom:6px;
  border-bottom:1px solid var(--garis)}
.merek img{height:52px; filter:drop-shadow(0 6px 12px rgba(0,0,0,.5))}
.merek b{font-family:'Fraunces',Georgia,serif; font-size:1.2rem; display:block; line-height:1.1}
.merek span{font-size:.74rem; color:var(--redup); letter-spacing:.12em; text-transform:uppercase}

/* ---------- hero ----------
   Hero sengaja bukan kartu. Tanpa bingkai dan tanpa sudut membulat, supaya hierarkinya jelas:
   hero adalah kepala halaman, kartu adalah wadah data. Kalau keduanya berbentuk kartu, mata
   tidak punya petunjuk mana yang judul dan mana yang isi. */
.hero{
  position:relative; display:flex; align-items:center; justify-content:space-between;
  gap:26px; padding:24px 4px 26px; margin:0 0 22px; border-bottom:1px solid var(--garis);
}
/* Kotak cahaya dilebarkan jauh keluar bingkai supaya tepi gradiennya tidak terlihat sebagai garis. */
.hero::before{
  content:""; position:absolute; left:-260px; right:-260px; top:-160px; bottom:-40px; pointer-events:none;
  background:radial-gradient(680px 300px at 68% 42%, rgba(234,92,132,.16), transparent 70%),
             radial-gradient(520px 260px at 22% 96%, rgba(204,138,34,.08), transparent 70%);
}
.hero::after{
  content:""; position:absolute; left:0; bottom:-1px; width:190px; height:2px;
  background:linear-gradient(90deg,#EA5C84,#CC8A22);
}
.hero-kiri{position:relative; z-index:1; max-width:64%}
.hero .mata{font:600 .7rem/1 'Inter'; letter-spacing:.2em; color:var(--aksen); text-transform:uppercase}
.hero h1{font-size:2.55rem!important; line-height:1.06; margin:.5rem 0 0; font-weight:600!important;
  letter-spacing:-.022em}
.hero h1 em{
  font-style:normal; background:linear-gradient(96deg,#F2789D,#EA5C84 42%,#D9A13C);
  -webkit-background-clip:text; -webkit-text-fill-color:transparent; background-clip:text;
}
.hero .hero-sub{color:#CBB3AB; margin:.7rem 0 0; font-size:.93rem; max-width:52ch; line-height:1.55}
.hero-kanan{position:relative; z-index:1; display:flex; align-items:center; justify-content:center}
.hero-kanan::before{
  content:""; position:absolute; width:210px; height:210px; border-radius:50%;
  background:radial-gradient(circle,rgba(234,92,132,.3),transparent 68%); filter:blur(16px);
}
.hero img{position:relative; height:148px; filter:drop-shadow(0 18px 32px rgba(0,0,0,.6));
  animation:apung 7s ease-in-out infinite}
@keyframes apung{0%,100%{transform:translateY(0) rotate(-1.2deg)}50%{transform:translateY(-10px) rotate(1.2deg)}}

/* ---------- chip keadaan pada hero ---------- */
.chips{display:flex; flex-wrap:wrap; gap:9px; margin-top:16px}
.chip{
  display:inline-flex; align-items:center; gap:8px; padding:6px 12px 6px 10px; border-radius:10px;
  background:rgba(255,255,255,.045); border:1px solid rgba(255,255,255,.09); font-size:.8rem;
  transition:border-color .18s var(--jeda), background .18s var(--jeda), transform .18s var(--jeda);
}
.chip:hover{background:rgba(255,255,255,.08); border-color:rgba(255,255,255,.2); transform:translateY(-2px)}
.chip b{font-size:.8rem; line-height:1; color:var(--redup)}
.chip-label{color:var(--redup)}
.chip-nilai{color:var(--teks); font-weight:600}
.chip-baik b{color:#3FBF72} .chip-waspada b{color:#E0A93A} .chip-kritis b{color:#F0657F}

/* ---------- kartu insight ---------- */
.grid-insight{display:grid; grid-template-columns:repeat(auto-fit,minmax(330px,1fr)); gap:18px; margin-top:6px}
.insight{
  position:relative; overflow:hidden; background:var(--kartu); border:1px solid var(--garis);
  border-radius:20px; padding:22px 24px 20px; display:flex; flex-direction:column;
  transition:transform .22s var(--jeda), border-color .22s var(--jeda), box-shadow .22s var(--jeda);
}
.insight::after{
  content:""; position:absolute; right:-80px; top:-80px; width:210px; height:210px; border-radius:50%;
  background:var(--aksen); opacity:.1; filter:blur(38px); transition:opacity .22s var(--jeda);
}
.insight:hover{transform:translateY(-4px); border-color:#5A3F3B; box-shadow:0 20px 40px rgba(0,0,0,.45)}
.insight:hover::after{opacity:.2}
.insight-no{
  font-family:'Fraunces',Georgia,serif; font-size:.95rem; color:var(--aksen); font-weight:700;
  letter-spacing:.08em;
}
.insight-judul{font-family:'Fraunces',Georgia,serif; font-size:1.22rem; margin-top:4px; line-height:1.25}
.insight-angka{
  font-family:'Fraunces',Georgia,serif; font-size:2.5rem; font-weight:600; line-height:1.05;
  margin:12px 0 4px; color:var(--aksen);
}
.insight-kalimat{color:#D7C2BA!important; font-size:.88rem; line-height:1.6; margin:.3rem 0 0}
.insight-aksi{
  margin:16px 0 0; padding-top:14px; border-top:1px solid var(--garis); font-size:.84rem;
  color:var(--redup)!important; line-height:1.55;
}
.insight-aksi b{color:var(--aksen); margin-right:6px; letter-spacing:.06em; font-size:.72rem;
  text-transform:uppercase}

/* ---------- kartu KPI ---------- */
.kpi{
  position:relative; overflow:hidden; background:var(--kartu); border:1px solid var(--garis);
  border-radius:20px; padding:20px 20px 18px; min-height:176px; display:flex; flex-direction:column;
  transition:transform .22s var(--jeda), border-color .22s var(--jeda), box-shadow .22s var(--jeda);
}
.kpi::before{
  content:""; position:absolute; left:0; top:20px; bottom:20px; width:3px; border-radius:3px;
  background:var(--aksen); transition:top .22s var(--jeda), bottom .22s var(--jeda);
}
.kpi::after{
  content:""; position:absolute; right:-70px; top:-70px; width:190px; height:190px; border-radius:50%;
  background:var(--aksen); opacity:.12; filter:blur(34px); transition:opacity .22s var(--jeda);
}
.kpi:hover{transform:translateY(-4px); border-color:#5A3F3B; box-shadow:0 18px 36px rgba(0,0,0,.45)}
.kpi:hover::before{top:12px; bottom:12px}
.kpi:hover::after{opacity:.22}
.kpi:hover img{transform:scale(1.07) rotate(-3deg)}
.kpi img{
  position:absolute; right:12px; bottom:10px; height:66px; pointer-events:none;
  filter:drop-shadow(0 8px 16px rgba(0,0,0,.5)); transition:transform .3s var(--jeda);
}
.kpi-label{
  font:600 .67rem/1.35 'Inter'; letter-spacing:.11em; text-transform:uppercase; color:var(--redup);
  padding-left:14px; padding-right:66px; min-height:2.7em; display:flex; align-items:flex-start;
}
.kpi-nilai{
  font-family:'Fraunces',Georgia,serif; font-size:clamp(1.6rem, 2.4vw, 2.25rem); font-weight:600; line-height:1.1;
  margin-top:10px; padding-left:14px; color:var(--teks); position:relative; z-index:1; white-space:nowrap;
}
.kpi-catatan{font-size:.8rem; color:var(--redup); margin-top:auto; padding-left:14px; padding-right:76px}

/* ---------- kepala tab ---------- */
.kepala-tab{display:flex; align-items:center; gap:18px; margin:6px 0 20px}
.kepala-tab img{height:84px; filter:drop-shadow(0 10px 20px rgba(0,0,0,.5))}
.kepala-tab h2{margin:0; font-size:1.65rem!important}
.kepala-tab p{margin:.3rem 0 0; color:var(--redup); font-size:.88rem}

/* ---------- kartu grafik dan tabel ---------- */
[data-testid="stPlotlyChart"], [data-testid="stDataFrame"]{
  background:var(--kartu); border:1px solid var(--garis); border-radius:18px; padding:14px 10px 6px;
  transition:border-color .22s var(--jeda), box-shadow .22s var(--jeda), transform .22s var(--jeda);
}
[data-testid="stDataFrame"]{padding:10px}
[data-testid="stPlotlyChart"]:hover, [data-testid="stDataFrame"]:hover{
  border-color:#5A3F3B; box-shadow:0 16px 34px rgba(0,0,0,.42); transform:translateY(-2px);
}
.js-plotly-plot .barlayer .point:hover path{
  filter:brightness(1.18) drop-shadow(0 0 10px rgba(234,92,132,.55)); transition:filter .15s var(--jeda);
}
.js-plotly-plot .scatterlayer .point:hover path{filter:brightness(1.25) drop-shadow(0 0 9px rgba(234,92,132,.7))}
.js-plotly-plot .modebar{background:transparent!important}
.js-plotly-plot .modebar-btn path{fill:#6E5A54!important}
.js-plotly-plot .modebar-btn:hover path{fill:var(--aksen)!important}

/* ---------- tab ---------- */
[data-baseweb="tab-list"]{gap:8px; background:transparent; border-bottom:1px solid var(--garis); padding-bottom:10px}
[role="tab"]{
  background:#201817!important; border:1px solid var(--garis)!important; border-radius:12px!important;
  padding:9px 16px!important; transition:transform .18s var(--jeda), background .18s var(--jeda), border-color .18s var(--jeda);
}
[role="tab"] p{font-size:.86rem!important; font-weight:500}
[role="tab"]:hover{transform:translateY(-2px); background:#2B201E!important; border-color:#5A3F3B!important}
[role="tab"][aria-selected="true"]{
  background:linear-gradient(104deg,#C9375F,#EA5C84)!important; border-color:transparent!important;
  box-shadow:0 8px 20px rgba(201,55,95,.32);
}
[role="tab"][aria-selected="true"] p{color:#FFF4F7!important; font-weight:600}
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"]{display:none}

/* ---------- metrik bawaan, dipakai di tab simulasi ---------- */
[data-testid="stMetric"]{
  background:var(--kartu); border:1px solid var(--garis); border-radius:16px; padding:14px 16px;
  transition:border-color .2s var(--jeda), transform .2s var(--jeda);
}
[data-testid="stMetric"]:hover{border-color:#5A3F3B; transform:translateY(-2px)}
[data-testid="stMetricValue"]{font-family:'Fraunces',Georgia,serif; font-size:1.7rem!important}
[data-testid="stMetricLabel"] p{color:var(--redup)!important; font-size:.74rem!important;
  letter-spacing:.09em; text-transform:uppercase; font-weight:600}

/* ---------- tombol ---------- */
.stButton button, .stDownloadButton button{
  border-radius:12px!important; border:1px solid var(--garis)!important; background:#251C1A!important;
  color:var(--teks)!important; font-weight:600!important; padding:.5rem 1.1rem!important;
  transition:transform .16s var(--jeda), box-shadow .16s var(--jeda), background .16s var(--jeda);
}
.stButton button:hover, .stDownloadButton button:hover{
  transform:translateY(-2px); background:#30231F!important; border-color:#5A3F3B!important;
  box-shadow:0 10px 22px rgba(0,0,0,.4);
}
.stButton button:active, .stDownloadButton button:active{transform:translateY(0) scale(.985)}
.stButton button[kind="primary"]{
  background:linear-gradient(104deg,#C9375F,#EA5C84)!important; border-color:transparent!important;
  box-shadow:0 10px 24px rgba(201,55,95,.34);
}
.stButton button[kind="primary"]:hover{box-shadow:0 14px 30px rgba(201,55,95,.46)}

/* ---------- expander, pesan, tabel ---------- */
[data-testid="stExpander"]{
  background:var(--kartu); border:1px solid var(--garis)!important; border-radius:16px; overflow:hidden;
  transition:border-color .2s var(--jeda);
}
[data-testid="stExpander"]:hover{border-color:#5A3F3B!important}
[data-testid="stExpander"] summary:hover{color:var(--aksen)}
[data-testid="stAlert"]{border-radius:14px; border:1px solid var(--garis)}
[data-testid="stDataFrame"] [role="row"]:hover{background:rgba(234,92,132,.08)!important}
[data-testid="stSlider"] [role="slider"]{box-shadow:0 0 0 4px rgba(234,92,132,.18)}
hr{border-color:var(--garis)!important}
::-webkit-scrollbar{width:11px; height:11px}
::-webkit-scrollbar-track{background:var(--latar)}
::-webkit-scrollbar-thumb{background:#3A2D29; border-radius:8px; border:3px solid var(--latar)}
::-webkit-scrollbar-thumb:hover{background:#5A3F3B}
</style>
"""
