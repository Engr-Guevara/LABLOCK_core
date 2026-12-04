// ESP32 locker controller: solenoid locks, door reed switches, interior lights.
// Talks to the main system over USB serial @115200, one text line per command:
//   UNLOCK <n> [ms]  -> OK UNLOCK <n>   (energize solenoid, auto-release after ms)
//   LOCK <n>         -> OK LOCK <n>     (release solenoid immediately)
//   LIGHT <n> <0|1>  -> OK LIGHT <n>
//   STATUS <n>       -> DOOR <n> OPEN|CLOSED
// Lockers are numbered from 1. Anything unrecognised -> ERR
//
// WIRING: never drive a solenoid straight from a GPIO. Use a relay module or
// logic-level MOSFET on a separate 12V supply, with a flyback diode across the coil.
// Reed switch: one side to the GPIO, other side to GND (uses INPUT_PULLUP);
// magnet on the door closes the switch -> reads LOW -> "CLOSED". Flip
// CLOSED_LEVEL if your wiring is the other way around.

const int NUM_LOCKERS = 2;
const int SOLENOID_PINS[NUM_LOCKERS] = {26, 27};
const int REED_PINS[NUM_LOCKERS]     = {32, 33};
const int LIGHT_PINS[NUM_LOCKERS]    = {25, 14};
const int CLOSED_LEVEL = LOW;

const unsigned long DEFAULT_UNLOCK_MS = 8000;
const unsigned long MAX_UNLOCK_MS = 15000;   
unsigned long unlockUntil[NUM_LOCKERS] = {0, 0};

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < NUM_LOCKERS; i++) {
    pinMode(SOLENOID_PINS[i], OUTPUT); digitalWrite(SOLENOID_PINS[i], LOW);
    pinMode(LIGHT_PINS[i], OUTPUT);    digitalWrite(LIGHT_PINS[i], LOW);
    pinMode(REED_PINS[i], INPUT_PULLUP);
  }
}

void handle(const String& line) {
  char cmd[12]; int n = 0; long arg = 0;
  int got = sscanf(line.c_str(), "%11s %d %ld", cmd, &n, &arg);
  if (got < 2 || n < 1 || n > NUM_LOCKERS) { Serial.println("ERR"); return; }
  int i = n - 1;

  if (!strcmp(cmd, "UNLOCK")) {
    unsigned long ms = (got == 3 && arg > 0) ? (unsigned long)arg : DEFAULT_UNLOCK_MS;
    if (ms > MAX_UNLOCK_MS) ms = MAX_UNLOCK_MS;
    digitalWrite(SOLENOID_PINS[i], HIGH);
    unlockUntil[i] = millis() + ms;
    Serial.print("OK UNLOCK "); Serial.println(n);
  } else if (!strcmp(cmd, "LOCK")) {
    digitalWrite(SOLENOID_PINS[i], LOW);
    unlockUntil[i] = 0;
    Serial.print("OK LOCK "); Serial.println(n);
  } else if (!strcmp(cmd, "LIGHT") && got == 3) {
    digitalWrite(LIGHT_PINS[i], arg ? HIGH : LOW);
    Serial.print("OK LIGHT "); Serial.println(n);
  } else if (!strcmp(cmd, "STATUS")) {
    bool closed = digitalRead(REED_PINS[i]) == CLOSED_LEVEL;
    Serial.print("DOOR "); Serial.print(n); Serial.println(closed ? " CLOSED" : " OPEN");
  } else {
    Serial.println("ERR");
  }
}

void loop() {
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.length()) handle(line);
  }
  unsigned long now = millis();
  for (int i = 0; i < NUM_LOCKERS; i++) {         
    if (unlockUntil[i] && (long)(now - unlockUntil[i]) >= 0) {
      digitalWrite(SOLENOID_PINS[i], LOW);
      unlockUntil[i] = 0;
    }
  }
}