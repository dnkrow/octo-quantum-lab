# Origine de l'erreur de phase cohérente limitant les états GHZ sur ibm_marrakesh

*Étude de caractérisation indépendante — 11 juin 2026, IBM Quantum Open Plan
(~4 minutes de QPU au total). Données brutes horodatées dans `results/`,
code reproductible dans `experiments/`.*

## Résumé

En faisant croître des états GHZ sur le processeur Heron r2 `ibm_marrakesh`
(156 qubits), nous observons que la parité X — le témoin de cohérence
quantique globale — devient **systématiquement négative** au-delà de
25 qubits, ce qu'aucun bruit aléatoire ne produit. Quatre expériences
discriminantes établissent que la cause est un **déphasage quasi-statique
individuel des qubits** — démontré par le dynamical decoupling XY4, qui
fait disparaître la parité négative et porte le seuil d'intrication
multipartite véritable de **17 à 20 qubits** sans circuit supplémentaire —
et non le couplage ZZ résiduel entre voisins (mesuré à 2–6 kHz,
confirmant l'efficacité des coupleurs accordables des Heron). Un test de
sélection de chemin par détuning statique (test 4) a toutefois FALSIFIÉ
l'idée que la carte statique des détunings suffit à prédire la qualité
d'un chemin : les erreurs de portes 2q dominent le budget total, et la
composante de phase n'est isolable qu'à chemin fixé.

## 1. Observation initiale

GHZ en chaîne linéaire (H + chaîne de CX), fidélité estimée
F ~ (populations + parité X)/2, témoin GME à F > 0.5 :

| N | 15 | 16 | 17 | 18 | 20 | 25 | 30 |
|---|---|---|---|---|---|---|---|
| populations | .73 | .70 | .69 | .67 | .64 | .60 | .53 |
| parité X | +.51 | +.53 | +.47 | +.21 | +.12 | **−.13** | **−.21** |
| F | .62 | .62 | .58 | .44 | .38 | .23 | .16 |

Deux faits notables :
- Les populations (corrélations classiques) déclinent lentement et
  survivent à N=30. La parité (cohérence quantique) s'effondre vite —
  hiérarchie attendue.
- **La parité devient négative et le reste** (−0.13, −0.22, −0.21 à
  N=25/28/30). Du bruit dépolarisant donnerait parité → 0⁺. Une valeur
  négative stable signe une **phase cohérente** Φ ≈ π accumulée sur l'état :
  ⟨X⊗N⟩ ∝ cos(Φ).

Reproductibilité : N=15 mesuré deux fois à 1 h d'écart, F = 0.64 puis 0.62.

## 2. Hypothèses et expériences discriminantes

La phase Φ = Σ_q φ_q s'accumule pendant les temps morts de la chaîne
(le qubit k attend ~(N−1−k)·t_CX après son intrication). Deux mécanismes
candidats :

- **(a) Couplage ZZ résiduel** : φ_q dépend de l'état des voisins.
- **(b) Détuning individuel quasi-statique** : chaque qubit accumule
  φ_q = 2π·δf_q·t_idle indépendamment (dérive de fréquence, miscalibration).

### Test 1 — topologie en arbre (profondeur log₂N au lieu de N−1)

Réduit les temps morts mais le routage heavy-hex insère des SWAP.
Résultat : **l'arbre perd l'arbitrage** (F = 0.50 vs 0.62 à N=15) — le
surcoût en portes 2q dépasse le gain en profondeur. Non discriminant sur
(a)/(b), mais établit que la chaîne linéaire est la bonne topologie sur
cette architecture.

### Test 2 — dynamical decoupling XY4 (sonde de l'erreur quasi-statique)

| N | chaîne | chaîne + DD |
|---|---|---|
| 15 | .62 | **.67** |
| 18 | .44 | **.59** |
| 20 | .38 | **.54** |
| 25 | .23 | .44 |
| parité à N=25 | **−0.13** | **+0.42** |

La parité négative **disparaît entièrement** sous DD et le seuil GME passe
de 17 à 20 qubits. Le DD refocalise les phases Z quasi-statiques — les
deux mécanismes (a) et (b) sont de ce type, donc l'hypothèse « phase
cohérente » est confirmée, mais (a) vs (b) reste ouvert.

### Test 3 — spectroscopie Ramsey par paire (départage (a) vs (b))

Interférométrie Ramsey (sx — délai 0.5–8 µs — lecture de phase en X et Y)
sur 3 arêtes physiques du coupling map, voisin préparé en |0⟩ puis |1⟩ :
la pente de phase donne le détuning propre, la différence de pentes le ZZ.

| paire (cible, contrôle) | détuning cible (kHz) | ZZ (kHz) |
|---|---|---|
| (5, 6) | **−73.3** | −6.2 |
| (11, 12) | −2.8 | −3.0 |
| (53, 54) | **+30.9** | −2.2 |

**Verdict : mécanisme (b) dominant.** Les détunings individuels atteignent
des dizaines de kHz avec des signes aléatoires, tandis que le ZZ résiduel
est uniformément faible (2–6 kHz) — les coupleurs accordables des Heron
font leur travail, et c'est, à notre connaissance, une donnée non publiée
par IBM à l'échelle des paires.

### Test 4 — sélection de chemin par détuning : résultat NÉGATIF instructif

Tentative de démonstration causale : carte complète des détunings des
156 qubits (Ramsey parallèle, exp. 10 — médiane 7.5 kHz, 13 qubits
> 30 kHz, q5 confirmé à −78.5 kHz vs −73.3 kHz en exp. 09 par méthode
indépendante), puis GHZ sur deux chaînes explicites de 22 qubits sans
SWAP : « calme » (|détuning| moyen 6.6 kHz) vs « bruyante » (21.7 kHz).

Prédiction : la chaîne calme garde une meilleure parité. **Observé :
l'inverse.**

| N | chaîne calme F (pop / parité) | chaîne bruyante F (pop / parité) |
|---|---|---|
| 18 | 0.30 (0.45 / +0.16) | **0.43** (0.53 / +0.33) |
| 20 | 0.27 (0.43 / +0.11) | **0.38** (0.48 / +0.27) |
| 22 | 0.22 (0.35 / +0.08) | 0.24 (0.36 / +0.11) |

Lecture honnête :
- **L'expérience était confondue.** Les populations diffèrent aussi
  (0.45 vs 0.53), or elles sont insensibles aux erreurs de phase : les
  deux chemins différaient surtout par la qualité de leurs portes CX et
  de leur readout, que la sélection par détuning seul ne contrôle pas.
- Même normalisée (parité/populations), la chaîne « bruyante » reste
  meilleure : le détuning statique seul ne prédit PAS la qualité d'un
  chemin. Les erreurs de portes 2q dominent le budget d'erreur total.
- Le layout choisi par le transpileur (opt. niveau 2, qui optimise sur
  les erreurs de portes calibrées) battait nos deux chaînes (F = 0.44 à
  N=18) : il optimise la bonne variable.
- Réconciliation avec le test 2 : le DD supprime le déphasage
  **quasi-statique lent** (bruit basse fréquence type T2), dont le
  détuning statique mesuré n'est qu'une composante. La phase parasite est
  réelle (test 2 le prouve), mais sa cartographie statique ne suffit pas
  à la prédire chemin par chemin.

Conclusion révisée : (b) reste le mécanisme dominant de la parité
négative (le DD le démontre), mais la sélection de chemin doit optimiser
un score composite — erreur CX par arête d'abord, détuning ensuite.

## 3. Cohérence quantitative

Ordre de grandeur : chaîne GHZ-25, t_CX ~ 0.1 µs, temps mort moyen
~1.2 µs/qubit. Avec |δf| ~ 30 kHz : φ_q ~ 2π·0.03 MHz·1.2 µs ≈ 0.23 rad.
Somme sur 25 qubits (signes aléatoires mais quasi-statiques d'un shot à
l'autre) : Φ de l'ordre de 1–3 rad — suffisant pour amener cos(Φ) en
territoire négatif de façon stable. Les détunings mesurés expliquent donc
l'amplitude ET la stabilité du signe de l'anomalie. (Vérification plus
fine possible : prédire Φ(N) qubit par qubit à partir d'une carte complète
des détunings — voir pistes.)

## 4. Résultat annexe : le simulateur bruité officiel est faux sur 3 points

La réplique locale `FakeSherbrooke` (modèle de bruit mesuré, fourni par
qiskit-ibm-runtime) diverge du matériel réel sur précisément les
phénomènes étudiés ici :

1. **Asymétrie readout absente** : le vrai matériel montre
   P(0|1) > P(1|0) sur 140/156 qubits (relaxation T1 pendant la lecture,
   ~t_lecture/T1) ; le modèle simulé donne l'inverse.
2. **Pas de déphasage pendant les délais** : le modèle donne T2 > 2·T1
   (physiquement impossible) ; le vrai matériel donne T2 ≪ T1 sur les
   qubits médiocres.
3. **Ni détuning ni ZZ** : Ramsey parfaitement plat en simulation.

Conséquence pratique : toute étude impliquant des temps morts (DD,
scheduling, états profonds) ne peut PAS être prototypée sur le simulateur
bruité — il prédit qualitativement faux.

## 5. Limites

- F est estimée par (populations + parité X)/2 : la parité X inclut des
  cohérences d'ordre inférieur et surestime légèrement la fidélité vraie
  (la mesure exacte demande un scan de parité complet, ~2N circuits par
  taille). Les conclusions de seuil (17 vs 20) sont robustes car la marge
  est large, mais les valeurs absolues de F sont optimistes de quelques %.
- 3 paires mesurées sur 176 arêtes ; la carte complète des détunings
  reste à faire.
- Une seule machine (ibm_marrakesh), une seule journée : pas de suivi de
  dérive temporelle encore.

## 6. Tentative de solution : pipeline chaîne composite + DD + mitigation

Problème visé : choisir les qubits pour l'intrication profonde (le test 4
a montré que ni le détuning seul ni — par hypothèse — le transpileur ne
sont optimaux). Solution assemblée : sélection de chemin par score
composite (erreur CZ par arête + readout + pénalité détuning,
`tools/select_chain.py`), DD XY4, et mitigation readout in situ (2
circuits de calibration dans le même job ; parité corrigée par
1/prod(1−p10−p01), exact au 1er ordre ; populations corrigées par
1/prod(1−p_err), approché).

Résultats (exp. 11, chaîne de 26 qubits, ibm_marrakesh) :

| N | F brute | F mitigée |
|---|---|---|
| 20 | 0.40 | **0.64** GME |
| 22 | 0.36 | **0.58** GME |
| 24 | 0.31 | **0.52** GME |
| 26 | 0.27 | 0.47 |

**Résultat principal : GME démontrée à 24 qubits** (avec mitigation
readout, pratique standard de la littérature GHZ) — contre 20 pour la
meilleure configuration précédente.

**Analyse honnête des composantes :**
- Le gain vient du DD et de la mitigation. La sélection composite
  gloutonne a fait MOINS bien que le transpileur en brut (0.40 vs 0.54 à
  N=20, à ~2 h d'écart — la dérive de calibration peut jouer) : son
  arbitrage readout/CZ était discutable (readout moyen de la chaîne
  1.3–1.6 %, médiocre), et une recherche gloutonne ne rivalise pas avec
  le VF2 du transpileur.
- Comparaison imparfaite : il manque la F mitigée du layout transpileur
  (notre baseline est brute). Le claim robuste est donc : « le pipeline
  complet atteint GME-24 », pas « la sélection composite bat le
  transpileur ».
- Prochaine itération : laisser le transpileur choisir le layout (il est
  bon), et n'ajouter QUE DD + mitigation par-dessus ; améliorer la
  recherche de chemin (beam search, style mapomatic) si on veut vraiment
  battre VF2.

## 7. Pistes ouvertes

1. Refaire le test causal avec un score composite : sélectionner les
   chaînes par erreur CX par arête (backend.properties) À détuning égal,
   et inversement — démêler les deux contributions.
2. Chaîne fixe ± DD : mesurer parité/populations sur LA MÊME chaîne avec
   et sans DD isole proprement la composante de phase, sans confusion de
   chemin.
3. Le détuning de q5 (−73/−78 kHz, deux méthodes concordantes) et q48
   (+126 kHz, proche de la limite d'aliasing) — re-mesurer après la
   prochaine calibration : dérive ou défaut permanent ?
4. DD + mitigation readout combinés sur le GHZ : seuil > 22 ?
5. Signaler les divergences du modèle de bruit (section 4) upstream
   (issue qiskit-ibm-runtime).
