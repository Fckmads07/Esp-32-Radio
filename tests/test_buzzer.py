# test_buzzer.py - Livrable 2 : test du Passive Buzzer seul
#
#   mpremote connect auto fs cp -r src/. :
#   mpremote connect auto run tests/test_buzzer.py
#
# A verifier :
#   1. la gamme do-re-mi... : chaque note differente et juste ;
#   2. "Au clair de la lune" (domaine public) au bon rythme ;
#   3. le volume qui monte en 5 paliers (courbe de correction) ;
#   4. la plage de frequences ou le buzzer sonne bien (note les limites).
#
# Les notes s'enchainent avec ticks_ms() / ticks_diff(), sans sleep,
# comme dans le futur lecteur de melodies.
# Ctrl-C arrete le test et coupe le son.

from machine import Pin, PWM
import time
import config

DO5, RE5, MI5, FA5, SOL5, LA5, SI5, DO6 = 523, 587, 659, 698, 784, 880, 988, 1047
NOIRE = 500   # ms a 120 bpm

GAMME = [(f, 300) for f in (DO5, RE5, MI5, FA5, SOL5, LA5, SI5, DO6)]

AU_CLAIR = [
    (DO5, NOIRE), (DO5, NOIRE), (DO5, NOIRE), (RE5, NOIRE),
    (MI5, 2 * NOIRE), (RE5, 2 * NOIRE),
    (DO5, NOIRE), (MI5, NOIRE), (RE5, NOIRE), (RE5, NOIRE),
    (DO5, 4 * NOIRE),
]


def duty_volume(fraction):
    # fraction du potentiometre (0 a 1) -> duty_u16, max 50 %, avec courbe
    fraction = min(max(fraction, 0.0), 1.0)
    return int(config.DUTY_MAX * config.VOLUME_MAX
               * fraction ** config.VOLUME_GAMMA)


def jouer(buzzer, sequence, duty):
    # Lecteur non bloquant : on ne change de note que lorsque la courante
    # est finie. Une note = (frequence_hz, duree_ms), frequence 0 = silence.
    # Les 10 % de fin de chaque note sont muets pour separer les notes.
    index = -1
    fin_note = time.ticks_ms()
    debut_silence = fin_note
    en_silence = True
    while True:
        maintenant = time.ticks_ms()
        if not en_silence and time.ticks_diff(maintenant, debut_silence) >= 0:
            buzzer.duty_u16(0)
            en_silence = True
        if time.ticks_diff(maintenant, fin_note) >= 0:
            index += 1
            if index >= len(sequence):
                break
            frequence, duree = sequence[index]
            if frequence == 0:
                buzzer.duty_u16(0)
            else:
                buzzer.freq(frequence)
                buzzer.duty_u16(duty)
                en_silence = False
            debut_silence = time.ticks_add(fin_note, duree * 9 // 10)
            fin_note = time.ticks_add(fin_note, duree)
        # Ici, la boucle principale pourrait lire les boutons, le LCD, etc.
    buzzer.duty_u16(0)


def principal():
    buzzer = PWM(Pin(config.BROCHE_BUZZER))
    buzzer.freq(1000)
    buzzer.duty_u16(0)
    volume_test = duty_volume(0.8)
    try:
        print("1. Gamme")
        jouer(buzzer, GAMME, volume_test)
        jouer(buzzer, [(0, 800)], 0)

        print("2. Au clair de la lune")
        jouer(buzzer, AU_CLAIR, volume_test)
        jouer(buzzer, [(0, 800)], 0)

        print("3. Volume en 5 paliers (LA 440 Hz)")
        for fraction in (0.2, 0.4, 0.6, 0.8, 1.0):
            duty = duty_volume(fraction)
            print("   pot {:3d} %  ->  duty {:5d} ({:.1f} %)".format(
                int(fraction * 100), duty, duty * 100 / config.DUTY_MAX))
            jouer(buzzer, [(440, 700), (0, 300)], duty)

        print("4. Plage de frequences")
        for frequence in (150, 250, 400, 600, 1000, 1500, 2000, 2700, 3500, 4500):
            print("   {} Hz".format(frequence))
            jouer(buzzer, [(frequence, 500), (0, 250)], volume_test)
    finally:
        buzzer.duty_u16(0)
        buzzer.deinit()
    print("Test buzzer termine.")


principal()
