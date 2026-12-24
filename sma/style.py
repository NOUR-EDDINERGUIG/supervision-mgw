"""Apparence de l'application : une console de supervision réseau, sobre et lisible.

Tout le style est ici et ne dépend PAS de .streamlit/config.toml (le fichier est un petit plus,
pas une obligation). Usage, une seule fois dans app.py :
    from sma import style
    style.appliquer_style(st)

Les fonctions `badge`, `kpi`, `bande_statuts`, `barres`... renvoient du HTML (texte) : elles ne
dépendent pas de Streamlit et se testent seules. Le HTML est écrit sur UNE ligne, sans retrait,
sinon le Markdown de Streamlit le prendrait pour un bloc de code.
"""
import html


# ============================================================ COULEURS (une seule source de vérité)
TONS = {                      # ton -> (texte, fond) ; palette moderne douce
    "danger": ("#B91C1C", "#FEF2F2"),
    "alerte": ("#C2410C", "#FFF7ED"),
    "attention": ("#A16207", "#FEFCE8"),
    "info": ("#0369A1", "#F0F9FF"),
    "ok": ("#15803D", "#F0FDF4"),
    "marque": ("#1D4ED8", "#EFF6FF"),
    "inconnu": ("#6D28D9", "#F5F3FF"),
    "neutre": ("#475569", "#F1F5F9"),
}
COULEUR_TON = {
    "danger": "#E11D48",      # Rose-rouge corail (Critique / Refusé)
    "alerte": "#F97316",      # Orange ambré (Majeure)
    "attention": "#FBBF24",   # Or doux (Mineure)
    "info": "#38BDF8",        # Bleu ciel moderne (Information)
    "ok": "#10B981",          # Vert émeraude (Accepté / OK)
    "marque": "#2563EB",      # Bleu Cobalt (Modifié / Marque)
    "inconnu": "#8B5CF6",     # Violet doux
    "neutre": "#94A3B8",      # Gris ardoise
}
# statut de détection -> (ton, libellé de la légende)
STATUTS = {"PROBLEM": ("danger", "en problème"), "WARNING": ("attention", "avertissements"),
           "UNPARSED": ("inconnu", "illisibles"), "INFO": ("info", "informations"), "OK": ("ok", "sans anomalie")}
TON_GRAVITE = {"critique": "danger", "majeure": "alerte", "mineure": "attention", "info": "info"}
NOMS_GRAVITE = {"critique": "Critique", "majeure": "Majeure", "mineure": "Mineure", "info": "Information"}
TON_CONFIANCE = {"faible": "danger", "moyenne": "attention", "forte": "ok"}
TON_ETAT = {"en_attente": "neutre", "accepte": "ok", "modifie": "marque", "relance": "attention"}
TON_DECISION = {"accepte": "ok", "modifie": "marque", "refuse": "danger"}
NOMS_DECISION = {"accepte": "Accepté", "modifie": "Modifié", "refuse": "Refusé"}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
:root{--ink:#0F172A;--paper:#F8FAFC;--surface:#FFFFFF;--surface2:#F1F5F9;--line:#E2E8F0;--text:#334155;--muted:#64748B;
--side:#0F172A;--side2:#1E293B;--side3:#334155;
--marque:#2563EB;--marque2:#1D4ED8;--danger:#EF4444;--alerte:#F97316;--attention:#EAB308;--info:#0EA5E9;--ok:#10B981;--inconnu:#8B5CF6;--neutre:#64748B;
--sans:'Instrument Sans',system-ui,-apple-system,'Segoe UI',sans-serif;--mono:'JetBrains Mono',ui-monospace,Consolas,monospace}
/* ---------- base ---------- */
html,body,.stApp,.stApp [data-testid="stSidebar"],.stApp [data-testid="stMarkdownContainer"],.stApp [data-testid="stMarkdownContainer"] *,
.stApp .stButton button,.stApp .stDownloadButton button,.stApp .stTextInput input,.stApp .stTextArea textarea,.stApp label,
.stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp [data-testid="stHeading"] *,.stApp [data-testid="stCaptionContainer"],
.stApp [data-testid="stAlert"] p,.stApp [data-testid="stExpander"] summary p,.stApp [data-testid="stSidebarNav"] p,
.stApp button[role="tab"] p,.stApp [data-testid="stChatInput"] textarea{font-family:var(--sans)}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:var(--paper);color:var(--text)}
[data-testid="stHeader"]{background:transparent}
[data-testid="stBottom"],[data-testid="stBottom"]>div{background:var(--paper)}
.block-container{max-width:1180px;padding-top:2.2rem;padding-bottom:4rem}
.stApp h1{font-size:2rem!important;font-weight:700!important;letter-spacing:-.025em;line-height:1.15!important;color:var(--ink)}
.stApp h2,.stApp h3{letter-spacing:-.015em;color:var(--ink)}
.stApp h4{font-size:1.1rem!important;font-weight:650!important;color:var(--ink)}
[data-testid="stIconMaterial"],[data-testid="stIconMaterial"] *{font-family:"Material Symbols Rounded","Material Symbols Outlined"!important}
.stApp .chip,.stApp .carte-t .pid,.stApp .pb .pid,.stApp .mono{font-family:var(--mono)}
[data-testid="stCaptionContainer"]{color:var(--muted);font-size:.92rem;max-width:72ch}
.stMarkdown p,.stMarkdown li{line-height:1.6}

/* ---------- menu de gauche ---------- */
[data-testid="stSidebar"],[data-testid="stSidebar"]>div:first-child{background:var(--side)!important;border-right:1px solid var(--line)}
[data-testid="stSidebar"] *{color:#C5D1E3}
[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3{color:#FFFFFF!important;font-size:1.05rem!important;font-weight:650!important}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"],[data-testid="stSidebar"] small{color:var(--muted)!important}
[data-testid="stSidebar"] hr{border-color:var(--line)}
[data-testid="stSidebarNav"] a{border-radius:6px;transition:background .15s}
[data-testid="stSidebarNav"] a:hover{background:var(--side2)}
[data-testid="stSidebarNav"] a[aria-current="page"]{background:var(--side3);box-shadow:inset 3px 0 0 var(--marque)}
[data-testid="stSidebarNav"] a[aria-current="page"] *{color:#FFFFFF!important;font-weight:600}
[data-testid="stNavSectionHeader"],[data-testid="stNavSectionHeader"] *{color:#6F829C!important;font-size:.7rem;font-weight:700;letter-spacing:.09em}
[data-testid="stSidebar"] input,[data-testid="stSidebar"] textarea,[data-testid="stSidebar"] [data-baseweb="select"]>div,
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"]{background:var(--side2)!important;border-color:var(--side3)!important;color:#FFFFFF}
[data-testid="stSidebar"] [data-baseweb="tag"]{background:var(--marque)!important}
[data-testid="stSidebar"] [data-baseweb="tag"] *{color:#FFFFFF!important}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]{background:transparent;border:1px solid var(--side3);color:#E3EDF0}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover{background:var(--side2);border-color:var(--marque)}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"]{background:var(--marque);border:0}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] *{color:#FFFFFF!important;font-weight:650}
[data-testid="stSidebar"] [data-testid="stAlert"],[data-testid="stSidebar"] [data-testid="stAlert"]>div,[data-testid="stSidebar"] [data-testid="stAlertContainer"]{background:var(--side2)!important;color:#E3EDF0!important;border-color:var(--side3)!important}
[data-testid="stSidebar"] [data-testid="stAlert"]{border:1px solid var(--side3);border-left:5px solid var(--marque);border-radius:6px}
[data-testid="stSidebar"] [data-testid="stExpander"]{background:var(--side2);border-color:var(--side3)}
[data-testid="stSidebar"] [data-testid="stTooltipIcon"] svg{color:var(--muted)!important;stroke:var(--muted)}

/* ---------- état du système : collé en bas du menu ---------- */
[class*="st-key-etat_systeme"]{position:sticky;bottom:0;margin-top:1.5rem;padding:.9rem .4rem .5rem;background:var(--side);border-top:1px solid var(--line)}
.sys-t{font-size:.7rem;font-weight:700;letter-spacing:.09em;color:#6F829C;margin-bottom:.5rem}
.sys{display:flex;align-items:center;gap:.55rem;font-size:.84rem;line-height:1.9;color:#C5D1E3}
.sys i{flex:none;width:.5rem;height:.5rem;border-radius:50%;background:var(--c,var(--neutre))}
.sys span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sys small{color:var(--muted);font-size:.76rem}
.sys-g{display:flex;align-items:center;gap:.5rem;margin-bottom:.55rem;font-weight:650;font-size:.9rem;color:#fff}
.sys-g i{width:.6rem;height:.6rem;border-radius:50%;background:var(--c,var(--neutre));box-shadow:0 0 0 3px color-mix(in srgb,var(--c,var(--neutre)) 25%,transparent)}

/* ---------- boutons, champs, blocs ---------- */
.stButton button,.stDownloadButton button{border-radius:6px;font-weight:600;transition:background .15s,border-color .15s}
[data-testid="stMain"] [data-testid="stBaseButton-primary"]{background:var(--marque);border:1px solid var(--marque);color:#fff}
[data-testid="stMain"] [data-testid="stBaseButton-primary"]:hover{background:var(--marque2);border-color:var(--marque2)}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]{background:var(--surface2);border:1px solid var(--line);color:var(--ink)}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:hover{border-color:var(--marque);color:var(--marque)}
.stButton button:focus-visible,.stDownloadButton button:focus-visible,input:focus-visible,textarea:focus-visible,a:focus-visible{outline:2px solid var(--marque)!important;outline-offset:2px}
[class*="st-key-ref_"] button{color:var(--danger)!important;border-color:#7F2A2A!important}
[class*="st-key-ref_"] button:hover{background:#3B1618!important;border-color:var(--danger)!important}
[data-testid="stMain"] [data-testid="stTextInput"] input,[data-testid="stMain"] textarea{background:var(--surface2);border:1px solid var(--line)}
[data-testid="stExpander"]{border:1px solid var(--line);border-radius:6px;background:var(--surface)}
[data-testid="stExpander"] summary{font-weight:500}
[data-testid="stMain"] [data-testid="stAlert"]{border-radius:6px;border:1px solid var(--line);border-left-width:5px}
[data-testid="stCode"] pre,[data-testid="stCode"] code{font-family:var(--mono)!important;font-size:.8rem!important}
[data-testid="stCode"]{border-radius:4px}
[data-testid="stDataFrame"]{border:1px solid var(--line);border-radius:8px;overflow:hidden}
[data-testid="stChatMessage"]{background:var(--surface);border:1px solid var(--line);border-radius:10px;margin-bottom:.6rem}
[data-testid="stChatInput"]{border-radius:10px}
[data-testid="stTab"][data-selected="true"],[data-testid="stTab"][data-selected="true"] p{color:var(--marque)!important;font-weight:650}
[data-testid="stTab"] .react-aria-SelectionIndicator{background:var(--marque)!important}
[data-testid="stTab"]:hover p{color:var(--marque)}
[data-testid="stCheckbox"] label[data-selected="true"]>div:has(>svg){background:var(--marque)!important;border-color:var(--marque)!important}
[data-testid="stSidebar"] [data-testid="stTooltipIcon"] svg{color:#9DB6BD!important;stroke:#9DB6BD}

/* ---------- chatbot : style ChatGPT / Claude ---------- */
.stApp:has([class*="st-key-chat_page"]) .block-container{max-width:820px}
body:has([class*="st-key-chat_page"]) [data-testid="stBottomBlockContainer"]{max-width:820px;padding-bottom:1.2rem}
.chat-titre{display:flex;flex-direction:column;gap:.1rem}
.stApp .chat-titre h1{font-size:1.6rem!important;line-height:1.2!important;margin:0!important;padding:0!important}
.chat-titre span{color:var(--muted);font-size:.86rem}
.chat-accueil{text-align:center;padding:3.2rem 1rem 1.6rem}
.chat-accueil .ico{display:inline-flex;align-items:center;justify-content:center;width:3.4rem;height:3.4rem;border-radius:50%;background:linear-gradient(135deg,#4F8EF7,#7C5CFA);color:#fff;font-size:1.5rem;margin-bottom:1rem}
.chat-accueil h2{margin:0 0 .35rem;font-size:1.7rem!important;font-weight:650!important}
.chat-accueil p{color:var(--muted);margin:0 auto;max-width:46ch;line-height:1.5}
[class*="st-key-sugg_"] [data-testid="stBaseButton-secondary"]{justify-content:flex-start;text-align:left;min-height:3.4rem;padding:.65rem 1rem;border-radius:14px;background:transparent;border:1px solid var(--line);font-weight:500;color:var(--text)}
[class*="st-key-sugg_"] [data-testid="stBaseButton-secondary"]:hover{background:var(--surface);border-color:var(--marque);color:var(--ink)}
[class*="st-key-sugg_"] [data-testid="stBaseButton-secondary"]>div,[class*="st-key-sugg_"] [data-testid="stBaseButton-secondary"]>div>span{justify-content:flex-start;width:100%}
[class*="st-key-sugg_"] [data-testid="stBaseButton-secondary"] p{text-align:left;white-space:normal;overflow:visible;text-overflow:clip;line-height:1.35}
[class*="st-key-chat_nouvelle"] [data-testid="stBaseButton-secondary"],[data-testid="stPopover"] button{border-radius:999px;background:transparent;border:1px solid var(--line);font-weight:500;min-height:2.3rem}
[class*="st-key-chat_nouvelle"] [data-testid="stBaseButton-secondary"]:hover,[data-testid="stPopover"] button:hover{border-color:var(--marque);color:var(--marque)}
[class*="st-key-conv_"] button,[class*="st-key-chat_supprimer"] button{justify-content:flex-start;background:transparent!important;border:1px solid transparent!important;color:var(--text);padding:.4rem .7rem;min-height:2.3rem;margin-bottom:.1rem;width:100%}
[class*="st-key-conv_"] button>div,[class*="st-key-conv_"] button>div>span,[class*="st-key-chat_supprimer"] button>div,[class*="st-key-chat_supprimer"] button>div>span{justify-content:flex-start;width:100%}
[class*="st-key-conv_"] button p{text-align:left;font-weight:500;line-height:1.3;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;white-space:normal}
[class*="st-key-conv_"] button:hover{background:var(--surface2)!important;border-color:var(--line)!important}
[class*="st-key-conv_actif_"] button{background:#14284A!important;border-color:#2B4C86!important;box-shadow:inset 3px 0 0 var(--marque)}
[class*="st-key-chat_supprimer"] button{color:var(--muted);margin-top:.6rem}
[class*="st-key-chat_supprimer"] button:hover{color:var(--danger);background:#3B1618!important}
[data-testid="stChatMessage"]{background:transparent;border:0;padding:.7rem 0;gap:.9rem;margin-bottom:.4rem}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]){flex-direction:row-reverse;width:fit-content;max-width:82%;margin-left:auto;background:var(--surface2);border-radius:20px 20px 6px 20px;padding:.75rem 1.15rem}
[data-testid="stChatMessageAvatarUser"]{display:none}
[data-testid="stChatMessageAvatarAssistant"]{background:linear-gradient(135deg,#4F8EF7,#7C5CFA)!important;color:#fff;border-radius:50%}
[data-testid="stChatMessage"] [data-testid="stExpander"]{background:transparent;margin-top:.5rem}
[data-testid="stChatMessage"] .etiquette{margin-top:1rem;font-size:.74rem;letter-spacing:.07em;text-transform:uppercase;color:var(--muted)}
[data-testid="stChatInput"]{background:var(--surface);border:1px solid var(--line);border-radius:26px;box-shadow:0 6px 24px rgba(0,0,0,.35)}
[data-testid="stChatInput"]:focus-within{border-color:var(--marque);box-shadow:0 0 0 3px rgba(79,142,247,.18),0 6px 24px rgba(0,0,0,.35)}
[data-testid="stChatInput"] textarea{background:transparent!important;border:0!important;box-shadow:none!important}
.inconnu{display:flex;flex-direction:column;gap:.5rem;align-items:flex-start}
.inconnu p{margin:0;color:var(--text)}
[class*="st-key-barre_contexte"]{margin-bottom:.4rem}
[class*="st-key-barre_contexte"]:not(:has([data-testid="stCheckbox"])){display:none}

/* ---------- badges ---------- */
.b{display:inline-flex;align-items:center;gap:.4rem;padding:.14rem .65rem .14rem .5rem;border-radius:999px;font-size:.78rem;font-weight:600;line-height:1.4;white-space:nowrap}
.b::before{content:"";width:.45rem;height:.45rem;border-radius:50%;background:currentColor}
.badges{display:flex;flex-wrap:wrap;gap:.45rem;margin:.1rem 0 .9rem}
.chip{display:inline-block;font-size:.74rem;padding:.12rem .5rem;border-radius:4px;background:#1E2A3F;color:#A9B7CB;margin:0 .35rem .35rem 0}

/* ---------- en-tête de page ---------- */
.entete{display:flex;justify-content:space-between;align-items:flex-end;gap:1rem;flex-wrap:wrap;margin:0 0 1.4rem;padding-bottom:1rem;border-bottom:1px solid var(--line)}
.entete h1{margin:0}
.entete p{margin:.3rem 0 0;color:var(--muted);max-width:70ch}
.entete .droite{color:var(--muted);font-size:.88rem;text-align:right}

/* ---------- indicateurs ---------- */
.kpi{background:var(--surface);border:1px solid var(--line);border-top:4px solid var(--c,var(--marque));border-radius:10px;padding:1rem 1.2rem 1.05rem;height:100%}
.kpi .v{font-size:2.1rem;font-weight:700;letter-spacing:-.03em;line-height:1.1;color:var(--ink)}
.kpi .v small{font-size:1rem;font-weight:500;color:var(--muted);letter-spacing:0}
.kpi .l{margin-top:.35rem;font-weight:600;color:var(--ink);font-size:.93rem}
.kpi .d{margin-top:.1rem;color:var(--muted);font-size:.84rem;line-height:1.35}

/* ---------- panneaux ---------- */
[class*="st-key-panneau_"]{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:1.15rem 1.35rem 1.2rem;flex:1}
[data-testid="stColumn"]>[data-testid="stVerticalBlock"]{height:100%}
[data-testid="stColumn"]>[data-testid="stVerticalBlock"]>[data-testid="stLayoutWrapper"]:has([class*="st-key-panneau_"]){flex:1}
.pan-t{font-size:1.05rem;font-weight:650;color:var(--ink);margin:0}
.pan-s{color:var(--muted);font-size:.86rem;margin:.15rem 0 .95rem}
.zone{font-size:.95rem;font-weight:650;color:var(--muted);margin:2rem 0 .8rem;padding-bottom:.5rem;border-bottom:1px solid var(--line)}

/* ---------- bande de statuts : la jauge de signal du nœud ---------- */
.bande{display:flex;gap:3px;height:16px;margin:.9rem 0 .55rem;transform-origin:left;animation:croitre .8s ease-out both}
.bande span{border-radius:2px;min-width:6px}
.legende{display:flex;flex-wrap:wrap;gap:.4rem 1.4rem;font-size:.88rem;color:var(--muted);margin-bottom:1.1rem}
.legende i{display:inline-block;width:.65rem;height:.65rem;border-radius:2px;margin-right:.45rem;vertical-align:-1px}
.legende b{color:var(--text);font-weight:600}
@keyframes croitre{from{transform:scaleX(0)}to{transform:scaleX(1)}}

/* ---------- nœud ---------- */
.noeud{display:flex;align-items:center;flex-wrap:wrap;gap:.6rem 1.1rem;margin:.2rem 0 .2rem}
.noeud strong{font-size:1.9rem;font-weight:700;letter-spacing:-.02em;color:var(--ink)}
.noeud span.txt{color:var(--muted);font-size:.95rem}

/* ---------- étapes du pipeline : une vraie suite, donc numérotée ---------- */
.etapes{display:grid;grid-template-columns:repeat(4,1fr);gap:0;list-style:none;margin:1.1rem 0 1.4rem;padding:0}
.etapes li{position:relative;padding:0 .9rem 0 0}
.etapes li::before{content:"";position:absolute;top:.85rem;left:2.2rem;right:.3rem;height:2px;background:var(--line)}
.etapes li:last-child::before{display:none}
.etapes .pt{position:relative;z-index:1;display:inline-flex;align-items:center;justify-content:center;width:1.75rem;height:1.75rem;border-radius:50%;font-size:.82rem;font-weight:700;background:var(--surface);border:2px solid var(--line);color:var(--muted)}
.etapes b{display:block;margin-top:.5rem;font-size:.95rem;color:var(--ink)}
.etapes small{display:block;color:var(--muted);font-size:.82rem;line-height:1.35;max-width:22ch}
.etapes li.fait .pt{background:var(--marque);border-color:var(--marque);color:#fff}
.etapes li.fait::before{background:var(--marque)}
.etapes li.ignore .pt{border-style:dashed}
.etapes li.ignore b,.etapes li.ignore small{opacity:.55}

/* ---------- avancement de la validation ---------- */
.valid{display:flex;height:10px;border-radius:5px;overflow:hidden;background:#1E2A3F;margin:.5rem 0 .4rem}
.valid span{display:block}

/* ---------- agents (vue d'ensemble) ---------- */
.agent{display:flex;align-items:center;gap:.85rem;padding:.75rem 0;border-bottom:1px solid var(--line)}
.agent:last-child{border-bottom:0;padding-bottom:0}
.agent .ico{flex:none;width:2.2rem;height:2.2rem;border-radius:8px;background:#14284A;color:#93C5FD;font-weight:700;display:flex;align-items:center;justify-content:center}
.agent .nom{font-weight:650;color:var(--ink);line-height:1.25}
.agent .role{color:var(--muted);font-size:.84rem;line-height:1.3}
.agent .txt{flex:1;min-width:0}

/* ---------- lignes de problème ---------- */
.pb{display:flex;align-items:flex-start;gap:.8rem;padding:.7rem 0;border-bottom:1px solid var(--line)}
.pb:last-child{border-bottom:0}
.pb .pid{font-size:.8rem;color:var(--muted);flex:none;width:2rem;padding-top:.15rem}
.pb .corps{flex:1;min-width:0}
.pb .t{line-height:1.4;font-size:.93rem;color:var(--text)}
.pb .badges{margin:.4rem 0 0}

/* ---------- barres de répartition ---------- */
.hb{display:grid;grid-template-columns:7rem 1fr 2.4rem;align-items:center;gap:.8rem;margin:.6rem 0;font-size:.9rem}
.hb .pist{height:10px;background:#1E2A3F;border-radius:5px;overflow:hidden}
.hb .pist i{display:block;height:100%;border-radius:5px}
.hb b{text-align:right;color:var(--ink)}
.sb{display:flex;align-items:flex-end;gap:.7rem;height:170px;padding-top:.5rem}
.sb .col{flex:1;height:100%;display:flex;flex-direction:column;justify-content:flex-end;gap:2px;min-width:0}
.sb .col span{display:block;border-radius:2px}
.sb .col small{text-align:center;color:var(--muted);font-size:.78rem;margin-bottom:.2rem}
.sb-lab{display:flex;gap:.7rem;margin-top:.45rem}
.sb-lab div{flex:1;min-width:0;text-align:center;font-size:.76rem;color:var(--muted);line-height:1.3;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}

/* ---------- état vide ---------- */
.vide{border:1.5px dashed var(--line);border-radius:10px;padding:2.2rem 1.5rem;text-align:center;background:var(--surface)}
.vide b{display:block;font-size:1.1rem;color:var(--ink);margin-bottom:.35rem}
.vide span{color:var(--muted)}

/* ---------- cartes de problème : le liseré de gauche dit la gravité ---------- */
[class*="st-key-carte_"]{background:var(--surface);border:1px solid var(--line);border-left:6px solid var(--neutre);border-radius:8px;padding:1.2rem 1.4rem 1rem;margin-bottom:1.1rem}
[class*="st-key-carte_critique_"]{border-left-color:var(--danger)}
[class*="st-key-carte_majeure_"]{border-left-color:var(--alerte)}
[class*="st-key-carte_mineure_"]{border-left-color:var(--attention)}
[class*="st-key-carte_info_"]{border-left-color:var(--info)}
.carte-t{display:flex;align-items:baseline;gap:.75rem;margin-bottom:.45rem}
.carte-t .pid{font-size:.85rem;font-weight:500;color:var(--muted);flex:none}
.carte-t h3{margin:0;padding:0;font-size:1.2rem!important;font-weight:650;line-height:1.3}
.cause{font-size:1.02rem;line-height:1.55;max-width:75ch;margin:.2rem 0 1rem}
.etiquette{font-weight:600;color:var(--ink);font-size:.92rem;margin:.9rem 0 .35rem}
.actions{margin:0 0 .8rem;padding:0;list-style:none}
.actions li{position:relative;padding:.3rem 0 .3rem 1.4rem;max-width:75ch;line-height:1.5}
.actions li::before{content:"";position:absolute;left:.1rem;top:.82rem;width:.5rem;height:.5rem;border:2px solid var(--marque);border-radius:2px}

/* ---------- graphe des agents (effet transparence / glassmorphism sur thème clair) ---------- */
.wf-grid{display:grid;grid-template-columns:1fr 28px 1fr 28px 1fr;align-items:stretch;gap:0;margin:.6rem 0 1rem}
.wf-coord,.wf-card{
    background:linear-gradient(180deg,color-mix(in srgb,var(--c,var(--marque)) 7%,rgba(255,255,255,.65)) 0%,rgba(255,255,255,.45) 100%);
    backdrop-filter:blur(10px);
    -webkit-backdrop-filter:blur(10px);
    border:1px solid color-mix(in srgb,var(--c,var(--line)) 28%,rgba(226,232,240,.8));
    border-top:3px solid var(--c,var(--marque));
    border-radius:14px;
    padding:1.05rem 1.15rem;
    box-shadow:0 4px 16px rgba(15,23,42,.04),inset 0 1px 0 rgba(255,255,255,.85);
    transition:transform .15s ease,box-shadow .15s ease;
}
.wf-coord:hover,.wf-card:hover{
    transform:translateY(-2px);
    box-shadow:0 8px 22px rgba(15,23,42,.07),inset 0 1px 0 rgba(255,255,255,.95);
}
.wf-coord.en_cours,.wf-card.en_cours{box-shadow:0 0 0 2px var(--info);animation:pouls 1.4s ease-in-out infinite}
.wf-conn{display:flex;align-items:center;justify-content:center}
.wf-conn span{width:100%;height:2px;background:linear-gradient(90deg,rgba(148,163,184,.35),rgba(148,163,184,.85));position:relative}
.wf-conn span::after{content:"";position:absolute;right:0;top:-3.5px;border-top:4.5px solid transparent;border-bottom:4.5px solid transparent;border-left:6px solid #94A3B8}
.wf-card-h{display:flex;align-items:center;justify-content:space-between;gap:.4rem;margin-bottom:.55rem}
.wf-card-n{width:1.65rem;height:1.65rem;border-radius:50%;background:rgba(255,255,255,.75);border:1px solid rgba(203,213,225,.8);font-size:.8rem;font-weight:700;color:var(--ink);display:inline-flex;align-items:center;justify-content:center}
.wf-card b,.wf-coord b{display:block;color:var(--ink);font-size:1rem;line-height:1.25;margin-bottom:.25rem}
.wf-card small,.wf-coord small{display:block;color:var(--muted);font-size:.82rem;line-height:1.4;margin-bottom:.65rem}
.wf-t{margin-top:auto;color:var(--muted);font-size:.79rem;font-family:var(--mono)}
@media (max-width:860px){.wf-grid{grid-template-columns:1fr;gap:.6rem}.wf-conn{display:none}}
/* ---------- chronologie ---------- */
.chrono{list-style:none;margin:.3rem 0 0;padding:0 0 0 .3rem;border-left:2px solid var(--line)}
.chrono li{position:relative;padding:0 0 1rem 1.2rem}
.chrono li::before{content:"";position:absolute;left:-.47rem;top:.3rem;width:.7rem;height:.7rem;border-radius:50%;background:var(--marque);border:2px solid var(--paper)}
.chrono .h{font-family:var(--mono);font-size:.78rem;color:var(--muted)}
.chrono b{display:block;color:var(--ink);font-size:.95rem;line-height:1.35}
.chrono span.d{display:block;color:var(--text);font-size:.88rem;line-height:1.45;max-width:80ch}

/* ---------- incidents : rappel du problème sélectionné ---------- */
.inc-t{font-size:1.35rem;font-weight:700;color:var(--ink);line-height:1.3;margin:.1rem 0 .35rem}
.inc-m{color:var(--muted);font-size:.86rem;margin-bottom:.7rem}
.inc-m code{font-family:var(--mono);background:var(--surface2);padding:.05rem .4rem;border-radius:4px;color:var(--text)}
.extrait{border-left:3px solid var(--marque);background:var(--surface2);border-radius:4px;padding:.55rem .8rem;margin:.4rem 0 .8rem;font-size:.86rem;line-height:1.5;color:var(--text);white-space:pre-wrap}
.extrait small{display:block;color:var(--muted);margin-bottom:.2rem;font-family:var(--mono)}

/* ---------- thème entreprise moderne : contenu clair, menu ardoise ---------- */
[data-testid="stSidebar"]{--ink:#FFFFFF;--text:#CBD5E1;--muted:#94A3B8;--line:#1E293B;--surface:#1E293B;--surface2:#1E293B}
[data-testid="stSidebarNav"] a[aria-current="page"]{background:linear-gradient(90deg,#2563EB 0%,#1D4ED8 100%);box-shadow:0 2px 8px rgba(37,99,235,0.35)}
[data-testid="stSidebarNav"] a[aria-current="page"] *{color:#FFFFFF!important}
[data-testid="stNavSectionHeader"],[data-testid="stNavSectionHeader"] *{color:#64748B!important}
.sys-t{color:#64748B}
.kpi,[class*="st-key-panneau_"],[class*="st-key-carte_"],.nd,.vide{box-shadow:0 1px 3px rgba(15,23,42,.04),0 1px 2px rgba(15,23,42,.02)}
[data-testid="stMain"] [data-testid="stTextInput"] input,[data-testid="stMain"] textarea,[data-testid="stMain"] [data-testid="stBaseButton-secondary"]{background:#FFFFFF}
.chip{background:#F1F5F9;color:#475569;border:1px solid #E2E8F0}
.valid,.hb .pist{background:#E2E8F0}
.agent .ico{background:#EFF6FF;color:#2563EB}
[class*="st-key-ref_"] button{border-color:#FECACA!important}
[class*="st-key-ref_"] button:hover{background:#FEF2F2!important}
[class*="st-key-conv_actif_"] button{background:#EFF6FF!important;border-color:#BFDBFE!important}
[class*="st-key-chat_supprimer"] button:hover{background:#FEF2F2!important}
.chat-accueil .ico,[data-testid="stChatMessageAvatarAssistant"]{background:linear-gradient(135deg,#2563EB,#4F46E5)!important}
[data-testid="stChatInput"]{box-shadow:0 6px 24px rgba(15,23,42,.08)}
[data-testid="stChatInput"]:focus-within{box-shadow:0 0 0 3px rgba(37,99,235,.15),0 6px 24px rgba(15,23,42,.08)}

/* ---------- connexion et compte ---------- */
[class*="st-key-login_boite"]{max-width:440px;margin:6vh auto 0;background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:2rem 2rem 1.6rem;box-shadow:0 10px 40px rgba(16,24,40,.10)}
.login-t{text-align:center;margin-bottom:1.2rem}
.login-t .ico{display:inline-flex;align-items:center;justify-content:center;width:3.2rem;height:3.2rem;border-radius:14px;background:var(--marque);color:#fff;font-weight:800;font-size:.95rem;letter-spacing:.02em;margin-bottom:.8rem}
.stApp .login-t h1{font-size:1.5rem!important;margin:0 0 .25rem}
.login-t p{color:var(--muted);margin:0;font-size:.92rem}
[class*="st-key-compte"]{margin-top:1rem;padding-top:.8rem;border-top:1px solid var(--line)}
.moi{display:flex;align-items:center;gap:.7rem;padding:.2rem .1rem .6rem}
.moi .av{flex:none;width:2.2rem;height:2.2rem;border-radius:50%;background:var(--marque);color:#fff;font-weight:700;font-size:.82rem;display:flex;align-items:center;justify-content:center}
.moi b{display:block;color:#fff;font-size:.9rem;line-height:1.2}
.moi small{color:#94A3B8;font-size:.76rem}

/* ---------- connexion et compte ---------- */
[class*="st-key-login_boite"]{max-width:440px;margin:6vh auto 0;background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:2rem 2rem 1.6rem;box-shadow:0 10px 40px rgba(16,24,40,.10)}
.login-t{text-align:center;margin-bottom:1.2rem}
.login-t .ico{display:inline-flex;align-items:center;justify-content:center;width:3.2rem;height:3.2rem;border-radius:14px;background:var(--marque);color:#fff;font-weight:800;font-size:.95rem;letter-spacing:.02em;margin-bottom:.8rem}
.stApp .login-t h1{font-size:1.5rem!important;margin:0 0 .25rem}
.login-t p{color:var(--muted);margin:0;font-size:.92rem}
[class*="st-key-compte"]{margin-top:1rem;padding-top:.8rem;border-top:1px solid var(--line)}
.moi{display:flex;align-items:center;gap:.7rem;padding:.2rem .1rem .6rem}
.moi .av{flex:none;width:2.2rem;height:2.2rem;border-radius:50%;background:var(--marque);color:#fff;font-weight:700;font-size:.82rem;display:flex;align-items:center;justify-content:center}
.moi b{display:block;color:#fff;font-size:.9rem;line-height:1.2}
.moi small{color:#94A3B8;font-size:.76rem}

/* ---------- barre latérale fixe et profil collé en bas ---------- */
[data-testid="stSidebarCollapseButton"]{display:none!important}
[data-testid="stSidebar"]{min-width:280px!important;max-width:280px!important}
[data-testid="stSidebarContent"]{display:flex!important;flex-direction:column!important;height:100vh!important}
[data-testid="stSidebarUserContent"]{flex:1 1 auto!important;display:flex!important;flex-direction:column!important;justify-content:flex-end!important;padding-bottom:1rem!important}
/* Masque immédiatement l'ancien affichage grisé pendant l'exécution du pipeline */
    [data-stale="true"] {
        display: none !important;
    }
@media (max-width:760px){.etapes{grid-template-columns:1fr 1fr;row-gap:1rem}.etapes li::before{display:none}.noeud strong{font-size:1.5rem}.hb{grid-template-columns:5.5rem 1fr 2rem}.graphe{flex-direction:column}.fleche{width:100%;height:1.6rem;transform:rotate(90deg)}}
@media (max-width:760px){.etapes{grid-template-columns:1fr 1fr;row-gap:1rem}.etapes li::before{display:none}.noeud strong{font-size:1.5rem}.hb{grid-template-columns:5.5rem 1fr 2rem}.graphe{flex-direction:column}.fleche{width:100%;height:1.6rem;transform:rotate(90deg)}}
@media (prefers-reduced-motion:reduce){.bande{animation:none}.stButton button,[data-testid="stSidebarNav"] a{transition:none}}
"""


def appliquer_style(st):
    """À appeler une fois, dans app.py (le point d'entrée tourne avant chaque page)."""
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


# ============================================================ BRIQUES HTML
def _e(texte):
    return html.escape(str(texte), quote=True)


def badge(texte, ton="neutre"):
    fg, bg = TONS.get(ton, TONS["neutre"])
    return f'<span class="b" style="color:{fg};background:{bg}">{_e(texte)}</span>'


def badges(liste):
    """liste : [(texte, ton), ...]"""
    return '<div class="badges">' + "".join(badge(t, ton) for t, ton in liste) + "</div>"


def chips(textes):
    return "".join(f'<span class="chip">{_e(t)}</span>' for t in textes)


def entete(titre, sous_titre="", droite=""):
    """Titre de page, phrase d'explication, et à droite une info courte (ex. : date de la dernière analyse)."""
    d = f'<div class="droite">{_e(droite)}</div>' if droite else ""
    return f'<div class="entete"><div><h1>{_e(titre)}</h1><p>{_e(sous_titre)}</p></div>{d}</div>'


def zone(titre):
    """Intertitre qui sépare les grandes zones d'une page."""
    return f'<div class="zone">{_e(titre)}</div>'


def titre_panneau(titre, sous_titre=""):
    s = f'<div class="pan-s">{_e(sous_titre)}</div>' if sous_titre else '<div class="pan-s"></div>'
    return f'<div class="pan-t">{_e(titre)}</div>{s}'


def kpi(valeur, libelle, detail="", ton="marque", unite=""):
    u = f" <small>{_e(unite)}</small>" if unite else ""
    d = f'<div class="d">{_e(detail)}</div>' if detail else ""
    return (f'<div class="kpi" style="--c:{COULEUR_TON.get(ton, COULEUR_TON["marque"])}"><div class="v">{_e(valeur)}{u}</div>'
            f'<div class="l">{_e(libelle)}</div>{d}</div>')


def vide(titre, texte):
    return f'<div class="vide"><b>{_e(titre)}</b><span>{_e(texte)}</span></div>'


def bande_statuts(compteurs):
    """compteurs : {'PROBLEM': 2, 'OK': 3, ...} -> jauge proportionnelle + légende chiffrée."""
    presents = [(s, compteurs.get(s, 0)) for s in STATUTS if compteurs.get(s, 0)]
    if not presents:
        return ""
    segments = "".join(
        f'<span title="{_e(STATUTS[s][1])} : {n}" style="flex:{n} 1 0;background:{COULEUR_TON[STATUTS[s][0]]}"></span>'
        for s, n in presents)
    legende = "".join(
        f'<span><i style="background:{COULEUR_TON[STATUTS[s][0]]}"></i><b>{n}</b> {_e(STATUTS[s][1])}</span>'
        for s, n in presents)
    return f'<div class="bande" role="img" aria-label="Répartition des statuts">{segments}</div><div class="legende">{legende}</div>'


def bandeau_noeud(noeud, statut_global, phrase):
    ton, libelle = STATUTS.get(statut_global, ("neutre", statut_global))
    return (f'<div class="noeud"><strong>{_e(noeud)}</strong>{badge(libelle or statut_global, ton)}'
            f'<span class="txt">{_e(phrase)}</span></div>')


def etapes_pipeline(etapes):
    """etapes : [(nom, détail, état)] avec état 'fait', 'ignore' ou 'attente'."""
    items = "".join(f'<li class="{etat}"><span class="pt">{i}</span><b>{_e(nom)}</b><small>{_e(detail)}</small></li>'
                    for i, (nom, detail, etat) in enumerate(etapes, start=1))
    return f'<ol class="etapes">{items}</ol>'


def barre_validation(bilan, couleurs):
    """bilan : {état: nombre} ; couleurs : {état: couleur CSS}. Segments dans l'ordre du dict."""
    segments = "".join(f'<span title="{_e(k)} : {n}" style="flex:{n} 1 0;background:{couleurs[k]}"></span>'
                       for k, n in bilan.items() if n)
    return f'<div class="valid">{segments}</div>' if segments else '<div class="valid"></div>'


def ligne_agent(numero, nom, role, ton, etat):
    return (f'<div class="agent"><div class="ico">{_e(numero)}</div><div class="txt"><div class="nom">{_e(nom)}</div>'
            f'<div class="role">{_e(role)}</div></div>{badge(etat, ton)}</div>')


def ligne_probleme(pid, titre, gravite, confiance):
    b = badges([(NOMS_GRAVITE.get(gravite, gravite), TON_GRAVITE.get(gravite, "neutre")),
                (f"Confiance {confiance}", TON_CONFIANCE.get(confiance, "neutre"))])
    return f'<div class="pb"><span class="pid">{_e(pid)}</span><div class="corps"><div class="t">{_e(titre)}</div>{b}</div></div>'


def barres(items):
    """Barres horizontales. items : [(libellé, nombre, couleur CSS)]. Largeur relative au plus grand nombre."""
    maxi = max((n for _, n, _ in items), default=0) or 1
    return "".join(f'<div class="hb"><span>{_e(lib)}</span><div class="pist"><i style="width:{100 * n / maxi:.0f}%;background:{c}"></i></div>'
                   f"<b>{n}</b></div>" for lib, n, c in items)


def barres_empilees(colonnes, ordre_gravite=("critique", "majeure", "mineure", "info")):
    """Une colonne par analyse. colonnes : [(étiquette, {gravité: nombre})]. Segments colorés par gravité."""
    maxi = max((sum(g.values()) for _, g in colonnes), default=0) or 1
    cols, labs = "", ""
    for etiquette, g in colonnes:
        total = sum(g.values())
        segs = "".join(f'<span title="{_e(NOMS_GRAVITE[k])} : {g[k]}" style="height:{100 * g[k] / maxi * 0.8:.1f}%;'
                       f'background:{COULEUR_TON[TON_GRAVITE[k]]}"></span>' for k in ordre_gravite if g.get(k))
        cols += f'<div class="col"><small>{total}</small>{segs}</div>'
        labs += f"<div>{_e(etiquette)}</div>"
    return f'<div class="sb">{cols}</div><div class="sb-lab">{labs}</div>'


def entete_carte(pid, titre):
    return f'<div class="carte-t"><span class="pid">{_e(pid)}</span><h3>{_e(titre)}</h3></div>'


def liste_actions(actions):
    return '<ul class="actions">' + "".join(f"<li>{_e(a)}</li>" for a in actions) + "</ul>"


def etiquette(texte):
    return f'<div class="etiquette">{_e(texte)}</div>'


def cause(texte):
    return f'<p class="cause">{_e(texte)}</p>'


def etat_systeme(ton_global, libelle_global, lignes):
    """Bloc « état du système » du menu de gauche.
    lignes : [(nom, détail, ton)] -> une pastille colorée par composant."""
    c = COULEUR_TON.get(ton_global, COULEUR_TON["neutre"])
    corps = "".join(
        f'<div class="sys" style="--c:{COULEUR_TON.get(t, COULEUR_TON["neutre"])}"><i></i><span>{_e(nom)}</span><small>{_e(d)}</small></div>'
        for nom, d, t in lignes)
    return (f'<div class="sys-t">SYSTÈME</div><div class="sys-g" style="--c:{c}"><i></i>{_e(libelle_global)}</div>{corps}')


def graphe_agents(agents):
    """Affiche les 3 agents en cartes translucides reliées par des flèches, sans fond opaque."""
    from . import presentation as pr

    if not agents:
        return ""

    def _temps(a):
        if a["heure_debut"]:
            return f'{a["heure_debut"]} → {a["heure_fin"]} · {pr.duree_texte(a["duree_s"])}'
        return "heures non disponibles" if a["statut"] in ("termine", "erreur") else "—"

    def _badges_agent(a):
        mode = f' {badge(a["mode"], "attention" if a["mode"] == "Règles seules" else "info")}' if a.get("mode") else ""
        return f'{badge(a["libelle_statut"], a["ton"])}{mode}'

    morceaux = []
    for i, a in enumerate(agents):
        classe = "wf-coord" if i == 0 else "wf-card"
        morceaux.append(
            f'<div class="{classe} {a["statut"]}" style="--c:{COULEUR_TON[a["ton"]]}">'
            f'<div class="wf-card-h"><span class="wf-card-n">{_e(a["numero"])}</span><div>{_badges_agent(a)}</div></div>'
            f'<b>{_e(a["nom"])}</b><small>{_e(a["role"])}</small>'
            f'<div class="wf-t">{_e(_temps(a))}</div></div>'
        )
        if i < len(agents) - 1:
            morceaux.append('<div class="wf-conn" aria-hidden="true"><span></span></div>')

    return f'<div class="wf-grid">{"".join(morceaux)}</div>'


def chronologie(evenements):
    """evenements : [{heure, titre, detail}] -> liste verticale. Une heure absente est écrite « heure non enregistrée »."""
    if not evenements:
        return vide("Aucun événement", "Cette analyse n'a pas de trace enregistrée.")
    lignes = ""
    for e in evenements:
        h = e["heure"].replace("T", " ")[:19] if e.get("heure") else "heure non enregistrée"
        d = f'<span class="d">{_e(e["detail"])}</span>' if e.get("detail") else ""
        lignes += f'<li><span class="h">{_e(h)}</span><b>{_e(e["titre"])}</b>{d}</li>'
    return f'<ol class="chrono">{lignes}</ol>'


def extrait_doc(reference, texte, limite=700):
    t = texte if len(texte) <= limite else texte[:limite].rstrip() + "…"
    return f'<div class="extrait"><small>{_e(reference)}</small>{_e(t)}</div>'


def titre_incident(identifiant, titre, noeud, date, fichier=None):
    f = f' · fichier {_e(fichier)}' if fichier else ""
    return f'<div class="inc-t">{_e(titre)}</div><div class="inc-m"><code>{_e(identifiant)}</code> · nœud {_e(noeud)} · détecté le {_e(date)}{f}</div>'

def accueil_chat(titre, texte):
    """Écran d'une conversation vide : pastille, titre, phrase d'aide."""
    return f'<div class="chat-accueil"><div class="ico">✦</div><h2>{_e(titre)}</h2><p>{_e(texte)}</p></div>'


def reponse_inconnue():
    """Affichage de « JE NE SAIS PAS » : une pastille et une phrase, plutôt que trois mots en majuscules."""
    return ('<div class="inconnu">' + badge("Hors documentation", "attention")
            + "<p>La documentation indexée ne répond pas à cette question. Reformulez-la, ou précisez la commande ou l'alarme concernée.</p></div>")


def titre_chat(titre, sous_titre):
    return f'<div class="chat-titre"><h1>{_e(titre)}</h1><span>{_e(sous_titre)}</span></div>'



def initiales(nom):
    mots = [m for m in str(nom).split() if m]
    return ("".join(m[0] for m in mots[:2]) or "?").upper()


def titre_connexion(titre, sous_titre):
    return f'<div class="login-t"><div class="ico">MGW</div><h1>{_e(titre)}</h1><p>{_e(sous_titre)}</p></div>'


def carte_compte(nom, role):
    return f'<div class="moi"><div class="av">{_e(initiales(nom))}</div><div><b>{_e(nom)}</b><small>{_e(role)}</small></div></div>'