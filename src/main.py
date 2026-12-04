# main.py - RadioSense : boucle principale et machine a etats
#
# Se lance seul a la mise sous tension (aucun ordinateur requis).
# Etats : DEMARRAGE, LECTURE, PAUSE, VEILLE, ERREUR, plus le modificateur
# NUIT (photoresistance, actif en LECTURE et PAUSE).
#
#   DEMARRAGE -> PAUSE          ecran present et au moins une melodie valide
#   DEMARRAGE -> ERREUR         sinon
#   PAUSE <-> LECTURE           bouton LECTURE/PAUSE
#   LECTURE                     PREC./SUIV. ou fin de melodie -> autre piste
#   LECTURE/PAUSE -> VEILLE     60 s sans presence
#   VEILLE -> etat d'avant      des qu'une presence est detectee
#   LECTURE -> ERREUR           plus aucune melodie lisible (ou ecran perdu)
#   ERREUR -> DEMARRAGE         toutes les 3 s ou sur un bouton
#
# Boucle non bloquante : aucun sleep, tous les delais avec ticks_ms() et
# ticks_diff(). Seule exception : l'initialisation du LCD (environ 70 ms)
# au DEMARRAGE, imposee par le HD44780 (l'OLED n'en a pas besoin).
#
# L'ecran (OLED ou LCD) se choisit avec config.ECRAN ; voir lcd.py.

from machine import Pin, I2C
import time
import config
from lcd import creer_ecran, adresse_ecran, CAR_LECTURE, CAR_PAUSE, MOTIF_LECTURE, MOTIF_PAUSE
from melodie import Lecteur
from boutons import Bouton
from capteurs import Potentiometre, Photoresistance, Pir

DEMARRAGE = "DEMARRAGE"
LECTURE = "LECTURE"
PAUSE = "PAUSE"
VEILLE = "VEILLE"
ERREUR = "ERREUR"


class Radio:
    def __init__(self):
        maintenant = time.ticks_ms()
        self.i2c = I2C(0, scl=Pin(config.BROCHE_SCL), sda=Pin(config.BROCHE_SDA),
                       freq=config.I2C_FREQ)
        self.lcd = None
        self.lignes_lcd = [None, None]   # dernier texte ecrit sur chaque ligne
        self.lecteur = Lecteur()
        self.bouton_prec = Bouton(config.BROCHE_BOUTON_PREC)
        self.bouton_lecture = Bouton(config.BROCHE_BOUTON_LECTURE)
        self.bouton_suiv = Bouton(config.BROCHE_BOUTON_SUIV)
        self.pot = Potentiometre(config.BROCHE_POT)
        self.ldr = Photoresistance(config.BROCHE_LDR)
        self.pir = Pir(config.BROCHE_PIR)
        self.del_etat = Pin(config.BROCHE_DEL_ETAT, Pin.OUT, value=0)

        self.etat = DEMARRAGE
        self.t_etat = maintenant
        self.etat_avant_veille = PAUSE
        self.nuit = False
        self.t_presence = maintenant
        self.t_capteurs = time.ticks_add(maintenant, -config.CAPTEURS_PERIODE_MS)
        self.t_lcd = maintenant

    # --- LCD ---------------------------------------------------------------

    def initialiser_lcd(self):
        # Refait toute l'initialisation (le LCD a pu etre debranche)
        self.lignes_lcd = [None, None]
        try:
            self.lcd = creer_ecran(self.i2c)
            self.lcd.caractere_perso(CAR_LECTURE, MOTIF_LECTURE)
            self.lcd.caractere_perso(CAR_PAUSE, MOTIF_PAUSE)
            return True
        except OSError:
            self.lcd = None
            return False

    def afficher(self, ligne0, ligne1):
        # N'ecrit que les lignes qui ont change. False si le LCD ne repond plus.
        if self.lcd is None:
            return False
        try:
            for numero, texte in enumerate((ligne0, ligne1)):
                if texte != self.lignes_lcd[numero]:
                    self.lcd.ecrire_ligne(numero, texte)
                    self.lignes_lcd[numero] = texte
            return True
        except OSError:
            self.lcd = None
            return False

    def retroeclairage(self, allume):
        if self.lcd is None:
            return
        try:
            self.lcd.retroeclairage(allume)
        except OSError:
            self.lcd = None

    def ligne_info(self):
        # Ex. "1/4  Vol 80% N >" : piste, volume, NUIT, lecture ou pause
        piste = "{}/{}".format(self.lecteur.numero, self.lecteur.nb_pistes)
        symbole = chr(CAR_LECTURE) if self.etat == LECTURE else chr(CAR_PAUSE)
        return "{:5s}Vol{:3d}%{} {}".format(
            piste, self.lecteur.volume_pourcent, " N" if self.nuit else "  ",
            symbole)

    # --- Machine a etats ---------------------------------------------------

    def changer_etat(self, nouvel_etat, maintenant):
        print("Etat :", self.etat, "->", nouvel_etat)
        self.etat = nouvel_etat
        self.t_etat = maintenant

        if nouvel_etat in (LECTURE, PAUSE):
            self.del_etat.value(0)
            self.retroeclairage(True)
        elif nouvel_etat == VEILLE:
            self.lecteur.pause()
            self.del_etat.value(1)          # le clignotement commence allume
            self.retroeclairage(False)
        elif nouvel_etat == ERREUR:
            self.lecteur.pause()
            self.del_etat.value(1)          # allumee fixe
            self.retroeclairage(True)
            self.afficher("Erreur", "Aucune melodie")   # seulement si le LCD repond
        elif nouvel_etat == DEMARRAGE:
            self.del_etat.value(0)

    def demarrer(self, maintenant):
        lcd_present = self.initialiser_lcd()
        if lcd_present:
            self.afficher("RadioSense", "Chargement...")
        else:
            print("Ecran", config.ECRAN, "absent a l'adresse", hex(adresse_ecran()))
        nombre = self.lecteur.charger()
        print(nombre, "melodie(s) valide(s)")
        if lcd_present and nombre > 0:
            self.changer_etat(PAUSE, maintenant)
        else:
            self.changer_etat(ERREUR, maintenant)

    def mettre_a_jour(self):
        maintenant = time.ticks_ms()

        # Entrees : boutons a chaque tour (anti-rebond), presence, capteurs
        prec = self.bouton_prec.appuye(maintenant)
        lecture = self.bouton_lecture.appuye(maintenant)
        suiv = self.bouton_suiv.appuye(maintenant)
        bouton = prec or lecture or suiv
        presence = self.pir.presence(maintenant)
        if presence or bouton:
            self.t_presence = maintenant

        if time.ticks_diff(maintenant, self.t_capteurs) >= config.CAPTEURS_PERIODE_MS:
            self.t_capteurs = maintenant
            self.nuit = self.ldr.lire_nuit()
            self.lecteur.regler_volume(self.pot.lire(), self.nuit)

        etat = self.etat
        if etat == DEMARRAGE:
            self.demarrer(maintenant)

        elif etat == ERREUR:
            if bouton or time.ticks_diff(maintenant, self.t_etat) >= config.ERREUR_NOUVEL_ESSAI_MS:
                self.changer_etat(DEMARRAGE, maintenant)

        elif etat == VEILLE:
            demi_periodes = time.ticks_diff(maintenant, self.t_etat) // config.CLIGNOTEMENT_MS
            self.del_etat.value(demi_periodes % 2 == 0)
            if presence or bouton:
                self.lignes_lcd = [None, None]    # tout reecrire au reveil
                if self.etat_avant_veille == LECTURE:
                    if self.lecteur.reprendre():
                        self.changer_etat(LECTURE, maintenant)
                    else:
                        self.changer_etat(ERREUR, maintenant)
                else:
                    self.changer_etat(PAUSE, maintenant)

        else:   # LECTURE ou PAUSE
            if time.ticks_diff(maintenant, self.t_presence) >= config.VEILLE_DELAI_MS:
                self.etat_avant_veille = etat
                self.changer_etat(VEILLE, maintenant)
                return

            ok = True
            if etat == PAUSE:
                if lecture:
                    ok = self.lecteur.reprendre()
                    if ok:
                        self.changer_etat(LECTURE, maintenant)
            else:
                if lecture:
                    self.lecteur.pause()
                    self.changer_etat(PAUSE, maintenant)
                else:
                    if prec:
                        ok = self.lecteur.precedente()
                    elif suiv:
                        ok = self.lecteur.suivante()
                    if ok and self.lecteur.mettre_a_jour(maintenant):
                        # Fin de la melodie : piste suivante, on reste en LECTURE
                        self.lecteur.suivante()
                        ok = self.lecteur.jouer()
            if not ok:
                self.changer_etat(ERREUR, maintenant)
                return

            if time.ticks_diff(maintenant, self.t_lcd) >= config.LCD_RAFRAICHISSEMENT_MS:
                self.t_lcd = maintenant
                if not self.afficher(self.lecteur.titre, self.ligne_info()):
                    print("Ecran perdu")
                    self.changer_etat(ERREUR, maintenant)

    def eteindre(self):
        self.lecteur.eteindre()
        self.del_etat.value(0)


def principal():
    radio = Radio()
    try:
        while True:
            radio.mettre_a_jour()
    finally:
        # Ctrl-C ou erreur imprevue : ne jamais laisser le buzzer allume
        radio.eteindre()


principal()
