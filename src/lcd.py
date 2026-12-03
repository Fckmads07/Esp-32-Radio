# lcd.py - pilote du LCD Module 16x2 (HD44780 + PCF8574) en I2C
#
# Brochage habituel du PCF8574 : P0 = RS, P1 = RW, P2 = E, P3 = retroeclairage,
# P4 a P7 = D4 a D7 (mode 4 bits).
#
# Le LCD n'affiche pas les accents : ecrire les textes sans accents, ou passer
# par caractere_perso(). Les caracteres hors ASCII sont remplaces par '?'.
#
# effacer() bloque environ 2 ms : dans la boucle principale, reecrire plutot
# les lignes avec ecrire_ligne(), qui complete avec des espaces.

from time import sleep_ms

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
