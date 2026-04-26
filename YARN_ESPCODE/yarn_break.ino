/*
  YarnGuard v3.2 — ALL BUGS FIXED
  ══════════════════════════════════
  BUG 1 FIXED: LED pins now written in loop — were never changing before
  BUG 2 FIXED: WiFi has timeout — no more infinite freeze
  BUG 3 FIXED: Buzzer state machine resets properly
  BUG 4 ADDED: IR_INVERTED flag — flip if sensor logic is opposite

  YOUR PINS — NOT CHANGED:
  IR Z1=13, IR Z2=14, VIB=32, BUZZER=26
  RED1=25, GRN1=18, RED2=33, GRN2=19
*/

#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <WiFi.h>
#include <HTTPClient.h>

// ── WiFi ──────────────────────────────────────────────────
const char* ssid     = "xxxx";
const char* password = "xxxxx";

// ── ThingSpeak ────────────────────────────────────────────
const char* tsApiKey = "xxxxxxxxxx";
const char* tsServer = "http://api.thingspeak.com/update";

// ── IR SENSOR LOGIC ───────────────────────────────────────
// FC-51 outputs LOW when yarn is PRESENT, HIGH when yarn is BROKEN
// If your LEDs are doing the OPPOSITE of what you expect, change this to true
#define IR_INVERTED false

// ── Pins — NOT CHANGED ────────────────────────────────────
#define IR_Z1        13
#define IR_Z2        14
#define VIBRATION    32
#define BUZZER       26
#define RED_LED_Z1   25
#define GREEN_LED_Z1 18
#define RED_LED_Z2   33
#define GREEN_LED_Z2 19

// ── LCD ───────────────────────────────────────────────────
LiquidCrystal_I2C lcd(0x27, 16, 2);

// ── State ─────────────────────────────────────────────────
bool yarnBroken_Z1 = false;
bool yarnBroken_Z2 = false;
bool vibDetected   = false;
bool latchZ1       = false;
bool latchZ2       = false;
int  breakCount_Z1 = 0;
int  breakCount_Z2 = 0;

unsigned long lastSerial     = 0;
unsigned long lastThingSpeak = 0;

// Buzzer state machine
int  buzzerState = 0;
unsigned long buzzerTimer = 0;

// ── Setup ─────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);
  delay(500);

  // Pins
  pinMode(IR_Z1,        INPUT);
  pinMode(IR_Z2,        INPUT);
  pinMode(VIBRATION,    INPUT);
  pinMode(BUZZER,       OUTPUT);
  pinMode(RED_LED_Z1,   OUTPUT);
  pinMode(GREEN_LED_Z1, OUTPUT);
  pinMode(RED_LED_Z2,   OUTPUT);
  pinMode(GREEN_LED_Z2, OUTPUT);

  // Both zones start GREEN (running OK)
  digitalWrite(RED_LED_Z1,   LOW);
  digitalWrite(GREEN_LED_Z1, HIGH);
  digitalWrite(RED_LED_Z2,   LOW);
  digitalWrite(GREEN_LED_Z2, HIGH);
  digitalWrite(BUZZER, LOW);

  // LCD
  Wire.begin(21, 22);
  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print("YarnGuard v3.2");
  lcd.setCursor(0, 1);
  lcd.print("Connecting WiFi");

  // WiFi with 10 second timeout — NO MORE INFINITE FREEZE
  WiFi.begin(ssid, password);
  int tries = 0;
  while (WiFi.status() != WL_CONNECTED && tries < 20) {
    delay(500);
    Serial.print(".");
    tries++;
  }

  lcd.clear();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\nWiFi OK");
    lcd.setCursor(0, 0); lcd.print("WiFi Connected!");
    lcd.setCursor(0, 1); lcd.print(WiFi.localIP());
    delay(1500);
  } else {
    Serial.println("\nWiFi failed - USB only mode");
    lcd.setCursor(0, 0); lcd.print("No WiFi - OK");
    lcd.setCursor(0, 1); lcd.print("USB mode only");
    delay(1500);
  }

  lcd.clear();
  lcd.setCursor(0, 0); lcd.print("Z1:OK  Z2:OK");
  lcd.setCursor(0, 1); lcd.print("Monitoring...");

  Serial.println("STARTUP,ZONE1:OK,ZONE2:OK,B1:0,B2:0,VIB:0");
}

// ── Helper: read IR with optional inversion ───────────────
bool isYarnBroken(int pin) {
  bool raw = (digitalRead(pin) == HIGH);
  // HIGH normally = yarn absent = broken
  // If IR_INVERTED = true, flip it
  return IR_INVERTED ? !raw : raw;
}

// ── BUG 1 FIX: update LEDs for one zone ──────────────────
void updateLEDs(int zone, bool broken) {
  if (zone == 1) {
    digitalWrite(RED_LED_Z1,   broken ? HIGH : LOW);  // RED ON when broken
    digitalWrite(GREEN_LED_Z1, broken ? LOW  : HIGH); // GREEN ON when OK
  } else {
    digitalWrite(RED_LED_Z2,   broken ? HIGH : LOW);
    digitalWrite(GREEN_LED_Z2, broken ? LOW  : HIGH);
  }
}

// ── Main Loop ─────────────────────────────────────────────
void loop() {

  // Read sensors
  bool rawZ1  = isYarnBroken(IR_Z1);
  bool rawZ2  = isYarnBroken(IR_Z2);
  vibDetected = (digitalRead(VIBRATION) == HIGH);

  // ── LATCHING LOGIC ────────────────────────────────────
  // Zone 1 — new break
  if (rawZ1 && !latchZ1) {
    latchZ1 = true;
    breakCount_Z1++;
    Serial.print("BREAK,ZONE:1,B1:");
    Serial.print(breakCount_Z1);
    Serial.print(",B2:");
    Serial.println(breakCount_Z2);
  }
  // Zone 1 — yarn restored
  if (!rawZ1 && latchZ1) {
    latchZ1 = false;
    Serial.println("RESTORE,ZONE:1");
  }
  // Zone 2 — new break
  if (rawZ2 && !latchZ2) {
    latchZ2 = true;
    breakCount_Z2++;
    Serial.print("BREAK,ZONE:2,B1:");
    Serial.print(breakCount_Z1);
    Serial.print(",B2:");
    Serial.println(breakCount_Z2);
  }
  // Zone 2 — yarn restored
  if (!rawZ2 && latchZ2) {
    latchZ2 = false;
    Serial.println("RESTORE,ZONE:2");
  }

  yarnBroken_Z1 = latchZ1;
  yarnBroken_Z2 = latchZ2;

  // ── BUG 1 FIX: UPDATE LEDs EVERY LOOP ────────────────
  updateLEDs(1, yarnBroken_Z1);
  updateLEDs(2, yarnBroken_Z2);

  // ── BUG 3 FIX: BUZZER STATE MACHINE ──────────────────
  // BOTH zones broken → continuous alarm
  if (yarnBroken_Z1 && yarnBroken_Z2) {
    digitalWrite(BUZZER, HIGH);
    buzzerState = 0; // reset so pattern restarts if one zone is fixed
  }

  // ONE zone broken → 2-beep pattern, then repeats
  else if (yarnBroken_Z1 || yarnBroken_Z2) {
    unsigned long now = millis();

    if (buzzerState == 0) {
      // Start beep 1
      digitalWrite(BUZZER, HIGH);
      buzzerTimer = now;
      buzzerState = 1;
    }
    else if (buzzerState == 1 && now - buzzerTimer >= 300) {
      // End beep 1
      digitalWrite(BUZZER, LOW);
      buzzerTimer = now;
      buzzerState = 2;
    }
    else if (buzzerState == 2 && now - buzzerTimer >= 400) {
      // Start beep 2
      digitalWrite(BUZZER, HIGH);
      buzzerTimer = now;
      buzzerState = 3;
    }
    else if (buzzerState == 3 && now - buzzerTimer >= 300) {
      // End beep 2
      digitalWrite(BUZZER, LOW);
      buzzerTimer = now;
      buzzerState = 4;
    }
    else if (buzzerState == 4 && now - buzzerTimer >= 2000) {
      // BUG 3 FIX: reset to 0 so pattern repeats — was stuck at 4 before
      buzzerState = 0;
    }
  }

  // No break — silence
  else {
    digitalWrite(BUZZER, LOW);
    buzzerState = 0;
  }

  // ── LCD ───────────────────────────────────────────────
  lcd.setCursor(0, 0);
  lcd.print("Z1:");
  lcd.print(yarnBroken_Z1 ? "BRK " : "OK  ");
  lcd.print("Z2:");
  lcd.print(yarnBroken_Z2 ? "BRK " : "OK  ");
  lcd.setCursor(0, 1);
  lcd.print("B1:");
  lcd.print(breakCount_Z1);
  lcd.print(" B2:");
  lcd.print(breakCount_Z2);
  lcd.print("     ");

  // ── Serial to Flask ───────────────────────────────────
  if (millis() - lastSerial >= 500) {
    lastSerial = millis();
    Serial.print("ZONE1:");
    Serial.print(yarnBroken_Z1 ? "BREAK" : "OK");
    Serial.print(",ZONE2:");
    Serial.print(yarnBroken_Z2 ? "BREAK" : "OK");
    Serial.print(",B1:");
    Serial.print(breakCount_Z1);
    Serial.print(",B2:");
    Serial.print(breakCount_Z2);
    Serial.print(",VIB:");
    Serial.println(vibDetected ? "1" : "0");
  }

  // ── ThingSpeak every 16 seconds ───────────────────────
  if (millis() - lastThingSpeak >= 16000) {
    lastThingSpeak = millis();
    sendToThingSpeak();
  }

  delay(100);
}

// ── ThingSpeak ────────────────────────────────────────────
void sendToThingSpeak() {
  if (WiFi.status() != WL_CONNECTED) return;

  float lossRs = (breakCount_Z1 + breakCount_Z2) * 7 * 2.5;

  HTTPClient http;
  String url = String(tsServer) +
    "?api_key=" + tsApiKey +
    "&field1="  + String(yarnBroken_Z1 ? 1 : 0) +
    "&field2="  + String(yarnBroken_Z2 ? 1 : 0) +
    "&field3="  + String(breakCount_Z1) +
    "&field4="  + String(breakCount_Z2) +
    "&field5="  + String(lossRs) +
    "&field6="  + String(vibDetected ? 1 : 0);

  http.begin(url);
  int code = http.GET();
  http.end();

  if (code == 200) {
    Serial.println("ThingSpeak: OK");
  } else {
    Serial.print("ThingSpeak error: ");
    Serial.println(code);
  }
}
