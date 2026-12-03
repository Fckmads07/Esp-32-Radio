# test_capteurs.py - Livrable 2 : test du potentiometre, de la
# photoresistance et du PIR, chacun seul
#
#   mpremote connect auto fs cp -r src/. :
#   mpremote connect auto run tests/test_capteurs.py
#
# Affiche une ligne toutes les 500 ms pendant 2 min (Ctrl-C pour arreter) :
#   - Analog Rotation Sensor : tourner de bout en bout, le volume doit aller
#     de 0 a 100 % sans sauter ;
#   - Photocell Sensor : cacher puis eclairer le capteur. Noter les valeurs
#     min/max du bilan pour regler LDR_SOMBRE_VALEUR_BASSE, LDR_SEUIL_BAS et
#     LDR_SEUIL_HAUT dans config.py. NUIT ne doit pas clignoter au seuil ;
#   - PIR Motion Sensor : ignorer les 60 premieres secondes (chauffe), puis
#     bouger devant et rester immobile pour voir la sortie retomber.
#
# Alimentation : potentiometre et photoresistance en 3,3 V (jamais 5 V),
# PIR en 5 V (VIN), sortie du PIR verifiee au multimetre (environ 3,3 V).

from machine import Pin, ADC
import time
import config

DUREE_TEST_MS = 120000
AFFICHAGE_MS = 500


def creer_adc(broche):
    adc = ADC(Pin(broche))
    adc.atten(ADC.ATTN_11DB)   # pleine echelle d'environ 0 a 3,3 V
    return adc


def lire_moyenne(adc):
    total = 0
    for _ in range(config.ADC_NB_LECTURES):
        total += adc.read_u16()
    return total // config.ADC_NB_LECTURES


def luminosite(valeur_ldr):
    # Echelle commune : 0 = noir, 65535 = tres eclaire
    if config.LDR_SOMBRE_VALEUR_BASSE:
        return valeur_ldr
    return config.DUTY_MAX - valeur_ldr


def principal():
    if config.LDR_SEUIL_BAS >= config.LDR_SEUIL_HAUT:
        print("ECHEC : LDR_SEUIL_BAS doit etre plus petit que LDR_SEUIL_HAUT")
        return

    pot = creer_adc(config.BROCHE_POT)
    ldr = creer_adc(config.BROCHE_LDR)
    pir = Pin(config.BROCHE_PIR, Pin.IN)

    nuit = False
    changements_nuit = 0
    pot_min, pot_max = 65535, 0
    ldr_min, ldr_max = 65535, 0
    detections_pir = 0
    pir_avant = 0
    derniere_presence = None

    debut = time.ticks_ms()
    prochain = debut
    print("   t |   pot  vol |   LDR   lum mode   | PIR")
    while time.ticks_diff(time.ticks_ms(), debut) < DUREE_TEST_MS:
        maintenant = time.ticks_ms()

        # Le PIR est lu a chaque tour pour ne manquer aucun front montant
        pir_val = pir.value()
        if pir_val and not pir_avant:
            detections_pir += 1
            derniere_presence = maintenant
        pir_avant = pir_val

        if time.ticks_diff(maintenant, prochain) < 0:
            continue
        prochain = time.ticks_add(prochain, AFFICHAGE_MS)

        v_pot = lire_moyenne(pot)
        v_ldr = lire_moyenne(ldr)
        pot_min, pot_max = min(pot_min, v_pot), max(pot_max, v_pot)
        ldr_min, ldr_max = min(ldr_min, v_ldr), max(ldr_max, v_ldr)

        # Hysteresis : deux seuils differents pour entrer et sortir de NUIT
        lum = luminosite(v_ldr)
        if not nuit and lum < config.LDR_SEUIL_BAS:
            nuit = True
            changements_nuit += 1
        elif nuit and lum > config.LDR_SEUIL_HAUT:
            nuit = False
            changements_nuit += 1

        ecoule = time.ticks_diff(maintenant, debut)
        if ecoule < config.PIR_CHAUFFE_MS:
            etat_pir = "chauffe ({} s)".format(
                (config.PIR_CHAUFFE_MS - ecoule) // 1000)
        elif derniere_presence is None:
            etat_pir = "{} (aucune presence)".format(pir_val)
        else:
            etat_pir = "{} (presence il y a {} s)".format(
                pir_val, time.ticks_diff(maintenant, derniere_presence) // 1000)

        print("{:4d} | {:5d} {:3d}% | {:5d} {:5d} {:6s} | {}".format(
            ecoule // 1000, v_pot, v_pot * 100 // 65535, v_ldr, lum,
            "NUIT" if nuit else "normal", etat_pir))

    print("Bilan :")
    print("  potentiometre : min {}, max {} (attendu : pres de 0 et de 65535)"
          .format(pot_min, pot_max))
    print("  photoresistance : min {}, max {}".format(ldr_min, ldr_max))
    print("  changements NUIT/normal : {}".format(changements_nuit))
    print("  fronts montants du PIR : {}".format(detections_pir))


principal()
