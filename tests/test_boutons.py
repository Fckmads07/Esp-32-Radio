# test_boutons.py - Livrable 2 : test des 3 push button 2 pin seuls
#
#   mpremote connect auto fs cp -r src/. :
#   mpremote connect auto run tests/test_boutons.py
#
# Pendant 30 s, appuyer plusieurs fois sur chaque bouton. Chaque appui doit
# s'afficher UNE seule fois (anti-rebond logiciel). Le bilan compare les
# transitions brutes vues sur la broche et les appuis retenus.
# Cablage : une patte du bouton sur le GPIO, l'autre sur GND (PULL_UP interne,
# actif a LOW).

from machine import Pin
import time
import config

DUREE_TEST_MS = 30000


class Bouton:
    def __init__(self, nom, broche):
        self.nom = nom
        self.broche = broche
        self.pin = Pin(broche, Pin.IN, Pin.PULL_UP)
        self.etat_stable = self.pin.value()
        self.derniere_lecture = self.etat_stable
        self.t_changement = time.ticks_ms()
        self.appuis = 0
        self.transitions_brutes = 0

    def mettre_a_jour(self, maintenant):
        # Renvoie True une seule fois par appui, apres ANTI_REBOND_MS stables
        lecture = self.pin.value()
        if lecture != self.derniere_lecture:
            self.derniere_lecture = lecture
            self.t_changement = maintenant
            self.transitions_brutes += 1
        elif (lecture != self.etat_stable and
              time.ticks_diff(maintenant, self.t_changement) >= config.ANTI_REBOND_MS):
            self.etat_stable = lecture
            if lecture == 0:
                self.appuis += 1
                return True
        return False


def principal():
    boutons = [
        Bouton("PREC.", config.BROCHE_BOUTON_PREC),
        Bouton("LECTURE/PAUSE", config.BROCHE_BOUTON_LECTURE),
        Bouton("SUIV.", config.BROCHE_BOUTON_SUIV),
    ]
    for b in boutons:
        if b.etat_stable == 0:
            print("ATTENTION :", b.nom, "(GPIO", b.broche, ") lu enfonce au repos"
                  " -> verifier le cablage")

    print("Appuyer sur les boutons pendant", DUREE_TEST_MS // 1000, "s...")
    debut = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), debut) < DUREE_TEST_MS:
        maintenant = time.ticks_ms()
        for b in boutons:
            if b.mettre_a_jour(maintenant):
                print("  {} appuye ({} fois)".format(b.nom, b.appuis))

    print("Bilan :")
    reussi = True
    for b in boutons:
        print("  {:14s} GPIO {:2d} : {} appuis, {} transitions brutes".format(
            b.nom, b.broche, b.appuis, b.transitions_brutes))
        if b.appuis == 0:
            reussi = False
    print("REUSSI" if reussi else "ECHEC : un bouton n'a jamais ete detecte")


principal()
