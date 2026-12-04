# test_buzzer_lumiere.py - test combine : Passive Buzzer + Photocell Sensor
#
#   mpremote connect auto fs cp -r src/. :
#   mpremote connect auto run tests/test_buzzer_lumiere.py
#
# Le buzzer joue en boucle un petit motif (do-mi-sol-do) pendant 90 s.
# La photoresistance est lue toutes les CAPTEURS_PERIODE_MS avec la vraie
# classe capteurs.Photoresistance (moyenne + hysteresis) :
#   - piece eclairee  -> mode normal, volume du test (80 %) ;
#   - capteur cache   -> mode NUIT, volume plafonne a VOLUME_NUIT (30 %),
#                        le son doit baisser nettement.
#
# A verifier :
#   1. le son baisse quand on cache le capteur avec la main, et remonte
#      quand on l'eclaire (lampe de telephone) ;
#   2. pas de va-et-vient NUIT/normal quand la lumiere est pres du seuil ;
#   3. la musique ne saute pas pendant les lectures du capteur (non bloquant).
# Noter les valeurs min/max du bilan pour ajuster les seuils dans config.py.
#
# Cablage : buzzer sur GPIO 25 (+ GND), photoresistance en 3,3 V (jamais 5 V),
# sortie analogique sur GPIO 35.
# Ctrl-C arrete le test et coupe le son.

from machine import Pin, PWM
import time
import config
from capteurs import Photoresistance

DUREE_TEST_MS = 90000
AFFICHAGE_MS = 500
VOLUME_TEST = 0.8          # position simulee du potentiometre

DO5, MI5, SOL5, DO6 = 523, 659, 784, 1047
MOTIF = [(DO5, 250), (MI5, 250), (SOL5, 250), (DO6, 250), (0, 500)]


def duty_volume(fraction, nuit):
    # Meme calcul que melodie.py : plafond NUIT, puis courbe de correction
    if nuit:
        fraction = min(fraction, config.VOLUME_NUIT)
    fraction = min(max(fraction, 0.0), 1.0)
    return int(config.DUTY_MAX * config.VOLUME_MAX
               * fraction ** config.VOLUME_GAMMA)


def principal():
    if config.LDR_SEUIL_BAS >= config.LDR_SEUIL_HAUT:
        print("ECHEC : LDR_SEUIL_BAS doit etre plus petit que LDR_SEUIL_HAUT")
        return

    buzzer = PWM(Pin(config.BROCHE_BUZZER))
    buzzer.freq(1000)
    buzzer.duty_u16(0)
    ldr = Photoresistance(config.BROCHE_LDR)

    nuit = ldr.lire_nuit()
    duty = duty_volume(VOLUME_TEST, nuit)
    lum_min, lum_max = ldr.luminosite, ldr.luminosite
    changements = 0
    retard_max = 0             # pire retard d'une note (doit rester petit)

    index = -1
    debut = time.ticks_ms()
    fin_note = debut
    debut_silence = debut
    prochaine_lecture = debut
    prochain_affichage = debut
    frequence = 0

    print("Seuils : NUIT sous {}, normal au-dessus de {}".format(
        config.LDR_SEUIL_BAS, config.LDR_SEUIL_HAUT))
    print("   t | lumino. | mode   | duty")
    try:
        while time.ticks_diff(time.ticks_ms(), debut) < DUREE_TEST_MS:
            maintenant = time.ticks_ms()

            # --- Lecteur de notes non bloquant ---------------------------
            if time.ticks_diff(maintenant, debut_silence) >= 0:
                buzzer.duty_u16(0)          # articulation entre les notes
            if time.ticks_diff(maintenant, fin_note) >= 0:
                retard_max = max(retard_max,
                                 time.ticks_diff(maintenant, fin_note))
                index = (index + 1) % len(MOTIF)
                frequence, duree = MOTIF[index]
                if frequence:
                    buzzer.freq(frequence)
                    buzzer.duty_u16(duty)
                else:
                    buzzer.duty_u16(0)
                debut_silence = time.ticks_add(
                    fin_note, duree * (100 - config.ARTICULATION_POURCENT) // 100)
                fin_note = time.ticks_add(fin_note, duree)

            # --- Photoresistance -----------------------------------------
            if time.ticks_diff(maintenant, prochaine_lecture) >= 0:
                prochaine_lecture = time.ticks_add(
                    prochaine_lecture, config.CAPTEURS_PERIODE_MS)
                nouveau = ldr.lire_nuit()
                lum_min = min(lum_min, ldr.luminosite)
                lum_max = max(lum_max, ldr.luminosite)
                if nouveau != nuit:
                    nuit = nouveau
                    changements += 1
                    duty = duty_volume(VOLUME_TEST, nuit)
                    if frequence and time.ticks_diff(maintenant, debut_silence) < 0:
                        buzzer.duty_u16(duty)   # applique tout de suite
                    print("  -> {} (luminosite {})".format(
                        "NUIT" if nuit else "normal", ldr.luminosite))

            # --- Affichage -----------------------------------------------
            if time.ticks_diff(maintenant, prochain_affichage) >= 0:
                prochain_affichage = time.ticks_add(
                    prochain_affichage, AFFICHAGE_MS)
                print("{:4d} | {:7d} | {:6s} | {:5d} ({:.1f} %)".format(
                    time.ticks_diff(maintenant, debut) // 1000,
                    ldr.luminosite, "NUIT" if nuit else "normal",
                    duty, duty * 100 / config.DUTY_MAX))
    finally:
        buzzer.duty_u16(0)
        buzzer.deinit()

    print("Bilan :")
    print("  luminosite : min {}, max {}".format(lum_min, lum_max))
    print("  changements NUIT/normal : {}".format(changements))
    print("  retard max d'une note : {} ms (doit rester sous ~20 ms)".format(
        retard_max))
    print("Test buzzer + lumiere termine.")


principal()
