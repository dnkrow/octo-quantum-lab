# Octo — banc d'expérimentation quantique

> **[RESEARCH.md](RESEARCH.md)** : étude complète « Origine de l'erreur de
> phase cohérente limitant les états GHZ sur ibm_marrakesh » — observation,
> hypothèses, expériences discriminantes, verdict (détuning quasi-statique
> dominant, ZZ résiduel 2–6 kHz), et 3 divergences documentées du
> simulateur bruité officiel.

Petit labo Qiskit pour caractériser de vraies machines quantiques IBM.
Stratégie : développer et déboguer gratuitement en local (simulateur +
réplique bruitée d'un vrai QPU), et garder les 10 min/mois du plan gratuit
IBM pour les runs qui comptent.

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\pip install qiskit qiskit-ibm-runtime qiskit-aer matplotlib
```

## Les trois cibles

Chaque expérience accepte `--target` :

| Cible   | Quoi                                                | Coût |
|---------|-----------------------------------------------------|------|
| `ideal` | Simulateur parfait (Aer), zéro bruit                | gratuit, illimité |
| `fake`  | Réplique locale d'`ibm_sherbrooke` (127 qubits) avec son vrai modèle de bruit | gratuit, illimité |
| `ibm`   | Vrai QPU IBM (le moins chargé)                      | minutes du plan gratuit |

## Expériences

```powershell
# 01 — État de Bell : sanity check + mesure du bruit cumulé
.\.venv\Scripts\python experiments\01_bell.py --target fake

# 02 — Calibration readout : P(1|0) et P(0|1) par qubit, résultats en JSON
.\.venv\Scripts\python experiments\02_readout_calibration.py --target fake --qubits 5
```

Les résultats de calibration sont horodatés dans `results/` pour pouvoir
suivre la dérive des machines dans le temps.

## Brancher le vrai hardware IBM (une fois)

1. Crée un compte gratuit sur <https://quantum.cloud.ibm.com/> (pas de CB)
2. Copie ta clé API depuis le tableau de bord
3. `python setup_ibm.py TA_CLE_API`
4. Relance n'importe quelle expérience avec `--target ibm`

## Premiers résultats (2026-06-11)

| Mesure | `fake` (Sherbrooke, Eagle r3) | `ibm` (ibm_marrakesh, Heron r2) |
|---|---|---|
| Fidélité Bell | 96.00 % | **98.22 %** |
| Erreur readout moyenne (5 qubits) | 1.0–2.4 % | **0.35–1.26 %** |
| Asymétrie P(0\|1) > P(1\|0) | 0/5 qubits | **5/5 qubits** |

Observations :
- Le vrai Heron r2 est nettement meilleur que le modèle de bruit de
  l'ancien Eagle — normal, deux générations d'écart.
- Sur le vrai hardware, P(0|1) domine sur les 5 qubits : signature
  attendue de la relaxation T1 pendant la lecture. Le modèle de bruit
  `fake` ne reproduit PAS cette asymétrie — première divergence
  simulateur/réalité documentée par ce projet.

### Cohérence T1 / T2-echo (exp. 03, ibm_marrakesh, qubits 0–4)

| | `fake` (Sherbrooke) | `ibm` (ibm_marrakesh) |
|---|---|---|
| T1 | 270–383 µs | 99–369 µs (médian 195 µs) |
| T2 echo | 822–1326 µs | **37–67 µs** |
| Ratio T2/T1 | 2.2–4.2 (**impossible** : T2 ≤ 2·T1) | 0.10–0.68 (physique) |

Observations :
- Le modèle de bruit local ne simule PAS le déphasage pendant les délais :
  il donne des T2 > 2·T1, physiquement impossibles. Sur la vraie machine,
  c'est l'inverse : le déphasage domine largement (T2 ≪ T1).
- Cohérence inter-expériences : le qubit 0 a le meilleur T1 (369 µs) ET la
  plus faible erreur P(0|1) (0.56 %) — la relaxation pendant la lecture
  (~1–2 µs) prédit un ordre de grandeur t_lecture/T1 ≈ 0.5–1.5 %, compatible
  avec les taux mesurés en exp. 02.

### Randomized benchmarking 1 qubit (exp. 04, ibm_kingston, qubits 0–4)

| | `fake` (Sherbrooke) | `ibm` (ibm_kingston) |
|---|---|---|
| EPC (erreur/Clifford) | 0.6–6.2 e-4 (médian 1.5e-4) | 2.7e-4 – 1.3e-3 (médian 8.5e-4) |

### Mitigation readout sur état de Bell (exp. 05, ibm_kingston)

- Readout q0 de Kingston : P(1|0) = **11.87 %** — un ordre de grandeur pire
  que les qubits de Marrakesh (exp. 02 : 0.13–0.60 %).
- Fidélité Bell : 95.04 % (brut) → ~100 % (mitigé). Le 100.00 % exact est
  un artefact du clipping des probabilités négatives ; la vraie valeur
  mitigée est ~99.5 % ± bruit statistique.
- Malgré un readout 20x pire que Marrakesh, la mitigation récupère
  l'essentiel : c'est exactement son cas d'usage.

### Leçon méthodologique

`least_busy` a choisi ibm_marrakesh pour les exp. 01–03 puis ibm_kingston
pour les exp. 04–05 : les chiffres ne sont PAS comparables entre machines
(variabilité énorme, cf. readout q0). Pour toute étude longitudinale,
figer le backend explicitement.

### RB 2 qubits (exp. 06, ibm_marrakesh, paire [0,1])

- EPC 2 qubits : **5.79e-3** par Clifford (alpha = 0.99228)
- Erreur par porte 2q estimée (~1.5 CZ/Clifford) : **3.9e-3**, légèrement
  au-dessus de la spec Heron (~2-3e-3)
- Ratio vs 1 qubit : les portes 2q sont ~5-10x plus bruitées — c'est bien
  elles qui limitent la profondeur exploitable des circuits.

### Cartographie readout 156 qubits (exp. 07, ibm_marrakesh)

- Médiane 1.07 % d'erreur, mais distribution à queue lourde : 11 qubits
  > 5 %, 4 qubits > 10 %, et q130 à **48.9 %** (readout quasi aléatoire).
- Meilleurs qubits : q6, q12, q87, q54, q134 (0.31–0.37 %) — à privilégier
  pour les prochaines expériences.
- **Asymétrie P(0|1) > P(1|0) sur 140/156 qubits** : la signature de
  relaxation T1 observée sur 5 qubits en exp. 02 est confirmée à l'échelle
  de la puce entière.
- Coût : 2 circuits. Le meilleur ratio information/budget du projet.

### GHZ scaling (exp. 08, ibm_marrakesh, layout choisi par le transpileur)

| N qubits | 2 | 5 | 10 | 15 | 16 | 17 | 18 | 20 | 25 | 30 |
|---|---|---|---|---|---|---|---|---|---|---|
| F estimée | .97 | .84 | .77 | .62–.64 | .62 | **.58** | .44 | .38 | .23 | .16 |

- **Seuil d'intrication véritable : N = 17** (F = 0.58) ; N = 18 casse
  (0.44). Reproductibilité vérifiée : N=15 mesuré deux fois à 1 h
  d'écart donne 0.64 puis 0.62.
- Les deux indicateurs meurent différemment : les populations déclinent
  doucement (encore 0.53 à N=30 — les corrélations classiques survivent),
  la parité X (cohérence quantique) s'effondre exponentiellement.
- **Parité NÉGATIVE à N >= 25** (-0.13 à -0.22) : du bruit aléatoire
  donnerait une parité -> 0. Une valeur négative systématique signe une
  erreur de phase COHÉRENTE (rotations ZZ parasites pendant la chaîne de
  CX ?) — en principe corrigeable par calibration, contrairement à la
  décohérence. -> Investiguée et CONFIRMÉE ci-dessous.

### Diagnostic de la parité négative (exp. 08 --topology/--dd, ibm_marrakesh)

Comparaison aux mêmes tailles, même machine, à ~10 min d'écart :

| N | chaîne (référence) | arbre log-depth | chaîne + DD XY4 |
|---|---|---|---|
| 15 | 0.62 | 0.50 | **0.67** |
| 17 | 0.58 | 0.54 | **0.60** |
| 18 | 0.44 | 0.50 | **0.59** |
| 20 | 0.38 | 0.38 | **0.54** |
| 22 | 0.39 | 0.39 | 0.46 |
| 25 | 0.23 | 0.24 | 0.44 |

- **Hypothèse confirmée** : avec dynamical decoupling XY4, la parité à
  N=25 passe de **-0.13 à +0.42**. L'erreur dominante des grands GHZ était
  bien une phase cohérente quasi-statique accumulée pendant les temps
  morts — supprimée par les impulsions de refocalisation, pas par
  de la magie : c'est exactement ce que DD sait faire.
- **Le seuil GME passe de 17 à 20 qubits**, gratuitement (DD est une
  option du runtime, zéro circuit en plus).
- **L'arbre log-depth perd l'arbitrage** : sur la topologie heavy-hex, les
  SWAP insérés par le routage coûtent plus cher que la profondeur
  économisée (populations 0.56 vs 0.73 à N=15).

### Validation des meilleurs qubits (exp. 02 + 03 rejouées sur q6,12,87,54,134)

- Readout : 0.30–0.54 % d'erreur — la cartographie (exp. 07) prédisait
  0.31–0.37 % : confirmé (q87 a légèrement dérivé). vs 0.35–1.26 % sur
  les qubits 0–4 par défaut.
- Asymétrie P(0|1) > P(1|0) : 5/5, encore.
- T2 echo : **113–260 µs** contre 37–67 µs sur les qubits 0–4 — les bons
  qubits readout sont aussi 3x plus cohérents. q54 est le champion :
  T1 = 261 µs, T2 = 260 µs, readout 0.30 %.
- Leçon : sélectionner ses qubits via une cartographie préalable change
  TOUT ; les qubits 0–4 par défaut sont médiocres sur cette machine.

### Figures

`tools/plot_chipmap.py` génère une heatmap + histogramme de la
cartographie (results/chipmap_*_heatmap.png) — 0 s de QPU.

### Spectroscopie Ramsey ZZ/détuning (exp. 09, ibm_marrakesh)

| paire (cible, contrôle) | détuning (kHz) | ZZ résiduel (kHz) |
|---|---|---|
| (5, 6) | −73.3 | −6.2 |
| (11, 12) | −2.8 | −3.0 |
| (53, 54) | +30.9 | −2.2 |

Verdict de l'enquête GHZ : la phase parasite vient du **détuning
individuel quasi-statique** (dizaines de kHz, signes aléatoires), pas du
ZZ (uniformément 2–6 kHz — les coupleurs accordables Heron fonctionnent).
Détails, cohérence quantitative et limites dans [RESEARCH.md](RESEARCH.md).

### Carte des détunings + test causal par chemins (exp. 10 + 08 --layout)

- Carte Ramsey des 156 qubits (exp. 10) : médiane 7.5 kHz, 13 qubits
  > 30 kHz, extrêmes q48 (+126 kHz) et q5 (−78.5 kHz, confirmé vs exp. 09).
- Test causal chaîne « calme » (6.6 kHz) vs « bruyante » (21.7 kHz) :
  **prédiction falsifiée** — la bruyante gagne (F 0.43 vs 0.30 à N=18).
  L'expérience était confondue par la qualité des portes CX, non
  contrôlée par la sélection sur détuning seul. Analyse complète dans
  [RESEARCH.md](RESEARCH.md) (test 4).
- Outils : `tools/find_chains.py` (chaînes connectées par score),
  exp. 08 `--layout` (chaîne physique explicite sans SWAP).

### GHZ record : pipeline complet (exp. 11, ibm_marrakesh)

Chaîne composite (tools/select_chain.py) + DD XY4 + mitigation readout
in situ : **GME démontrée à 24 qubits** (F mitigée 0.52 ; 0.64 à N=20),
contre 20 pour la meilleure config précédente. Analyse des composantes
dans [RESEARCH.md](RESEARCH.md) §6 : le gain vient de DD + mitigation ;
la sélection gloutonne fait moins bien que le transpileur en brut.

## Pistes suivantes

- Layout transpileur + DD + mitigation (la combinaison probablement
  optimale — il manque cette mesure pour fermer la comparaison)
- Test causal propre : même chaîne fixe ± DD (isole la phase sans changer
  de chemin) ; beam search façon mapomatic si on veut battre VF2
- Re-mesurer q5 (−78 kHz) et q48 (+126 kHz) après la prochaine
  calibration : dérive ou défaut permanent ?
- DD + mitigation readout combinés sur le GHZ : seuil > 22 ?
- Issue upstream qiskit-ibm-runtime sur les 3 divergences du modèle de bruit
- RB 2 qubits sur la meilleure paire connectée (autour de q54 ?)
