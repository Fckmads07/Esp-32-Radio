# test_pir.py - Livrable 2 : test du PIR Motion Sensor seul
#
#   mpremote connect auto fs cp -r src/. :
#   mpremote connect auto run tests/test_pir.py
#
# Duree : 2 min (Ctrl-C pour arreter).
#   0 a 60 s   : chauffe du PIR (sortie pas fiable), ne rien faire ;
#   60 a 90 s  : bouger la main devant le capteur -> la sortie passe a 1 ;
#   90 a 120 s : sortir du champ et rester immobile -> la sortie retombe a 0
#                apres le temps de maintien (potentiometre "Time" du module).
#
# Le test affiche chaque changement de la sortie avec l'heure, et la duree
# de chaque detection (temps de maintien du module).
# Diagnostic : si GPIO BROCHE_PIR ne bouge jamais, le bilan liste les autres
# broches qui ont change, pour retrouver un fil mal branche.
#
# Cablage : VCC du PIR en 5 V (VIN), GND, sortie (OUT) sur GPIO 14.
# La sortie du PIR est d'environ 3,3 V : OK pour l'ESP32.

from machine import Pin
import time
import config

DUREE_TEST_MS = 120000
AFFICHAGE_MS = 5000

# Broches surveillees pour le diagnostic (entrees seulement, sans danger).
# Pull-down pour qu'une broche libre reste a 0 ; 34 a 39 n'en ont pas.
AUTRES = (4, 13, 16, 17, 18, 19, 23, 26, 27, 32)


def principal():
    pir = Pin(config.BROCHE_PIR, Pin.IN, Pin.PULL_DOWN)
    autres = {b: Pin(b, Pin.IN, Pin.PULL_DOWN) for b in AUTRES
              if b != config.BROCHE_PIR}
    avant_autres = {b: p.value() for b, p in autres.items()}
    changements_autres = {b: 0 for b in autres}

    debut = time.ticks_ms()
    prochain_affichage = time.ticks_add(debut, AFFICHAGE_MS)
    avant = pir.value()
    t_montee = None
    detections = 0
    detections_chauffe = 0
    maintiens = []

    print("PIR sur GPIO {} - sortie au depart : {}".format(
        config.BROCHE_PIR, avant))
    print("Chauffe {} s : ne rien faire".format(config.PIR_CHAUFFE_MS // 1000))
    chauffe_annoncee = False
    try:
        while time.ticks_diff(time.ticks_ms(), debut) < DUREE_TEST_MS:
            maintenant = time.ticks_ms()
            ecoule = time.ticks_diff(maintenant, debut)
            en_chauffe = ecoule < config.PIR_CHAUFFE_MS

            if not en_chauffe and not chauffe_annoncee:
                chauffe_annoncee = True
                print("{:5.1f} s | fin de la chauffe : bouge la main devant"
                      .format(ecoule / 1000))

            valeur = pir.value()
            if valeur != avant:
                avant = valeur
                if valeur:
                    t_montee = maintenant
                    if en_chauffe:
                        detections_chauffe += 1
                    else:
                        detections += 1
                    print("{:5.1f} s | PRESENCE (sortie 1){}".format(
                        ecoule / 1000, "  [chauffe]" if en_chauffe else ""))
                else:
                    duree = (time.ticks_diff(maintenant, t_montee)
                             if t_montee is not None else 0)
                    if not en_chauffe and t_montee is not None:
                        maintiens.append(duree)
                    print("{:5.1f} s | plus rien (sortie 0) apres {:.1f} s"
                          .format(ecoule / 1000, duree / 1000))

            for b, p in autres.items():
                v = p.value()
                if v != avant_autres[b]:
                    avant_autres[b] = v
                    changements_autres[b] += 1

            if time.ticks_diff(maintenant, prochain_affichage) >= 0:
                prochain_affichage = time.ticks_add(
                    prochain_affichage, AFFICHAGE_MS)
                print("{:5.1f} s | sortie = {}".format(ecoule / 1000, valeur))
    except KeyboardInterrupt:
        print("Arrete.")

    print("Bilan :")
    print("  detections pendant la chauffe : {}".format(detections_chauffe))
    print("  detections apres la chauffe  : {}".format(detections))
    if maintiens:
        print("  temps de maintien : min {:.1f} s, max {:.1f} s".format(
            min(maintiens) / 1000, max(maintiens) / 1000))
    print("  sortie a la fin : {}".format(pir.value()))
    bougees = [b for b, n in changements_autres.items() if n]
    if detections == 0 and detections_chauffe == 0:
        print("  ECHEC : GPIO {} n'a jamais change.".format(config.BROCHE_PIR))
        if bougees:
            print("  Autres broches qui ont change : {}".format(
                ", ".join("GPIO {} ({}x)".format(b, changements_autres[b])
                          for b in bougees)))
        else:
            print("  Aucune autre broche n'a change : verifier VCC 5 V et GND.")


principal()
