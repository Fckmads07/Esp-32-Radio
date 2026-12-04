# test_lcd.py - Livrable 2 : test de l'ecran seul (OLED ou LCD, selon config.ECRAN)
#
# Copier d'abord src/ sur la carte (config.py et lcd.py) :
#   mpremote connect auto fs cp -r src/. :
#   mpremote connect auto run tests/test_lcd.py
#
# A verifier :
#   1. l'adresse I2C trouvee (OLED : 0x3C ; LCD : 0x27, parfois 0x3F) ;
#   2. "RadioSense" / "Test ecran" lisibles (LCD : sinon, tourner le
#      potentiometre de contraste bleu au dos du module) ;
#   3. les symboles lecture et pause ;
#   4. le compteur qui monte sans clignotement de l'ecran ;
#   5. le retroeclairage (OLED : tout l'affichage) qui clignote a 1 Hz.
#
# Rappel : LCD en 5 V -> retirer les resistances de rappel du PCF8574 ou
# ajouter un convertisseur de niveau (jamais 5 V sur SDA/SCL de l'ESP32).

from machine import Pin, I2C
import time
import config
from lcd import creer_ecran, adresse_ecran, CAR_LECTURE, CAR_PAUSE, MOTIF_LECTURE, MOTIF_PAUSE


def principal():
    i2c = I2C(0, scl=Pin(config.BROCHE_SCL), sda=Pin(config.BROCHE_SDA),
              freq=config.I2C_FREQ)
    adresses = i2c.scan()
    print("Adresses I2C trouvees :", [hex(a) for a in adresses])

    if adresse_ecran() not in adresses:
        print("ECHEC : aucun ecran", config.ECRAN, "a l'adresse", hex(adresse_ecran()))
        if 0x3C in adresses:
            print("-> OLED trouve : mettre ECRAN = \"OLED\" dans config.py")
        for autre in (0x27, 0x3F):
            if autre in adresses:
                print("-> LCD trouve : ECRAN = \"LCD\" et LCD_ADRESSE =", hex(autre))
        if not adresses:
            print("-> verifier SDA (21), SCL (22), l'alimentation et GND")
        return

    lcd = creer_ecran(i2c)
    print("1. Texte")
    lcd.ecrire_ligne(0, "RadioSense")
    lcd.ecrire_ligne(1, "Test ecran")
    time.sleep_ms(2000)   # pauses d'observation entre les etapes du test

    print("2. Symboles lecture et pause")
    lcd.caractere_perso(CAR_LECTURE, MOTIF_LECTURE)
    lcd.caractere_perso(CAR_PAUSE, MOTIF_PAUSE)
    lcd.ecrire_ligne(0, "Lecture " + chr(CAR_LECTURE))
    lcd.ecrire_ligne(1, "Pause   " + chr(CAR_PAUSE))
    time.sleep_ms(2000)

    print("3. Rafraichissement non bloquant pendant 5 s")
    debut = time.ticks_ms()
    prochain = debut
    compteur = 0
    pire_ms = 0
    while time.ticks_diff(time.ticks_ms(), debut) < 5000:
        maintenant = time.ticks_ms()
        if time.ticks_diff(maintenant, prochain) >= 0:
            prochain = time.ticks_add(prochain, config.LCD_RAFRAICHISSEMENT_MS)
            t0 = time.ticks_us()
            lcd.ecrire_ligne(0, "Piste 1/3  Vol50")
            lcd.ecrire_ligne(1, "Compteur {}".format(compteur))
            pire_ms = max(pire_ms, time.ticks_diff(time.ticks_us(), t0) / 1000)
            compteur += 1
    print("   ecriture de 2 lignes : {:.1f} ms au pire".format(pire_ms))

    print("4. Retroeclairage a 1 Hz pendant 4 s")
    lcd.ecrire_ligne(0, "Retroeclairage")
    lcd.ecrire_ligne(1, "clignote 1 Hz")
    debut = time.ticks_ms()
    prochain = debut
    allume = True
    while time.ticks_diff(time.ticks_ms(), debut) < 4000:
        maintenant = time.ticks_ms()
        if time.ticks_diff(maintenant, prochain) >= 0:
            prochain = time.ticks_add(prochain, config.CLIGNOTEMENT_MS)
            allume = not allume
            lcd.retroeclairage(allume)
    lcd.retroeclairage(True)

    lcd.ecrire_ligne(0, "Test ecran")
    lcd.ecrire_ligne(1, "termine")
    print("Test ecran termine : verifier les etapes 1 a 5 a l'oeil.")


principal()
