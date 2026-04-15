# -*- coding: utf-8 -*-
import serial          # permet de communiquer avec le port série (Arduino)
import time            # permet d'ajouter des pauses

arduino = serial.Serial("COM6", 9600, timeout=1)  
# ouvre la communication avec Arduino sur le port COM6 à 9600 bauds

time.sleep(2)  
# attend 2 secondes pour laisser Arduino redémarrer après connexion

while True:
    cmd = input("Entrer 1 (ON) ou 0 (OFF) : ")
    # demande à l'utilisateur d'entrer une commande

    if cmd == "1":
        arduino.write(b"1")  
        # envoie le caractère '1' à Arduino (allumer LED)

    elif cmd == "0":
        arduino.write(b"0")  
        # envoie le caractère '0' à Arduino (éteindre LED)