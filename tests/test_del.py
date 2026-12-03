# test_del.py - Livrable 2 : test des deux White LED Module seuls
#
#   mpremote connect auto fs cp -r src/. :
#   mpremote connect auto run tests/test_del.py
#
# A verifier :
#   1. DEL d'etat (GPIO 16) : allumee fixe 2 s (etat ERREUR) ;
#   2. DEL d'etat : clignote a 1 Hz pendant 5 s (etat VEILLE) ;
#   3. DEL rythme (GPIO 17, PWM) : monte puis descend en douceur ;
#   4. DEL rythme : pleine puissance, puis tamisee (mode NUIT).
#
# Delais avec ticks_ms() / ticks_diff(). Ctrl-C arrete le test.

from machine import Pin, PWM
import time
import config


def attendre_sans_sleep(duree_ms, action=None):
    # Boucle non bloquante : appelle action(ecoule_ms) a chaque tour
    debut = time.ticks_ms()
    while True:
        ecoule = time.ticks_diff(time.ticks_ms(), debut)
        if ecoule >= duree_ms:
            return
        if action:
            action(ecoule)


def principal():
    del_etat = Pin(config.BROCHE_DEL_ETAT, Pin.OUT, value=0)
    del_rythme = PWM(Pin(config.BROCHE_DEL_RYTHME))
    del_rythme.freq(config.DEL_FREQ_PWM)
    del_rythme.duty_u16(0)
    try:
        print("1. DEL d'etat allumee fixe (ERREUR)")
        del_etat.value(1)
        attendre_sans_sleep(2000)
        del_etat.value(0)
        attendre_sans_sleep(500)

        print("2. DEL d'etat clignote a 1 Hz (VEILLE)")

        def clignoter(ecoule):
            del_etat.value((ecoule // config.CLIGNOTEMENT_MS) % 2 == 0)

        attendre_sans_sleep(5000, clignoter)
        del_etat.value(0)

        print("3. DEL rythme : fondu sur 2 s")

        def fondu(ecoule):
            fraction = ecoule / 1000 if ecoule < 1000 else (2000 - ecoule) / 1000
            del_rythme.duty_u16(int(config.DUTY_MAX * fraction * fraction))

        attendre_sans_sleep(2000, fondu)

        print("4. DEL rythme pleine puis tamisee (NUIT)")
        del_rythme.duty_u16(config.DUTY_MAX)
        attendre_sans_sleep(1500)
        del_rythme.duty_u16(int(config.DUTY_MAX * config.DEL_FACTEUR_NUIT))
        attendre_sans_sleep(1500)
    finally:
        del_etat.value(0)
        del_rythme.duty_u16(0)
        del_rythme.deinit()
    print("Test DEL termine.")


principal()
