# RadioSense — lecteur de musique intelligent

Projet de l'épreuve finale du cours 420-314 (Cégep Marie-Victorin, automne 2026).

RadioSense est un lecteur de musique autonome sur ESP32 (MicroPython). Il joue des mélodies enregistrées dans sa mémoire flash (format RTTTL) sur un buzzer passif, affiche le titre, la piste et le volume sur un LCD 16x2, se met en veille quand personne n'est présent (capteur PIR) et passe en mode NUIT dans une pièce sombre (photorésistance).

Tous les composants viennent de la liste des composants disponibles du cours, sauf l'ESP32 DevKit V1.

## Membres

- Madhav Ramdin

## Documentation

- [Livrable 1 — Choix de projet et plan de projet](docs/livrable1.md) : diagrammes, états, broches, alimentation, risques
- Version Word : [RadioSense_Livrable1_v4.docx](RadioSense_Livrable1_v4.docx)
- Schéma de câblage : [schema_cablage.png](docs/schema_cablage.png) (modifiable : [schema_cablage.drawio](docs/schema_cablage.drawio))

## Fonctionnement

| Commande | Effet |
|---|---|
| Bouton LECTURE/PAUSE | Lance ou met en pause la mélodie |
| Boutons PRÉC. / SUIV. | Mélodie précédente / suivante (en lecture) |
| Potentiomètre | Volume (0 à 100 %) |

- **Au démarrage**, le LCD affiche « Chargement... », puis l'appareil attend en PAUSE.
- **En lecture ou en pause**, le LCD affiche le titre sur la première ligne, puis la piste, le volume, `N` en mode NUIT et le symbole lecture ou pause. Une mélodie finie enchaîne la suivante.
- **Veille** : sans présence pendant 60 s, la musique s'arrête, l'écran s'éteint et la DEL d'état clignote. Une présence ou un appui sur un bouton fait tout reprendre.
- **Mode NUIT** : dans une pièce sombre, le volume est plafonné à 30 % et la DEL rythme est tamisée.
- **Erreur** : si le LCD ne répond pas ou si aucune mélodie n'est lisible, la DEL d'état reste allumée et l'appareil réessaie toutes les 3 s (ou sur un bouton).

## Structure

```
docs/            documentation des livrables et schéma de câblage
src/             code copié sur l'ESP32
  main.py        boucle principale et machine à états (se lance seul)
  config.py      broches, seuils et délais
  lcd.py         pilotes d'ecran : OLED SSD1306 et LCD 16x2 (config.ECRAN)
  melodie.py     analyse RTTTL, liste de pistes, lecteur de notes non bloquant
  boutons.py     anti-rebond des boutons
  capteurs.py    potentiomètre, photorésistance (NUIT), PIR (présence)
  melodies/      fichiers .txt au format RTTTL
tests/           un script de test par module, lancé sur la carte
```

## Branchements

| GPIO | Composant | Remarque |
|---|---|---|
| 21 / 22 | LCD (SDA / SCL) | I2C, adresse 0x27 (parfois 0x3F) |
| 25 | Buzzer passif | PWM : fréquence = note, rapport cyclique = volume |
| 32 / 33 / 13 | Boutons PRÉC. / LECTURE-PAUSE / SUIV. | Pull-up interne, actifs à LOW |
| 34 | Potentiomètre (volume) | ADC1, alimenté en 3,3 V |
| 35 | Photorésistance | ADC1, alimentée en 3,3 V |
| 14 | PIR | Alimenté en 5 V, sortie 3,3 V |
| 17 (TX2) | DEL rythme | PWM |
| 16 (RX2) | DEL d'état | Sortie numérique |

LCD et PIR en 5 V (VIN), le reste en 3,3 V. Jamais plus de 3,3 V sur une entrée de l'ESP32. Les détails sont dans le [livrable 1](docs/livrable1.md) et le [schéma de câblage](docs/schema_cablage.png).

**Montage actuel (4 déc. 2026)** : mêmes broches, mais trois composants hors liste, à faire approuver : un écran OLED SSD1306 (I2C 0x3C, alimenté en **3,3 V**) au lieu du LCD 16x2, des DEL simples avec une résistance de 110 Ω (verte = rythme, jaune = état) au lieu des White LED Module, et des boutons à 4 pattes branchés en diagonale. `config.ECRAN = "OLED"` choisit le pilote de l'OLED dans `lcd.py` (même affichage en 2 lignes, en gros caractères) ; `ECRAN = "LCD"` revient au LCD 16x2.

## Mise en route

Il faut MicroPython installé sur l'ESP32 et l'outil `mpremote` sur l'ordinateur :

```sh
pip install mpremote
```

Copier le code et les mélodies sur la carte, puis la redémarrer :

```sh
mpremote connect auto fs cp -r src/. :
mpremote connect auto reset
```

`main.py` se lance ensuite seul à chaque mise sous tension, sans ordinateur. Pour voir les messages (changements d'état, erreurs) : `mpremote connect auto repl`.

## Tests

Chaque script de `tests/` vérifie un seul module sur la carte. Copier d'abord `src/` (voir plus haut), puis par exemple :

```sh
mpremote connect auto run tests/test_lcd.py
```

| Script | Ce qu'il vérifie |
|---|---|
| `test_lcd.py` | Adresse I2C, texte, symboles lecture et pause, rétroéclairage |
| `test_buzzer.py` | Notes, rythme, paliers de volume, plage de fréquences |
| `test_del.py` | DEL d'état (fixe, clignotante) et DEL rythme (PWM, tamisée) |
| `test_boutons.py` | Anti-rebond : un seul appui détecté par pression |
| `test_capteurs.py` | Potentiomètre, photorésistance (valeurs pour calibrer NUIT), PIR |
| `test_melodie.py` | Analyse RTTTL, fichiers invalides, lecteur, volume, mode NUIT |

## Réglages

Toutes les constantes sont dans [`src/config.py`](src/config.py). Les premières à vérifier sur le montage :

- `LCD_ADRESSE` : l'adresse que `test_lcd.py` affiche ;
- `LDR_SOMBRE_VALEUR_BASSE`, `LDR_SEUIL_BAS`, `LDR_SEUIL_HAUT` : d'après les valeurs min/max de `test_capteurs.py` ;
- `VOLUME_GAMMA` : si les paliers de volume ne paraissent pas réguliers.

## Ajouter une mélodie

Créer un fichier `.txt` dans `src/melodies/` avec une mélodie au format RTTTL, puis recopier `src/` sur la carte :

```
# Source : air traditionnel, domaine public
Mon titre:d=4,o=5,b=120:c,d,e,c,2g,p,8a,8b,c6
```

- `d` = durée par défaut, `o` = octave par défaut, `b` = tempo ; `p` = silence, `#` = dièse, `.` = note pointée.
- Le titre fait au plus 16 caractères, sans accents (le LCD ne les affiche pas).
- Les lignes qui commencent par `#` sont des commentaires.
- Les pistes sont jouées dans l'ordre des noms de fichiers. Un fichier invalide est sauté sans arrêter l'appareil.
- Seulement des airs du domaine public ou composés pour le projet.
