# -*- coding: utf-8 -*-
import serial
import time

# Connexion à l'Arduino (vérifie le bon port COM)
arduino = serial.Serial("COM3", 9600, timeout=1)
time.sleep(2)  # attendre que l'Arduino démarre

while True:
    angle1 = input("Entrer pour le moteur1 un angle (0 à 180) θ_1 ou 'STOP' pour quitter : ")

    if angle1.lower() == "STOP"  :
        arduino.close()
        break
    
    angle2 = input("Entrer pour le moteur2 un angle (0 à 180) θ_2 : ")
    angle3 = input("Entrer pour le moteur3 un angle (0 à 180) θ_3 : ")
    angle4 = input("Entrer pour le moteu4  un angle (0 à 180) θ_4 : ")



    if angle1.isdigit() and 0 <= int(angle1) <= 180 and angle2.isdigit() and 0 <= int(angle2) <= 180 and angle3.isdigit() and 0 <= int(angle3) <= 180 and angle4.isdigit() and 0 <= int(angle4) <= 180:
        message = angle1 + '\n'          # ajouter le retour à la ligne
        arduino.write(message.encode())  # envoyer à l'Arduino θ_1
        time.sleep(0.1)                  # Petit délai pour stabiliser la communication
        
        message = angle2 + '\n'          # ajouter le retour à la ligne
        arduino.write(message.encode())  # envoyer à l'Arduino θ_2
        time.sleep(0.1)                  # Petit délai pour stabiliser la communication
            
        message = angle3 + '\n'          # ajouter le retour à la ligne
        arduino.write(message.encode())  # envoyer à l'Arduino θ_3
        time.sleep(0.1)                  # Petit délai pour stabiliser la communication
                
        message = angle4 + '\n'          # ajouter le retour à la ligne
        arduino.write(message.encode())  # envoyer à l'Arduino θ_4
        time.sleep(0.1)                  # Petit délai pour stabiliser la communication
    else:
        print("Entrer des nombres entre 0 et 180")
        
        