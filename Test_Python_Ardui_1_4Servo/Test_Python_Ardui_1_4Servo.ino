#include <Servo.h>

Servo monServo1, monServo2, monServo3, monServo4;

void setup() {
  Serial.begin(9600);   // communication série avec Python

  monServo1.attach(5);   // Pin du servo1 <=> Aimant 1 sur la silulation
  monServo2.attach(6);  // Pin du servo2 <=> Aimant 2 sur la silulation
  monServo3.attach(9);   // Pin du servo3 <=> Aimant 3 sur la silulation
  monServo4.attach(3);   // Pin du servo4 <=> Aimant 4 sur la silulation

  monServo1.write(90);   // position initiale à 90°
  monServo2.write(90);   // position initiale à 90°
  monServo3.write(90);   // position initiale à 90°
  monServo4.write(90);   // position initiale à 90°
}

void loop() {
  // Vérifier s'il y a des données reçues depuis Python
  if (Serial.available() > 0) {
    String data = Serial.readStringUntil('\n');  // lire jusqu'au retour à la ligne ex: "2,45"

    // Sépare "index,angle" en deux valeurs
    // indexOf(',') trouve la position de la virgule dans la chaîne
    int virgule = data.indexOf(',');
    int index = data.substring(0, virgule).toInt();       // chiffre avant la virgule = numéro du moteur
    int angle = data.substring(virgule + 1).toInt();      // chiffre après la virgule = angle

    // Vérifier que l'angle est valide avant de bouger le servo
    if (angle >= 0 && angle <= 180) {
      if (index == 0) monServo1.write(angle);  // Moteur 1
      if (index == 1) monServo2.write(angle);  // Moteur 2
      if (index == 2) monServo3.write(angle);  // Moteur 3
      if (index == 3) monServo4.write(angle);  // Moteur 4
    }
  }
}



/*int port4=4;

void setup() {
pinMode(port4, OUTPUT);
Serial.begin(9600);
}

void loop() {
if (Serial.available() > 0) { /*arduino vérifie que le code python a envoyé une information (1 caractère ou +)*/
/* char c = Serial.read(); /*lis la cmd du coode python*/
/* 
if (c == '1') {
digitalWrite(port4, HIGH);
}
else if (c == '0') {
digitalWrite(port4, LOW);
}
}
}*/
