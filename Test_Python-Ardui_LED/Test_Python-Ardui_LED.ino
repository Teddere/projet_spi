int port4 = 4;  
// on utilise la broche 4 pour contrôler la LED

void setup() {
  pinMode(port4, OUTPUT);  
  // configure la broche 4 en sortie

  Serial.begin(9600);  
  // initialise la communication série à 9600 bauds
}

void loop() {
  if (Serial.available() > 0) {  
    // vérifie si des données ont été envoyées depuis Python

    char c = Serial.read();  
    // lit le caractère reçu (ex: '1' ou '0')

    if (c == '1') {
      digitalWrite(port4, HIGH);  
      // met la broche à HIGH → LED allumée
    }
    else if (c == '0') {
      digitalWrite(port4, LOW);  
      // met la broche à LOW → LED éteinte
    }
  }
}