# config.py - broches et constantes de RadioSense
#
# Toutes les broches, seuils et delais du projet sont ici, jamais en dur dans
# le code. Toute modification du cablage doit aussi etre reportee dans
# docs/livrable1.md et dans le Word du livrable en cours.

# ---------------------------------------------------------------------------
# Broches (ESP32 DevKit V1, WROOM-32)
# ---------------------------------------------------------------------------

# Ecran en I2C (OLED SSD1306 ou LCD Module, voir ECRAN plus bas)
BROCHE_SDA = 21
BROCHE_SCL = 22

# Passive Buzzer (PWM : freq = note, duty = volume)
BROCHE_BUZZER = 25

# 3 boutons (Pin.PULL_UP, actifs a LOW) ; montage actuel : boutons a 4 pattes
# branches en diagonale (hors liste, la liste prevoit des push button 2 pin)
BROCHE_BOUTON_PREC = 32
BROCHE_BOUTON_LECTURE = 33
BROCHE_BOUTON_SUIV = 13

# Capteurs analogiques sur l'ADC1 (entrees seulement, pas de pull-up interne)
BROCHE_POT = 34   # Analog Rotation Sensor (volume)
BROCHE_LDR = 35   # Photocell Sensor (luminosite)

# PIR Motion Sensor (sortie d'environ 3,3 V)
BROCHE_PIR = 14

# 2 DEL ; montage actuel : DEL simples + 110 ohms (hors liste, la liste prevoit
# des White LED Module)
BROCHE_DEL_RYTHME = 17   # PWM, broche TX2 (DEL verte)
BROCHE_DEL_ETAT = 16     # sortie numerique (OK sur WROOM, pas sur WROVER)

# ---------------------------------------------------------------------------
# Ecran
# ---------------------------------------------------------------------------

# "OLED" : OLED SSD1306 128x64 du montage actuel (hors liste, a faire approuver)
# "LCD"  : LCD Module 16x2 (HD44780 + PCF8574) de la liste du cours
ECRAN = "OLED"
OLED_ADRESSE = 0x3C       # verifier avec i2c.scan()
LCD_ADRESSE = 0x27        # verifier avec i2c.scan() : parfois 0x3F
LCD_COLONNES = 16         # 2 lignes de 16 caracteres, sur les deux ecrans
LCD_LIGNES = 2
# Le SSD1306 accepte 400 kHz ; le PCF8574 du LCD est prevu pour 100 kHz
I2C_FREQ = 400000 if ECRAN == "OLED" else 100000
LCD_RAFRAICHISSEMENT_MS = 200

# ---------------------------------------------------------------------------
# Son et DEL (PWM)
# ---------------------------------------------------------------------------

DUTY_MAX = 65535          # duty_u16() maximal
VOLUME_MAX = 0.50         # rapport cyclique maximal du buzzer (50 %)
VOLUME_GAMMA = 2.0        # courbe de correction : duty = max * pot ** gamma
VOLUME_NUIT = 0.30        # en mode NUIT, volume plafonne a 30 %
DEL_FREQ_PWM = 1000       # frequence PWM de la DEL rythme (Hz)
DEL_FACTEUR_NUIT = 0.20   # DEL rythme tamisee en mode NUIT

# ---------------------------------------------------------------------------
# Capteurs
# ---------------------------------------------------------------------------

ADC_NB_LECTURES = 8       # moyenne de plusieurs lectures ADC
CAPTEURS_PERIODE_MS = 50  # lecture du potentiometre et de la photoresistance
POT_HYSTERESE = 0.02      # le volume ne change que si le pot bouge de 2 %

# Photoresistance : seuils sur une echelle de luminosite de 0 (noir) a 65535.
# Valeurs provisoires, a calibrer avec tests/test_capteurs.py.
LDR_SOMBRE_VALEUR_BASSE = True   # False si la lecture monte quand il fait noir
LDR_SEUIL_BAS = 15000     # sous ce seuil : mode NUIT
LDR_SEUIL_HAUT = 22000    # au-dessus : retour au mode normal (hysteresis)

PIR_CHAUFFE_MS = 60000    # stabilisation du PIR au demarrage (~60 s)

# ---------------------------------------------------------------------------
# Delais (ticks_ms / ticks_diff, jamais de sleep dans la boucle principale)
# ---------------------------------------------------------------------------

ANTI_REBOND_MS = 50
VEILLE_DELAI_MS = 60000         # sans presence -> VEILLE
CLIGNOTEMENT_MS = 500           # demi-periode : clignotement a 1 Hz
ERREUR_NOUVEL_ESSAI_MS = 3000   # ERREUR -> DEMARRAGE

# ---------------------------------------------------------------------------
# Melodies
# ---------------------------------------------------------------------------

DOSSIER_MELODIES = "melodies"   # fichiers .txt RTTTL dans la flash
ARTICULATION_POURCENT = 10      # fin de chaque note muette, pour separer les notes
RETARD_MAX_MS = 100             # au-dela, le lecteur se recale au lieu de rattraper
