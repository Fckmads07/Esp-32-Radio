# Livrable 1 — Choix de projet et plan de projet

**Projet : RadioSense — lecteur de musique intelligent**
420-314 — Épreuve finale — Automne 2026 · Cégep Marie-Victorin
Auteur : Madhav Ramdin (projet individuel) · Enseignant : Maxime

> Le plan prévoyait seulement des composants de la liste des composants disponibles du cours
> (`Composants_disponibles.xlsx`), sauf l'ESP32 DevKit V1. Le montage réellement testé
> (3–4 déc. 2026) contient **trois substitutions hors liste**, à faire approuver par Maxime :
> écran OLED SSD1306 au lieu du LCD 16x2, DEL simples + résistances au lieu des White LED Module,
> boutons à 4 pattes au lieu des push button 2 pin (voir sections 5 et 6).

## 1. Problème et fonction du prototype

On laisse souvent la musique jouer dans une pièce vide, et le volume reste trop fort le soir.
RadioSense est un petit lecteur de musique autonome, pour une chambre ou un bureau, qui s'adapte à son environnement.
Il joue des mélodies enregistrées dans la mémoire flash de l'ESP32 (fichiers texte au format RTTTL) sur un buzzer passif.
Un écran I2C (OLED 128x64 dans le montage actuel, LCD 16x2 prévu au départ) affiche le titre, l'état, le numéro de piste et le volume. Trois boutons et un potentiomètre servent à le contrôler.
Quand personne n'est présent pendant 60 s (capteur PIR), il se met en pause et en veille, puis reprend dès qu'une présence est détectée ou qu'un bouton est pressé.
Dans une pièce sombre (photorésistance), il passe en mode NUIT : le volume est plafonné et la DEL est tamisée.

## 2. Diagramme fonctionnel

```mermaid
flowchart LR
  subgraph E[Entrées]
    LDR[Photocell Sensor<br/>luminosité · ADC]
    PIR[PIR Motion Sensor<br/>présence · numérique]
    BTN[3 boutons<br/>préc. · lecture/pause · suiv.]
    POT[Analog Rotation Sensor<br/>volume · ADC]
    MEL[(Mélodies RTTTL<br/>fichiers .txt · mémoire flash)]
  end
  subgraph T[ESP32 — MicroPython]
    CPU[Machine à états<br/>filtrage ADC + hystérésis<br/>anti-rebond · analyse RTTTL<br/>notes non bloquantes · volume PWM]
  end
  subgraph S[Sorties]
    LCD[Écran OLED 128x64<br/>I2C · SSD1306]
    BUZ[Passive Buzzer<br/>PWM · fréquence = note]
    RYT[DEL rythme verte<br/>PWM]
    ETAT[DEL d'état jaune<br/>on/off]
  end
  LDR --> CPU
  PIR --> CPU
  BTN --> CPU
  POT --> CPU
  MEL --> CPU
  CPU --> LCD
  CPU --> BUZ
  CPU --> RYT
  CPU --> ETAT
```

## 3. Diagramme d'états

```mermaid
stateDiagram-v2
  state "DÉMARRAGE" as DEMARRAGE
  state "LECTURE" as LECTURE
  state "PAUSE" as PAUSE
  state "VEILLE" as VEILLE
  state "ERREUR" as ERREUR

  [*] --> DEMARRAGE
  DEMARRAGE --> PAUSE : écran détecté, mélodies chargées
  DEMARRAGE --> ERREUR : écran absent ou aucune mélodie valide
  PAUSE --> LECTURE : bouton LECTURE/PAUSE
  LECTURE --> PAUSE : bouton LECTURE/PAUSE
  LECTURE --> LECTURE : PRÉC./SUIV. ou fin de mélodie
  LECTURE --> VEILLE : aucune présence 60 s
  PAUSE --> VEILLE : aucune présence 60 s
  VEILLE --> LECTURE : présence ou bouton (jouait avant)
  VEILLE --> PAUSE : présence ou bouton (était en pause)
  LECTURE --> ERREUR : aucune mélodie lisible ou écran perdu
  PAUSE --> ERREUR : écran perdu
  ERREUR --> DEMARRAGE : nouvel essai aux 3 s ou bouton

  note right of LECTURE
    Modificateur NUIT (en LECTURE et PAUSE)
    LDR < seuil bas → NUIT : volume max 30 %, DEL tamisée
    LDR > seuil haut → retour normal (hystérésis)
  end note
```

| État | Description | Écran | DEL d'état |
|---|---|---|---|
| DÉMARRAGE | Vérifie l'écran et charge la liste des mélodies | « Chargement… » | éteinte |
| LECTURE | La mélodie joue sur le buzzer (DEL rythme active) | titre, n° de piste, volume, ▶ | éteinte |
| PAUSE | La mélodie est arrêtée temporairement | titre, n° de piste, volume, ❚❚ | éteinte |
| VEILLE | Aucune présence pendant 60 s (reprise au retour ou sur un bouton) | éteint | clignote (1 Hz) |
| ERREUR | Écran non détecté ou perdu, ou aucune mélodie valide | « Aucune mélodie » (si l'écran répond) | allumée fixe |

Un appui sur un bouton compte comme une présence : il repousse la VEILLE et réveille l'appareil.

## 4. Correspondance avec les exigences

| Exigence | Solution choisie |
|---|---|
| Plateforme | ESP32 DevKit V1 (WROOM-32) en MicroPython (remplacement approuvé) |
| Capteur analogique | Photocell Sensor (luminosité) et Analog Rotation Sensor (volume), sur l'ADC1 |
| Capteur numérique | PIR Motion Sensor (présence) |
| Sortie PWM | Buzzer passif (fréquence = note, rapport cyclique = volume) et DEL rythme (luminosité selon le volume de la note) |
| Sortie numérique | DEL d'état (erreur, veille) |
| Composant nouveau | Écran I2C (OLED SSD1306 dans le montage actuel), buzzer passif piloté en fréquence, mélodies RTTTL en mémoire flash |
| Interaction locale | 3 boutons + potentiomètre en façade |
| 2 formes de rétroaction | Visuelle (écran, DEL) et sonore (buzzer passif) |
| Au moins 2 modes | 5 états (DÉMARRAGE, LECTURE, PAUSE, VEILLE, ERREUR) + mode NUIT |
| Réaction intelligente | Pause/veille automatique sans présence, reprise automatique, mode NUIT selon la lumière |
| Traitement des données | Moyenne des lectures ADC, hystérésis, anti-rebond, conversion des notes RTTTL en fréquences et durées |
| Gestion d'erreurs | Écran absent ou perdu, ou aucune mélodie valide → ERREUR, message à l'écran, DEL fixe, nouvel essai ; fichier invalide sauté |
| Code non bloquant | `ticks_ms()`/`ticks_diff()` pour l'enchaînement des notes, la veille et le clignotement (aucun `sleep`) |
| Fonctionnement autonome | Démarrage automatique par `main.py`, aucun ordinateur requis |

## 5. Liste préliminaire des composants

Le nom en premier est celui de la liste des composants disponibles. La colonne « Montage réel »
indique ce qui est réellement branché et testé (3–4 déc. 2026).

| Composant prévu (liste) | Montage réel | Qté | Rôle | Tension | Protocole |
|---|---|---|---|---|---|
| ESP32 DevKit V1 (WROOM-32), hors liste | identique (remplacement approuvé) | 1 | Traitement | 5 V USB (logique 3,3 V) | — |
| LCD Module (LCD 16x2 + PCF8574, 0x27) | **OLED SSD1306 128x64, hors liste** | 1 | Affichage | 3,3 V | I2C (adresse 0x3C) |
| Passive Buzzer | identique | 1 | Jouer les mélodies | 3,3 V (GPIO) | PWM |
| push button 2 pin | **bouton-poussoir à 4 pattes, hors liste** | 3 | Préc. / lecture-pause / suiv. | 3,3 V | Numérique |
| Analog Rotation Sensor (potentiomètre) | potentiomètre 3 pattes sans marquage | 1 | Volume | 3,3 V | Analogique |
| Photocell Sensor (LDR) | identique (module S / + / −) | 1 | Luminosité | 3,3 V | Analogique |
| PIR Motion Sensor | identique | 1 | Présence | 5 V (sortie 3,3 V) | Numérique |
| White LED Module | **DEL simples (verte, jaune) + résistance 110 Ω chacune, hors liste** | 2 | DEL rythme / DEL d'état | 3,3 V (GPIO) | PWM / numérique |
| Power Bank | identique | 1 | Alimentation autonome | 5 V | USB |
| Kit breadboard, fils, boîtier | identique | — | Montage, maquette | — | — |

Les trois substitutions hors liste doivent être approuvées par Maxime ; sinon on revient au LCD Module,
aux White LED Module et aux push button 2 pin, sans changer les broches. Le passage au LCD demande
seulement de changer le pilote d'écran dans le code (`lcd.py` vise encore le LCD 16x2 à 0x27).

## 6. Attribution des broches

Broches vérifiées sur le montage réel les 3 et 4 déc. 2026 (identiques à `src/config.py`).

| GPIO | Composant | Type | Remarque |
|---|---|---|---|
| 21 | Écran SDA (OLED SSD1306) | I2C | Bus I2C par défaut, adresse 0x3C |
| 22 | Écran SCL (OLED SSD1306) | I2C | Bus I2C par défaut |
| 25 | Passive Buzzer | PWM | Fréquence = note, rapport cyclique = volume |
| 32 | Bouton PRÉCÉDENT | Entrée numérique | Pull-up interne, actif à LOW |
| 33 | Bouton LECTURE/PAUSE | Entrée numérique | Pull-up interne, actif à LOW |
| 13 | Bouton SUIVANT | Entrée numérique | Pull-up interne, actif à LOW |
| 34 | Analog Rotation Sensor | ADC1 (11 dB) | Entrée seulement, pas de pull-up interne |
| 35 | Photocell Sensor | ADC1 (11 dB) | Entrée seulement, pas de pull-up interne |
| 14 | PIR Motion Sensor | Entrée numérique | Sortie ≈ 3,3 V |
| 17 | DEL rythme (DEL verte + 110 Ω) | PWM | Broche marquée **TX2** sur la carte |
| 16 | DEL d'état (DEL jaune + 110 Ω) | Sortie numérique | Broche marquée **RX2** sur la carte ; libre sur WROOM, pas sur WROVER |

Vérification : aucun conflit. Seul l'ADC1 est utilisé (l'ADC2 serait inutilisable avec le Wi-Fi), GPIO34–35 servent uniquement d'entrées, et les broches de démarrage (GPIO0, 2, 5, 12 et 15) restent libres.

### Branchement réel des modules

- **Écran OLED** : VCC → 3V3, GND → GND, SDA → D21, SCL → D22.
- **Passive Buzzer** : signal → D25, − → GND.
- **PIR** : VCC → VIN (5 V), OUT → D14, GND → GND.
- **Potentiomètre** (3 pattes, sans marquage, vu de face) : gauche → GND, milieu → D34, droite → 3V3.
  Jamais de 3V3 ni de GND sur la patte du milieu (essai raté : odeur de brûlé).
- **Photorésistance** (module S / + / −) : S → D35, + (milieu) → 3V3, − → GND.
- **DEL** : GPIO → résistance 110 Ω (marron-marron-noir-noir-marron) → patte longue (+) de la DEL ;
  patte courte (−) → GND. Verte sur TX2 (GPIO17), jaune sur RX2 (GPIO16).
  La résistance et la patte de la DEL doivent partager la même rangée de la breadboard,
  et le fil GND ne doit jamais être dans la rangée du GPIO (court-circuit).
- **Boutons à 4 pattes** : les pattes vont par paires toujours reliées ; on branche deux pattes
  **en diagonale** : une vers le GPIO (D32, D33 ou D13), l'autre vers GND. Pull-up interne, actif à LOW.
  Un bouton tourné d'un quart de tour reste « appuyé » en permanence (GPIO relié à GND).

### Schéma de câblage

![Schéma de câblage détaillé de RadioSense sur l'ESP32 DevKit V1](schema_cablage.png)

Fichier modifiable : [`schema_cablage.drawio`](schema_cablage.drawio) (à ouvrir avec draw.io).

## 7. Alimentation

- **5 V (broche VIN, venant de l'USB ou de la Power Bank)** : PIR Motion Sensor.
- **3,3 V (régulateur de l'ESP32)** : écran OLED, Analog Rotation Sensor, Photocell Sensor. Le buzzer et les DEL sont commandés directement par leur GPIO.
- **Précautions**
  - Jamais plus de 3,3 V sur une entrée de l'ESP32 : le potentiomètre et la photorésistance sont alimentés en 3,3 V, jamais en 5 V.
  - OLED en 3,3 V : en 5 V, ses résistances de rappel mettraient SDA et SCL à 5 V.
    Si on revient au LCD 16x2 (5 V) : retirer les résistances de rappel du PCF8574, ou ajouter un convertisseur de niveau.
  - Vérifier le brochage (S, +, −) de chaque module et sa tension au multimètre avant de le brancher.
  - Certaines batteries externes se coupent si la consommation est trop faible : la tester tôt, sinon utiliser un chargeur USB 5 V.
  - Masse commune à tous les modules.

## 8. Organisation du travail

Projet réalisé seul par Madhav Ramdin.

- Montage : écran I2C, buzzer passif, 3 boutons, potentiomètre, photorésistance, PIR, DEL rythme et DEL d'état
- Code : lecture des mélodies RTTTL, liste de pistes, enchaînement non bloquant des notes, volume PWM, DEL rythme
- Code : machine à états, anti-rebond des boutons, affichage à l'écran, PIR (veille), photorésistance (mode NUIT, hystérésis), état ERREUR et DEL d'état
- Maquette : câblage interne du boîtier et façade (écran, boutons, potentiomètre)
- Tests d'intégration, documentation, préparation de l'oral

## 9. Échéancier

| Date | Étape |
|---|---|
| Semaine du 23 nov. | Livrable 1, emprunt du matériel (liste des composants disponibles) |
| Semaine du 30 nov. | **Livrable 2** : chaque module testé seul (LCD, buzzer, boutons, capteurs) |
| Semaine du 7 déc. | **Livrable 3** : intégration complète, machine à états, maquette |
| 10 déc. | **Remise finale** (code, documentation, maquette) |
| Semaine du 14 déc. | **Examen oral** |

## 10. Risques et solutions

| Risque | Solution |
|---|---|
| Pas d'ampli audio ni de lecteur microSD dans la liste | Mélodies RTTTL jouées sur le buzzer passif, stockées dans la mémoire flash de l'ESP32 |
| Son limité du buzzer (une note à la fois, volume peu linéaire) | Volume par rapport cyclique PWM avec une courbe de correction ; mélodies choisies dans la plage où le buzzer sonne bien |
| Bruit de l'ADC (volume qui saute, NUIT qui clignote) | Moyenne de plusieurs lectures + hystérésis |
| Fichier de mélodie invalide ou absent | Fichier vérifié à l'analyse et sauté ; aucune mélodie valide → état ERREUR, message à l'écran, DEL fixe |
| 5 V sur le bus I2C | OLED alimenté en 3,3 V ; avec le LCD 16x2 en 5 V, retirer les résistances de rappel du module ou ajouter un convertisseur de niveau |
| Composants hors liste dans le montage (OLED, DEL simples, boutons 4 pattes) | Faire approuver par Maxime ; sinon remettre les composants de la liste sur les mêmes broches |
| Photorésistance presque tout ou rien (0 dans le noir, 65535 saturé à la lumière) | Seuils 15000 / 22000 avec hystérésis : le mode NUIT bascule bien ; vérifié avec `test_buzzer_lumiere.py` |
| Erreur de branchement sur la breadboard (court-circuit GPIO–GND, bouton mal orienté, fil cassé) | Tester chaque module seul (`tests/`) ; une sortie commandée à 1 qui se relit à 0 signale un court-circuit |
| Brochage et tension différents selon les modules (S, +, −) | Lire la sérigraphie et vérifier au multimètre (Digital Multimeter de la liste) avant de brancher |
| PIR instable (chauffe d'environ 60 s, faux déclenchements) | Délai du PIR au minimum (si le module le permet), attente de stabilisation au démarrage, temporisation de 60 s dans le code |
| Power Bank qui se coupe (consommation trop faible) | La tester dès le Livrable 2 ; sinon chargeur USB 5 V |
| Quantités limitées (ex. Analog Rotation Sensor : 22, White LED Module : 23) | Réserver le matériel dès la semaine du 23 nov. |
