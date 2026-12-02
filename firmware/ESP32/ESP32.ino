#define SIDE 0
#include <SPI.h>
#include <RF24.h>
#if defined(ARDUINO_ARCH_ESP32)
RF24 radio(21,14);
#else
RF24 radio(7,8);
#endif
const byte a[6]="AIR01",b[6]="AIR02";
void setup(){
 Serial.begin(115200);
#if defined(ARDUINO_ARCH_ESP32)
 SPI.begin(18,34,23,14);
#endif
 if(!radio.begin()){Serial.println("ERROR RADIO");while(1)delay(100);}
 radio.setChannel(76);radio.setDataRate(RF24_1MBPS);radio.setPALevel(RF24_PA_LOW);
 radio.setRetries(5,15);radio.setPayloadSize(32);
 radio.openWritingPipe(SIDE==0?a:b);radio.openReadingPipe(1,SIDE==0?b:a);
 radio.startListening();Serial.println("READY");
}
void loop(){
 if(Serial.available()){
  int c=Serial.read();
  if(c=='?')Serial.println("READY");
  if(c=='S'){
   byte p[32];size_t n=Serial.readBytes((char*)p,32);
   if(n!=32){Serial.println("ERROR SERIAL");return;}
   radio.stopListening();bool ok=radio.write(p,32);radio.startListening();
   Serial.println(ok?"OK":"ERROR RF");
  }
 }
 while(radio.available()){
  byte p[32];radio.read(p,32);Serial.println("DATA");Serial.write(p,32);
 }
}
