import serial
import time

# Remplace COM7 par TON port (ex: COM6)
arduino = serial.Serial('COM6', 9600)
time.sleep(2)

while True:
    cmd = input("Entrer 1 (ON) ou 0 (OFF) : ")

    if cmd == '1':
        arduino.write(b'1')
    elif cmd == '0':
        arduino.write(b'0')