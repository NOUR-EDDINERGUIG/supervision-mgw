# Supervision MGW — système multi-agents d'analyse de logs

Application d'aide au diagnostic d'équipements MGW (Ericsson). Elle lit un log AMOS/MoShell, détecte les anomalies, les regroupe, propose des causes probables et des actions, puis laisse l'équipe réseau les valider. **Aucune commande n'est exécutée sur les équipements.**

**Technologies :** Python, Streamlit, LangGraph, Gemini / Groq, Cohere, Chroma, SQLite, Plotly.

> Ce dépôt ne contient ni logs, ni base de données, ni documentation technique, ni clés API.

## Architecture

```mermaid
flowchart TD
    A[Log AMOS] --> B[Agent 1 : nettoyage et détection par règles]
    B -->|aucune anomalie| Z[Arrêt]
    B -->|anomalie| C[Agent 2 : regroupement et recherche documentaire]
    C --> D[Agent 3 : diagnostic et recommandations]
    D -->|trop de confiance faible| C
    D --> E[Validation par l'équipe réseau]
    E --> F[(Historique SQLite)]
```

## Explication de chaque étape

### 1. Nettoyage et anonymisation (`sma/detection.py`)
Les couleurs du terminal sont retirées. Les noms d'utilisateur repérés, adresses IP, e-mails et mots de passe écrits sous la forme `clé: valeur` sont masqués avant l'analyse.

### 2. Découpage et lecture du log (`sma/detection.py`)
Le texte est découpé à chaque invite `NOEUD> commande`. Chaque commande reconnue (`altk`, `lgea`, `pdiff`, `std`, `st`, `cabx`, `pmr`, `systemcheck`, `get ... HealthCheck`) a sa propre fonction de lecture. La lecture est ensuite vérifiée. Si le format est inattendu, la commande est marquée `UNPARSED` ; un repli par LLM est disponible en ligne de commande (`--llm`).

### 3. Détection par règles (`sma/detection.py`)
Des règles Python attribuent un statut : `OK`, `INFO`, `WARNING` ou `PROBLEM`. Le statut global est le plus grave rencontré.

### 4. Supervision (`sma/agents/superviseur.py`, `routage.py`)
Un graphe LangGraph décide de la suite. Sans anomalie, il s'arrête. Sinon, il appelle les agents 2 puis 3. Si au moins la moitié des diagnostics sont en confiance « faible » (et que le LLM a répondu), il relance une fois ces deux agents. Chaque nœud est chronométré.

### 5. Regroupement des anomalies (`sma/agents/analyse.py`)
Le LLM réunit les anomalies liées en problèmes et sépare faits et hypothèses. Python ignore les identifiants inventés, ajoute les anomalies oubliées et empêche de baisser la gravité. Sans LLM, chaque anomalie forme un problème.

### 6. Recherche documentaire — RAG (`sma/rag.py`)
Les PDF, TXT et MD de `docs/` sont découpés en morceaux (3000 caractères, chevauchement de 400), transformés en vecteurs avec Cohere et stockés dans Chroma. Pour chaque problème, les extraits trouvés sont reclassés et limités à 3 par document.

### 7. Diagnostic et recommandations (`sma/agents/diagnostic.py`)
Le LLM propose une cause, un niveau de confiance et des actions. Les sources citées sont vérifiées ; sans source, la confiance ne peut pas être « forte ».

### 8. Validation humaine (`sma/validation.py`)
L'équipe accepte, modifie ou refuse chaque diagnostic. Un refus relance l'agent 3 uniquement sur le problème concerné.

### 9. Historique et comptes (`sma/stockage.py`, `sma/auth.py`)
Les résultats, décisions et conversations sont enregistrés dans SQLite ; le log brut ne l'est pas. Les mots de passe sont stockés sous forme d'empreinte salée (PBKDF2-SHA256).

### 10. Interface et chatbot (`app.py`, `views/`, `sma/chatbot.py`)
L'interface Streamlit propose le tableau de bord, l'analyse, les incidents, la validation et l'historique. L'assistant répond aux questions à partir des documents indexés et peut expliquer une analyse.

## Installation

```bash
python -m venv venv
venv\Scripts\activate          # Linux/macOS : source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env         # Linux/macOS : cp .env.example .env
```

Ajoutez vos clés dans `.env`, et vos propres documents dans `docs/`.

```bash
python -m sma.rag indexer      # indexer les documents
python -m streamlit run app.py # lancer l'application
```

Au premier lancement, l'application demande de créer le compte administrateur.

En ligne de commande : `python main.py chemin/vers/log.txt --agents`

## Limites et confidentialité
- L'anonymisation ne masque pas tout (par exemple les noms de nœuds).
- Des extraits du log et des documents sont envoyés à des services externes (Gemini, Groq, Cohere). Utilisez uniquement des données que vous avez le droit de leur transmettre.
