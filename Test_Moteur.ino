#include <Servo.h>

Servo monServo1, monServo2, monServo3, monServo4;  // Création de l’objet servo

void setup() {
  Serial.begin(9600);   // communication série avec Python

  monServo1.attach(9);   // Pin du servo1
  monServo2.attach(11);   // Pin du servo2
  monServo3.attach(5);   // Pin du servo3
  monServo4.attach(6);   // Pin du servo4

  monServo1.write(90);   // position initiale à 90°
  monServo2.write(90);   // position initiale à 90°
  monServo3.write(90);   // position initiale à 90°
  monServo4.write(90);   // position initiale à 90°

}

void loop() {
  // vérifier s'il y a des données reçues
  if (Serial.available() > 0) {
    String data = Serial.readStringUntil('\n');  // lire jusqu'au retour à la ligne
    int angle1 = data.toInt();                     // convertir la chaîne en entier pour θ_1 
    int angle2 = data.toInt();                     // convertir la chaîne en entier pour θ_2
    int angle3 = data.toInt();                     // convertir la chaîne en entier pour θ_3
    int angle4 = data.toInt();                     // convertir la chaîne en entier pour θ_4

    // Vérifier que les angles sont valide avant de bouger les servo
    if ((angle1 >= 0 && angle1 <= 180) && (angle2 >= 0 && angle2 <= 180) && (angle3 >= 0 && angle3 <= 180) && (angle4 >= 0 && angle4 <= 180)) {      
      monServo1.write(angle1);
      monServo2.write(angle2);
      monServo3.write(angle3);
      monServo4.write(angle4);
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
