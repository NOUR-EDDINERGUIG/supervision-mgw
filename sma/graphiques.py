"""Graphiques Plotly du tableau de bord et du pipeline (thème sombre). Chaque fonction renvoie une figure.

Les données viennent de l'historique réel ; une série vide donne une figure sans barre, jamais de valeurs inventées.
"""
import plotly.graph_objects as go

from . import style

COULEURS_GRAVITE = {g: style.COULEUR_TON[t] for g, t in style.TON_GRAVITE.items()}
COULEURS_DECISION = {"accepte": style.COULEUR_TON["ok"], "modifie": style.COULEUR_TON["marque"], "refuse": style.COULEUR_TON["danger"]}
TEXTE, GRILLE = "#D9E2EF", "#223048"


def _habiller(fig, hauteur=280, legende=True):
    fig.update_layout(height=hauteur, margin=dict(l=8, r=8, t=8, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=TEXTE, family="Instrument Sans, system-ui, sans-serif", size=13), showlegend=legende,
                      legend=dict(orientation="h", y=-0.15, font=dict(size=12)), hoverlabel=dict(bgcolor="#16233A"))
    fig.update_xaxes(gridcolor=GRILLE, zeroline=False)
    fig.update_yaxes(gridcolor=GRILLE, zeroline=False)
    return fig


def repartition_gravite(compte):
    """Anneau : compte = {'critique': 2, 'majeure': 5, ...} (les gravités à zéro sont omises)."""
    gardes = [(g, n) for g, n in compte.items() if n]
    fig = go.Figure(go.Pie(labels=[style.NOMS_GRAVITE[g] for g, _ in gardes], values=[n for _, n in gardes], hole=0.62,
                           marker=dict(colors=[COULEURS_GRAVITE[g] for g, _ in gardes], line=dict(color="#111B2E", width=2)),
                           textinfo="value", sort=False, hovertemplate="%{label} : %{value} incident(s)<extra></extra>"))
    return _habiller(fig, 260)


def analyses_dans_le_temps(analyses, maxi=12):
    """Barres empilées : une barre par analyse (les plus anciennes à gauche), segments par gravité."""
    recentes = list(reversed(analyses[:maxi]))
    x = [a["date"].replace("T", " ")[5:16] for a in recentes]
    fig = go.Figure()
    for g in ("critique", "majeure", "mineure", "info"):
        fig.add_trace(go.Bar(name=style.NOMS_GRAVITE[g], x=x, y=[a["gravites"].get(g, 0) for a in recentes],
                             marker_color=COULEURS_GRAVITE[g], hovertemplate="%{y} " + g + "<extra></extra>"))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(title_text="Problèmes", dtick=1)
    return _habiller(fig, 280)


def repartition_decisions(rep):
    """Barres horizontales des décisions de l'équipe réseau : rep = {'accepte': n, 'modifie': n, 'refuse': n}."""
    cles = ["accepte", "modifie", "refuse"]
    fig = go.Figure(go.Bar(y=[style.NOMS_DECISION[c] for c in cles], x=[rep.get(c, 0) for c in cles], orientation="h",
                           marker_color=[COULEURS_DECISION[c] for c in cles], text=[rep.get(c, 0) for c in cles], textposition="outside"))
    fig.update_yaxes(autorange="reversed")
    return _habiller(fig, 180, legende=False)


def statuts_commandes(statuts):
    """Barres des statuts de détection d'une analyse : {'PROBLEM': 3, 'OK': 11, ...}."""
    cles = [s for s in style.STATUTS if statuts.get(s)]
    fig = go.Figure(go.Bar(x=[style.STATUTS[s][1] for s in cles], y=[statuts[s] for s in cles],
                           marker_color=[style.COULEUR_TON[style.STATUTS[s][0]] for s in cles], text=[statuts[s] for s in cles],
                           textposition="outside"))
    return _habiller(fig, 240, legende=False)


def durees_agents(agents):
    """Durée cumulée par agent (secondes), seulement ceux dont la durée est connue."""
    connus = [a for a in agents if a.get("duree_s") is not None]
    fig = go.Figure(go.Bar(x=[a["nom"] for a in connus], y=[a["duree_s"] for a in connus], marker_color=style.COULEUR_TON["marque"],
                           text=[f"{a['duree_s']:.1f} s" for a in connus], textposition="outside"))
    fig.update_yaxes(title_text="secondes")
    return _habiller(fig, 240, legende=False)
