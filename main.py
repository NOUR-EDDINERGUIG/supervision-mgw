"""Ligne de commande du projet SMA.

    python main.py data/Pre.txt                    # détection par règles seulement
    python main.py data/Pre.txt --llm              # + repli LLM si le format d'une commande a changé
    python main.py data/Pre.txt --agents           # pipeline complet : superviseur -> agent 2 -> agent 3
    python main.py data/Pre.txt --json sortie.json # sauvegarde le résultat
"""
import argparse
import json

from sma.detection import GRAVITE_STATUT, ICONE, analyser_log


def afficher(rapport):
    print(f"\nNœud {rapport['noeud']} — statut global : {ICONE[rapport['statut_global']]} {rapport['statut_global']}\n")
    for r in sorted(rapport["resultats"], key=lambda r: -GRAVITE_STATUT[r["statut"]]):
        print(f"{ICONE[r['statut']]} [{r['statut']}] {r['commande']}  (lecture : {r['lecture']})\n    {r['resume']}")
        for p in r["preuves"][:4]:
            print(f"      · {p[:150]}")


def afficher_pipeline(resultat):
    print("\n".join(resultat["trace"]))
    if resultat["etape3"]:
        print()
        for d in resultat["etape3"]["diagnostics"]:
            print(f"{d['probleme_id']} [confiance {d['confiance']}] {d['titre']} — {d['cause_probable']}")
            for a in d["actions"]:
                print(f"    action à valider : {a}")
            if d.get("sources"):
                print("    sources : " + ", ".join(d["sources"]))
            else:
                print("    (non confirmé par la documentation)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("log", help="fichier de sorties de commandes (session AMOS)")
    p.add_argument("--llm", action="store_true", help="repli LLM pour lire un format inattendu")
    p.add_argument("--agents", action="store_true", help="lance le pipeline multi-agents (LangGraph + LLM)")
    p.add_argument("--json", metavar="FICHIER", help="enregistre le résultat en JSON")
    args = p.parse_args()

    texte = open(args.log, encoding="utf-8", errors="ignore").read()
    if args.agents:
        from sma.agents.superviseur import executer_pipeline
        resultat = executer_pipeline(texte)
        afficher_pipeline(resultat)
    else:
        llm = None
        if args.llm:
            from sma.llm import extraire_llm
            llm = extraire_llm
        resultat = analyser_log(texte, llm)
        afficher(resultat)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(resultat, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
