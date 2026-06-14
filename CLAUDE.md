# Octo — banc d'expérimentation quantique (IBM Quantum)

Labo Qiskit personnel : caractérisation de vrais QPU IBM avec le plan
gratuit (Open Plan, 10 min de QPU par cycle de 28 jours). Session du
2026-06-11 : ~9 min consommées — **vérifier le budget restant sur
https://quantum.cloud.ibm.com/ avant tout run `--target ibm`**.

## Démarrage rapide

- venv : `.\.venv\Scripts\python` (qiskit 2.4.1, qiskit-ibm-runtime, aer,
  scipy, matplotlib)
- Compte IBM déjà configuré sur cette machine (clé dans `~/.qiskit/`).
  Si besoin de re-enregistrer : `python setup_ibm.py CLE_API`
- QPU accessibles : ibm_fez, ibm_marrakesh, ibm_kingston (Heron r2,
  156 qubits)

## Règles apprises (ne pas réapprendre à mes dépens)

1. **Toujours figer la machine** : `--backend ibm_marrakesh`. `least_busy`
   change de machine silencieusement et casse toute comparaison
   (variabilité énorme : readout q0 = 0.13 % sur marrakesh vs 11.9 % sur
   kingston).
2. **Workflow** : valider sur `--target fake` (gratuit, illimité), ne
   lancer `--target ibm` qu'une fois le script correct. Runs ibm en
   arrière-plan (file d'attente).
3. **Le simulateur `fake` est qualitativement FAUX sur 3 points** :
   asymétrie readout inversée, aucun déphasage pendant les délais
   (T2 > 2·T1 impossibles), Ramsey plat (ni détuning ni ZZ). Ne JAMAIS
   prototyper une expérience à délais/DD dessus — mécanique seulement.
4. Circuits avec `delay` : `scheduling_method="asap"` obligatoire, et pas
   de `measure_all()` (sa barrière plante ConstrainedReschedule) — utiliser
   un `ClassicalRegister(n, "meas")` explicite.
5. Console Windows cp1252 : pas de caractères ≈ ≤ ⊗ dans les `print`
   (UnicodeEncodeError est une sous-classe de ValueError → faux « fit KO »).
6. Aer ne simule pas 127+ qubits : utiliser `--qubits N` sur fake.
7. RB : barrières entre Cliffords sinon le transpileur simplifie tout en
   identité.

## Structure

- `experiments/01..11_*.py` — expériences numérotées, toutes avec
  `--target ideal|fake|ibm`, `--backend`, et souvent `--layout`
  (qubits physiques explicites)
- `tools/` — analyses locales 0 s de QPU : `plot_chipmap.py`,
  `plot_ghz.py`, `find_chains.py N`, `select_chain.py N`
- `results/` — tous les runs en JSON horodatés + figures PNG
- `README.md` — résultats par expérience ; `RESEARCH.md` — l'étude
  complète (mini-papier, à lire en premier)

## Acquis scientifiques (détails dans RESEARCH.md)

- **Record : GME à 24 qubits** (exp. 11 : chaîne + DD XY4 + mitigation
  readout in situ ; F mitigée 0.52). Sans mitigation : 20 (DD), 17 (nu).
- La parité négative des grands GHZ = déphasage quasi-statique individuel
  (prouvé par DD), PAS le ZZ (mesuré à 2–6 kHz — coupleurs Heron OK).
- 2 falsifications assumées : sélection de chemin par détuning seul
  (confondue par les erreurs CZ) ; sélection composite gloutonne (perd
  contre le transpileur en brut : 0.40 vs 0.54 à N=20).
- Meilleurs qubits marrakesh : q54 (T1=261 µs, T2=260 µs, readout 0.30 %),
  puis q6, q12, q87, q134. Dériveurs : q5 (−78 kHz, confirmé 2 méthodes),
  q48 (+126 kHz, proche aliasing). Qubit mort : q130 (readout 48.9 %).
- Chiffres de référence marrakesh : readout médian 1.07 %, EPC 1q
  ~8.5e-4 (kingston), erreur CZ ~3.9e-3, T1 médian ~200 µs.

## Prochaines étapes (priorité décroissante)

1. **Layout transpileur + DD + mitigation** (exp. 11 sans --layout à
   implémenter, ou extraire le layout choisi par opt2) — la comparaison
   manquante ; probablement > 24 qubits GME.
2. Test causal propre : MÊME chaîne fixe ± DD (isole la phase sans
   changer de chemin).
3. Re-mesurer q5/q48 après recalibration (dérive ou défaut permanent ?)
   et suivi de dérive général (relancer exp. 07/10, comparer les JSON).
4. Sans QPU : notebook publiable depuis RESEARCH.md ; issue upstream
   qiskit-ibm-runtime sur les 3 divergences du modèle de bruit ; dossier
   crédits recherche (IBM credits / appels HQI-GENCI).

## Contexte utilisateur

Malou découvre le quantique (vulgariser sans infantiliser, répondre en
français). Objectif long terme : bâtir un track record de caractérisation
pour candidater à des accès recherche. Le budget QPU est précieux —
annoncer le coût estimé avant chaque salve ibm.
