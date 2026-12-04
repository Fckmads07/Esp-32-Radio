# lcd.py - pilotes d'ecran de RadioSense, en I2C
#
# Deux ecrans, avec la meme interface (ecrire_ligne, caractere_perso,
# retroeclairage, effacer) ; config.ECRAN choisit lequel creer_ecran() renvoie :
#   - Lcd  : LCD Module 16x2 (HD44780 + PCF8574), celui de la liste du cours ;
#   - Oled : OLED SSD1306 128x64, celui du montage actuel (hors liste).
#
# Brochage habituel du PCF8574 : P0 = RS, P1 = RW, P2 = E, P3 = retroeclairage,
# P4 a P7 = D4 a D7 (mode 4 bits).
#
# Aucun des deux n'affiche les accents : ecrire les textes sans accents, ou
# passer par caractere_perso(). Les caracteres hors ASCII sont remplaces par '?'.
#
# effacer() bloque environ 2 ms : dans la boucle principale, reecrire plutot
# les lignes avec ecrire_ligne(), qui complete avec des espaces.

from time import sleep_ms
from array import array
import framebuf
import config

_RS = 0x01
_EN = 0x04
_RETRO = 0x08

# Caracteres personnalises (codes 0 a 7 de la CGRAM)
CAR_LECTURE = 0
CAR_PAUSE = 1
MOTIF_LECTURE = (0b10000, 0b11000, 0b11100, 0b11110,
                 0b11100, 0b11000, 0b10000, 0b00000)
MOTIF_PAUSE = (0b11011, 0b11011, 0b11011, 0b11011,
               0b11011, 0b11011, 0b11011, 0b00000)

_DEBUT_LIGNE = (0x00, 0x40, 0x14, 0x54)


class Lcd:
    def __init__(self, i2c, adresse, colonnes=16, lignes=2):
        # Leve OSError si le LCD ne repond pas (utile pour l'etat ERREUR)
        self.i2c = i2c
        self.adresse = adresse
        self.colonnes = colonnes
        self.lignes = lignes
        self.retro = _RETRO
        self._initialiser()

    # --- Bas niveau --------------------------------------------------------

    def _ajouter_octet(self, tampon, valeur, rs):
        # Un octet = deux quartets, chacun valide par une impulsion sur E
        for quartet in (valeur & 0xF0, (valeur << 4) & 0xF0):
            octet = quartet | rs | self.retro
            tampon.append(octet | _EN)
            tampon.append(octet)

    def _envoyer(self, valeur, rs):
        tampon = bytearray()
        self._ajouter_octet(tampon, valeur, rs)
        self.i2c.writeto(self.adresse, tampon)

    def commande(self, cmd):
        self._envoyer(cmd, 0)
        if cmd <= 0x03:      # effacer / retour au debut : plus de 1,5 ms
            sleep_ms(2)

    def _initialiser(self):
        # Sequence d'initialisation du HD44780 en mode 4 bits (une seule fois
        # au demarrage, d'ou les sleep_ms)
        sleep_ms(50)
        for _ in range(3):
            octet = 0x30 | self.retro
            self.i2c.writeto(self.adresse, bytes([octet | _EN, octet]))
            sleep_ms(5)
        octet = 0x20 | self.retro
        self.i2c.writeto(self.adresse, bytes([octet | _EN, octet]))
        sleep_ms(1)
        self.commande(0x28)  # 4 bits, 2 lignes, police 5x8
        self.commande(0x08)  # affichage eteint
        self.commande(0x01)  # effacer
        self.commande(0x06)  # le curseur avance vers la droite
        self.commande(0x0C)  # affichage allume, sans curseur

    # --- Fonctions utiles --------------------------------------------------

    def effacer(self):
        self.commande(0x01)

    def position(self, colonne, ligne):
        self.commande(0x80 | (_DEBUT_LIGNE[ligne] + colonne))

    def ecrire(self, texte):
        tampon = bytearray()
        for c in texte:
            code = ord(c)
            if 7 < code < 32 or code > 126:
                code = 0x3F  # '?'
            self._ajouter_octet(tampon, code, _RS)
        if tampon:
            self.i2c.writeto(self.adresse, tampon)

    def ecrire_ligne(self, ligne, texte):
        # Ecrit toute la ligne (completee par des espaces), sans effacer()
        texte = texte[:self.colonnes]
        self.position(0, ligne)
        self.ecrire(texte + " " * (self.colonnes - len(texte)))

    def caractere_perso(self, numero, motif):
        # numero : 0 a 7 ; motif : 8 lignes de 5 bits
        self.commande(0x40 | ((numero & 0x07) << 3))
        tampon = bytearray()
        for ligne in motif:
            self._ajouter_octet(tampon, ligne, _RS)
        self.i2c.writeto(self.adresse, tampon)
        self.commande(0x80)  # retour en memoire d'affichage

    def retroeclairage(self, allume):
        self.retro = _RETRO if allume else 0
        self.i2c.writeto(self.adresse, bytes([self.retro]))


# ---------------------------------------------------------------------------
# OLED SSD1306 128x64 (montage actuel, hors liste)
# ---------------------------------------------------------------------------
#
# Meme interface que Lcd : 2 lignes de 16 caracteres au plus, mais en gros
# pour etre lisibles de loin.
#   - ligne 0 (titre) : pages 0 a 3 (32 pixels de haut). Police 8x8 doublee
#     (16x16, 8 caracteres par rangee) sur 1 ou 2 rangees ; si le texte ne se
#     coupe pas bien en deux rangees de 8, police haute (8x16, 16 caracteres).
#   - un trait de separation en page 4 ;
#   - ligne 1 (infos) : pages 5 et 6, police haute (8x16, 16 caracteres).
#
# L'ecran garde son image tout seul : ecrire_ligne() ne renvoie que les pages
# de la ligne (256 ou 512 octets, quelques ms a 400 kHz), jamais tout l'ecran.
# Les caracteres sont agrandis colonne par colonne avec une table, sans boucle
# pixel par pixel, pour ne pas retarder les notes du buzzer.

_OLED_LARGEUR = 128
_OLED_PAGES = 8
_OLED_INIT = (
    0xAE,         # affichage eteint pendant l'initialisation
    0x20, 0x00,   # adressage horizontal
    0x40,         # premiere ligne affichee : 0
    0xA1,         # colonnes de gauche a droite
    0xA8, 0x3F,   # 64 lignes
    0xC8,         # balayage de haut en bas
    0xD3, 0x00,   # pas de decalage vertical
    0xDA, 0x12,   # cablage des lignes pour 128x64
    0xD5, 0x80,   # horloge interne
    0xD9, 0xF1,   # precharge (pompe de charge interne)
    0xDB, 0x30,   # tension VCOMH
    0x81, 0xFF,   # contraste maximal
    0xA4,         # afficher le contenu de la memoire
    0xA6,         # pixels allumes = blanc (pas d'inversion)
    0x8D, 0x14,   # pompe de charge interne en marche
    0xAF,         # affichage allume
)


def _table_double():
    # octet de 8 bits -> 16 bits ou chaque bit est double (agrandissement x2
    # en hauteur d'une colonne de caractere)
    table = array("H", bytes(512))
    for octet in range(256):
        valeur = 0
        for bit in range(8):
            if octet >> bit & 1:
                valeur |= 3 << (2 * bit)
        table[octet] = valeur
    return table


class Oled:
    def __init__(self, i2c, adresse, colonnes=16, lignes=2):
        # Leve OSError si l'ecran ne repond pas (utile pour l'etat ERREUR)
        self.i2c = i2c
        self.adresse = adresse
        self.colonnes = colonnes
        self.lignes = lignes
        self.tampon = bytearray(_OLED_LARGEUR * _OLED_PAGES)  # format natif du SSD1306
        self._glyphe = bytearray(8)   # un caractere 8x8, une colonne par octet
        self._fb_glyphe = framebuf.FrameBuffer(self._glyphe, 8, 8, framebuf.MONO_VLSB)
        self._perso = {}              # caracteres 0 a 7 -> 8 colonnes
        self._double = _table_double()
        self._commandes(_OLED_INIT)
        self.effacer()

    # --- Bas niveau --------------------------------------------------------

    def _commandes(self, cmds):
        # Octet de controle 0x00 : la suite est une serie de commandes
        self.i2c.writeto(self.adresse, bytes((0x00,) + tuple(cmds)))

    def _envoyer_pages(self, premiere, derniere):
        self._commandes((0x21, 0, _OLED_LARGEUR - 1, 0x22, premiere, derniere))
        debut = premiere * _OLED_LARGEUR
        fin = (derniere + 1) * _OLED_LARGEUR
        # Octet de controle 0x40 : la suite est l'image
        self.i2c.writevto(self.adresse, (b"\x40", memoryview(self.tampon)[debut:fin]))

    def _colonnes_car(self, c):
        # Les 8 colonnes (un octet chacune, bit 0 en haut) du caractere c
        code = ord(c)
        if code < 8:
            return self._perso.get(code, bytes(8))
        if code < 32 or code > 126:
            c = "?"
        self._fb_glyphe.fill(0)
        self._fb_glyphe.text(c, 0, 0, 1)
        return self._glyphe

    def _vider_pages(self, premiere, derniere):
        for i in range(premiere * _OLED_LARGEUR, (derniere + 1) * _OLED_LARGEUR):
            self.tampon[i] = 0

    def _texte_haut(self, texte, page, x=0):
        # Police 8x16 : largeur normale, hauteur doublee, sur page et page + 1
        haut = page * _OLED_LARGEUR
        bas = haut + _OLED_LARGEUR
        for c in texte:
            if x > _OLED_LARGEUR - 8:
                break
            for colonne in self._colonnes_car(c):
                v = self._double[colonne]
                self.tampon[haut + x] = v & 0xFF
                self.tampon[bas + x] = v >> 8
                x += 1

    def _texte_gros(self, texte, page, x=0):
        # Police 16x16 : chaque colonne doublee en largeur et en hauteur
        haut = page * _OLED_LARGEUR
        bas = haut + _OLED_LARGEUR
        for c in texte:
            if x > _OLED_LARGEUR - 16:
                break
            for colonne in self._colonnes_car(c):
                v = self._double[colonne]
                for dx in (0, 1):
                    self.tampon[haut + x + dx] = v & 0xFF
                    self.tampon[bas + x + dx] = v >> 8
                x += 2

    @staticmethod
    def _couper(texte, largeur=8):
        # Coupe texte en 2 rangees de largeur caracteres au plus, a un espace.
        # None si ce n'est pas possible.
        if len(texte) <= largeur:
            return (texte,)
        coupure = texte.rfind(" ", 0, largeur + 1)
        if coupure <= 0:
            return None
        reste = texte[coupure + 1:]
        if len(reste) > largeur:
            return None
        return (texte[:coupure], reste)

    # --- Interface commune avec Lcd ----------------------------------------

    def effacer(self):
        self._vider_pages(0, _OLED_PAGES - 1)
        for x in range(_OLED_LARGEUR):     # trait de separation (page 4)
            self.tampon[4 * _OLED_LARGEUR + x] = 0x08
        self._envoyer_pages(0, _OLED_PAGES - 1)

    def ecrire_ligne(self, ligne, texte):
        texte = texte[:self.colonnes]
        if ligne == 0:
            self._vider_pages(0, 3)
            rangees = self._couper(texte.strip())
            if rangees is None:
                self._texte_haut(texte, 1)                # 16 caracteres
            elif len(rangees) == 1:
                self._texte_gros(rangees[0], 1)           # 1 rangee, centree en hauteur
            else:
                self._texte_gros(rangees[0], 0)
                self._texte_gros(rangees[1], 2)
            self._envoyer_pages(0, 3)
        else:
            self._vider_pages(5, 6)
            self._texte_haut(texte, 5)
            self._envoyer_pages(5, 6)

    def caractere_perso(self, numero, motif):
        # numero : 0 a 7 ; motif : 8 lignes de 5 bits, comme pour le LCD
        colonnes = bytearray(8)
        for x in range(5):
            octet = 0
            for y, ligne in enumerate(motif):
                if ligne >> (4 - x) & 1:
                    octet |= 1 << y
            colonnes[x + 1] = octet   # 1 colonne vide a gauche, 2 a droite
        self._perso[numero & 0x07] = bytes(colonnes)

    def retroeclairage(self, allume):
        # Pas de retroeclairage sur un OLED : on allume ou eteint l'affichage
        self._commandes((0xAF if allume else 0xAE,))


# ---------------------------------------------------------------------------
# Choix de l'ecran (config.ECRAN)
# ---------------------------------------------------------------------------

def adresse_ecran():
    return config.OLED_ADRESSE if config.ECRAN == "OLED" else config.LCD_ADRESSE


def creer_ecran(i2c):
    # Leve OSError si l'ecran choisi ne repond pas
    if config.ECRAN == "OLED":
        return Oled(i2c, config.OLED_ADRESSE, config.LCD_COLONNES, config.LCD_LIGNES)
    return Lcd(i2c, config.LCD_ADRESSE, config.LCD_COLONNES, config.LCD_LIGNES)
